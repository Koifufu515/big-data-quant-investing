#!/usr/bin/env python3
"""Build pre-close factor exposures and evaluate them in a separate label join."""
import argparse
from itertools import combinations
import math
import os
from pathlib import Path
import tarfile

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

KEY = ["signal_month", "stock_code"]
FACTORS = {"momentum_5": "5日动量", "momentum_20": "20日动量", "momentum_60": "60日动量",
           "volatility_20": "20日波动率", "volatility_60": "60日波动率", "amount_20": "20日平均成交额"}
PERIODS = ("development", "out_of_sample", "full")


def read(path, **kw):
    return pd.read_csv(path, dtype={"stkcd": str, "stock_code": str}, low_memory=False,
                       float_precision="round_trip", **kw)


def inputs(root):
    with tarfile.open(root / "data.tar") as archive:
        idx = read(archive.extractfile("index_zz500.csv"), usecols=["trddt", "ret"])
    idx = idx.set_index("trddt", verify_integrity=True).sort_index()
    daily = read(root / "processed/daily_panel_v2.csv",
                 usecols=["stkcd", "trddt", "ret", "ret_source", "amount", "amount_source"])
    daily = daily.set_index(["stkcd", "trddt"], verify_integrity=True)
    roster = read(root / "processed/monthly_constituents.csv")
    assert len(roster) == 53500 and roster.groupby("month").size().eq(500).all()
    assert not roster.duplicated(["month", "stkcd"]).any()
    assert set(daily.index.get_level_values("trddt")) == set(idx.index)
    hist = read(root / "output/historical_constituents.csv")
    return idx, daily, roster, hist


def build_factors(idx, daily, roster, hist):
    days = idx.index
    positions = {day: i for i, day in enumerate(days)}
    monthly = idx.groupby(idx.index.str[:7]).apply(lambda frame: frame.index[-1])
    hist = hist.loc[hist.month.isin(roster.month) & hist.stkcd.notna()]
    evidence = hist.groupby("month").stkcd.agg(set).to_dict()
    runs = []
    for (month, signal), group in roster.groupby(["month", "signal_date"], sort=True):
        group = group.sort_values("stkcd").reset_index(drop=True)
        assert monthly[month] == signal
        limit = positions[signal] - 1
        assert limit >= 0
        asof = days[limit]
        assert asof < signal and days[limit + 1] == signal
        g = group[["month", "stkcd", "signal_date", "evidence_grade", "pool_status",
                   "membership_status"]].rename(columns={"month": "signal_month", "stkcd": "stock_code",
                                                        "evidence_grade": "membership_grade"})
        g["pool_status"] = g.pool_status.replace({"provisional": "candidate"})
        g["historical_evidence_code_match"] = g.stock_code.isin(evidence.get(month, set()))
        g["factor_cutoff_date"] = asof
        g["return_month"] = str(pd.Period(month, freq="M") + 1)
        g["return_period"] = ("outside_archive" if g.return_month.iloc[0] > str(days[-1])[:7] else
                              "development" if g.return_month.iloc[0] < "2021-01" else "out_of_sample")
        for width in (5, 20, 60):
            window = days[max(0, limit - width + 1):limit + 1]
            g[f"window_start_{width}"] = window[0]
            keys = pd.MultiIndex.from_product([g.stock_code, window], names=daily.index.names)
            bars = daily.reindex(keys)
            ret = bars.ret.to_numpy().reshape(len(g), len(window))
            count = np.isfinite(ret).sum(axis=1)
            g[f"ret_days_{width}"] = count
            g[f"bao_ret_days_{width}"] = bars.ret_source.eq("B").to_numpy().reshape(ret.shape).sum(axis=1)
            g[f"momentum_{width}"] = np.where(count == width, np.prod(1 + ret, axis=1) - 1, np.nan)
            if width > 5:
                g[f"volatility_{width}"] = np.where(count == width, np.std(ret, axis=1, ddof=1), np.nan)
            if width == 20:
                amount = bars.amount.to_numpy().reshape(ret.shape)
                g["amount_days_20"] = np.isfinite(amount).sum(axis=1)
                g["amount_20"] = np.where(g.amount_days_20.eq(20), np.mean(amount, axis=1), np.nan)
                for source in ("T", "B", "E"):
                    g[f"amount_days_20_{source}"] = bars.amount_source.eq(source).to_numpy().reshape(ret.shape).sum(axis=1)
                assert g[[f"amount_days_20_{source}" for source in ("T", "B", "E")]].sum(axis=1).equals(g.amount_days_20)
        runs.append(g)
    panel = pd.concat(runs, ignore_index=True)
    assert panel.groupby("signal_month").size().eq(500).all()
    assert panel.factor_cutoff_date.lt(panel.signal_date).all()
    assert panel.loc[panel.pool_status.eq("research_supported"), "historical_evidence_code_match"].all()
    assert not panel.duplicated(KEY).any()
    return panel


def label_join(root, panel):
    raw = read(root / "processed/monthly_return_labels_v3.csv")
    columns = KEY + ["signal_date", "return_month", "return_period", "pool_status", "membership_grade"]
    verify = raw[columns].sort_values(KEY).reset_index(drop=True)
    pd.testing.assert_frame_equal(panel[columns].sort_values(KEY).reset_index(drop=True), verify)
    cols = KEY + ["monthly_return", "return_valid", "benchmark_monthly_return",
                  "return_invalid_reason", "return_end_date"]
    joined = panel.merge(raw[cols], on=KEY, validate="one_to_one")
    assert joined.return_valid.sum() == 52024
    return joined


def spearman(x, y):
    valid = x.notna() & y.notna()
    x, y = x.loc[valid], y.loc[valid]
    if len(x) < 10 or x.nunique() < 2 or y.nunique() < 2:
        return np.nan
    return float(x.rank().corr(y.rank()))


def hac_mean(months, values, lags=3):
    valid = np.isfinite(values)
    x = np.asarray(values)[valid]
    pos = np.asarray([pd.Period(month, freq="M").ordinal for month in months])[valid]
    n = len(x)
    if n <= lags + 1:
        return np.nan, np.nan, np.nan
    centered = dict(zip(pos, x - x.mean()))
    meat = np.sum((x - x.mean()) ** 2)
    for lag in range(1, lags + 1):
        meat += 2 * (1 - lag / (lags + 1)) * sum(e * centered.get(t - lag, 0) for t, e in centered.items())
    se = math.sqrt(max(0, meat) / (n * (n - 1)))
    z = x.mean() / se if se > 0 else np.nan
    return se, z, math.erfc(abs(z) / math.sqrt(2))


def evaluate(joined):
    ics, quantiles, correlations = [], [], []
    b = joined.loc[joined.pool_status.eq("research_supported") & joined.return_period.ne("outside_archive")]
    for month, group in b.groupby("return_month", sort=True):
        period = group.return_period.iloc[0]
        for factor in FACTORS:
            valid_factor = group[factor].notna()
            eligible = group.loc[valid_factor].sort_values([factor, "stock_code"])
            pairs = int((valid_factor & group.return_valid).sum())
            ics.append(dict(return_month=month, period=period, factor=factor,
                            ic=spearman(group[factor], group.monthly_return),
                            n_candidates=len(group), n_factor=len(eligible), n_pairs=pairs,
                            label_missing_rate=1 - pairs / len(eligible) if len(eligible) else np.nan))
            if len(eligible) < 5:
                continue
            rank_bins = np.arange(len(eligible)) * 5 // len(eligible) + 1
            for q, panel in eligible.groupby(rank_bins):
                quantiles.append(dict(record_type="monthly", return_month=month, period=period, factor=factor,
                                      quantile=q, n_factor=len(panel), n_labels=int(panel.return_valid.sum()),
                                      label_missing_rate=1 - panel.return_valid.mean(),
                                      mean_return=panel.monthly_return.mean()))
        for f, g in combinations(FACTORS, 2):
            correlations.append(dict(return_month=month, period=period, factor=f, factor_pair=g,
                                     rho=spearman(group[f], group[g])))
    ic = pd.DataFrame(ics)
    quantile = pd.DataFrame(quantiles)
    corr = pd.DataFrame(correlations)
    ic_rows = [dict(record_type="monthly", **r) for r in ics]
    q_rows = quantiles.copy()
    for period in PERIODS:
        sample = ic if period == "full" else ic.loc[ic.period.eq(period)]
        qs = quantile if period == "full" else quantile.loc[quantile.period.eq(period)]
        cs = corr if period == "full" else corr.loc[corr.period.eq(period)]
        for factor, group in sample.groupby("factor"):
            values = group.ic.dropna()
            sd = values.std()
            se, z, p = hac_mean(group.return_month, group.ic)
            ic_rows.append(dict(record_type="summary", period=period, factor=factor,
                                n_calendar_months=len(group), n_ic_months=len(values), mean_ic=values.mean(),
                                ic_std=sd, icir=values.mean() / sd if sd > 0 else np.nan,
                                positive_ic_share=values.gt(0).mean(), nw_lags=3, nw_se=se, nw_z=z,
                                nw_p_two_sided=p, n_candidates=group.n_candidates.sum(),
                                n_factor=group.n_factor.sum(), n_pairs=group.n_pairs.sum(),
                                label_missing_rate=1-group.n_pairs.sum()/group.n_factor.sum()))
        for (f, g), group in cs.groupby(["factor", "factor_pair"]):
            ic_rows.append(dict(record_type="factor_correlation", period=period, factor=f, factor_pair=g,
                                n_ic_months=group.rho.count(), mean_rank_correlation=group.rho.mean()))
        for factor, group in qs.groupby("factor"):
            returns = group.pivot(index="return_month", columns="quantile", values="mean_return")
            paired = returns.dropna()
            group_means = paired.mean()
            for q, subgroup in group.groupby("quantile"):
                q_rows.append(dict(record_type="summary", period=period, factor=factor, quantile=q,
                                   n_months=int(subgroup.mean_return.count()), n_factor=subgroup.n_factor.sum(),
                                   n_labels=subgroup.n_labels.sum(), mean_return=group_means[q],
                                   label_missing_rate=1 - subgroup.n_labels.sum() / subgroup.n_factor.sum()))
            spread = paired[5] - paired[1]
            q_rows.append(dict(record_type="monotonicity", period=period, factor=factor, n_months=len(paired),
                               q5_minus_q1=spread.mean(), quantile_order_spearman=spearman_five(group_means),
                               increasing_all=bool(group_means.diff().dropna().ge(0).all()),
                               decreasing_all=bool(group_means.diff().dropna().le(0).all()),
                               fraction_months_increasing=paired.diff(axis=1).iloc[:,1:].ge(0).all(axis=1).mean(),
                               fraction_months_decreasing=paired.diff(axis=1).iloc[:,1:].le(0).all(axis=1).mean()))
    return pd.DataFrame(ic_rows), pd.DataFrame(q_rows)


def spearman_five(group_means):
    if group_means.nunique() < 2:
        return np.nan
    return float(spearmanr(group_means.index, group_means).statistic)


def chart_style():
    os.environ.setdefault("MPLCONFIGDIR", str(Path(os.environ.get("TMPDIR", "/tmp")) / "zz500-matplotlib"))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager
    preferred = ["Noto Sans CJK SC", "Source Han Sans SC", "Hiragino Sans GB", "PingFang SC", "Microsoft YaHei",
                 "SimHei", "WenQuanYi Zen Hei", "Heiti TC"]
    available = {entry.name for entry in font_manager.fontManager.ttflist}
    names = [family for family in preferred if family in available]
    if not names:
        raise RuntimeError("Install an available Chinese font such as Noto Sans CJK SC.")
    plt.rcParams.update({"font.family": names[0], "axes.unicode_minus": False, "axes.spines.top": False,
                         "axes.spines.right": False, "axes.labelcolor": "#263447", "text.color": "#263447",
                         "font.size": 10, "axes.grid": True, "grid.alpha": .22, "grid.linewidth": .7,
                         "axes.axisbelow": True, "savefig.dpi": 180})
    return plt


def factor_charts(ic, q, destination):
    plt = chart_style()
    summary = ic.loc[ic.record_type.eq("summary")]
    fig, ax = plt.subplots(figsize=(10.5, 5.2), layout="constrained")
    for i, (period, title, color) in enumerate([("development", "开发期", "#276678"),
                                               ("out_of_sample", "样本外", "#bd692d")]):
        s = summary.loc[summary.period.eq(period)].set_index("factor").reindex(FACTORS)
        ax.bar(np.arange(len(FACTORS)) + (i - .5) * .32, s.mean_ic, .32, yerr=1.96*s.nw_se,
               color=color, capsize=3, label=title)
    ax.axhline(0, color="#586578", linewidth=.8)
    ax.set(xticks=range(len(FACTORS)), xticklabels=list(FACTORS.values()),
           xlabel="因子（原始数值方向）", ylabel="月均 Spearman IC",
           title="因子横截面相关性：开发期与样本外")
    ax.legend(frameon=False)
    fig.supxlabel("误差线为 Newey–West 三阶标准误 × 1.96。股票池限 B 级。", fontsize=9)
    fig.savefig(destination / "figures/01_factor_ic.png")
    plt.close(fig)
    fig, axes = plt.subplots(2, 3, figsize=(12, 7), layout="constrained", sharex=True, sharey=True)
    summary = q.loc[q.record_type.eq("summary")]
    for (factor, title), ax in zip(FACTORS.items(), axes.flat):
        for period, name, color in [("development","开发期","#276678"),("out_of_sample","样本外","#bd692d")]:
            qf = summary.loc[summary.period.eq(period) & summary.factor.eq(factor)].sort_values("quantile")
            ax.plot(qf["quantile"], 100*qf.mean_return, marker="o", label=name, color=color)
        ax.set(title=title, xticks=[1,2,3,4,5])
        ax.axhline(0, color="#586578", linewidth=.8)
    axes.flat[0].legend(frameon=False)
    fig.suptitle("五分组下一月平均收益")
    fig.supxlabel("原始因子从低到高分组。每月先分组，再用已观测标签计算组均值。")
    fig.supylabel("平均月收益（%）")
    fig.savefig(destination / "figures/02_factor_quantile_returns.png")
    plt.close(fig)


def cli(description):
    p = argparse.ArgumentParser(description=description)
    p.add_argument("--project-dir", type=Path, default=Path(__file__).resolve().parents[1])
    p.add_argument("--destination", type=Path)
    args = p.parse_args()
    root = args.project_dir.resolve(strict=True)
    out = (args.destination or root).resolve()
    for sub in ["processed", "output", "figures"]:
        (out / sub).mkdir(parents=True, exist_ok=True)
    return root, out


def main():
    root, out = cli(__doc__)
    idx, daily, roster, hist = inputs(root)
    panel = build_factors(idx, daily, roster, hist)
    ic, q = evaluate(label_join(root, panel))
    panel.to_csv(out / "processed/monthly_factor_panel.csv", index=False, encoding="utf-8-sig")
    ic.to_csv(out / "output/21_factor_ic_summary.csv", index=False, encoding="utf-8-sig")
    q.to_csv(out / "output/22_factor_quantile_returns.csv", index=False, encoding="utf-8-sig")
    factor_charts(ic, q, out)
    print(f"{len(panel):,} 候选股票月，{ic.record_type.eq('monthly').sum()} 个月度因子诊断。")


if __name__ == "__main__":
    main()
