#!/usr/bin/env python3
"""Long-only close-to-close backtest with explicit valuation gaps and cost scenarios."""
import gzip
import hashlib
import importlib
import json
import math
from pathlib import Path
import tarfile

import numpy as np
import pandas as pd

factor = importlib.import_module("07_factor_research")
KEY = factor.KEY
BASE = "7e77113b171227d71bd655a04a185daced298a0d"
STRATEGIES = {"momentum_20": "20日动量", "momentum_60": "60日动量",
              "low_volatility_20": "20日低波动", "equal_rank": "等权多因子"}
MAIN = tuple(STRATEGIES)
DISPLAY = {"full":"全样本", "development":"开发期", "out_of_sample":"样本外"}
SCENARIOS = [
    ("B_only", strategy, 40, False, 5) for strategy in MAIN
] + [
    ("B_only", "equal_rank", n, False, 5) for n in (30, 50)
] + [
    ("B_only", "equal_rank", 40, False, slip) for slip in (0, 10)
] + [
    ("B_only", "equal_rank", 40, True, 5), ("B_plus_C", "equal_rank", 40, False, 5)
]
DATES = ["signal_month", "signal_date", "factor_cutoff_date", "return_month", "return_period", "pool_status",
         "membership_grade"]
COST_RATE = .0003
TAX_CHANGE = "2023-08-28"


def inputs(root, out):
    p = out / "processed/monthly_factor_panel.csv"
    panel = factor.read(p if p.exists() else root / p.relative_to(out))
    assert not panel.duplicated(KEY).any() and panel.groupby("signal_month").size().eq(500).all()
    assert panel.factor_cutoff_date.lt(panel.signal_date).all()
    assert all(field not in panel for field in ("return_valid", "monthly_return"))
    return panel


def rank_before_labels(panel):
    ranked = panel.copy()
    by_month = ranked.groupby("signal_month")
    ranked["low_volatility_20"] = -ranked.volatility_20
    ranked["equal_rank"] = (
        by_month.momentum_20.rank(pct=True) + by_month.momentum_60.rank(pct=True)
        + ranked.groupby("signal_month").low_volatility_20.rank(pct=True)
    ) / 3
    ranked["amount_percentile"] = by_month.amount_20.rank(pct=True)
    return ranked


def select(ranked, scenario):
    pools, strategy, size, liquidity_filter, _ = scenario
    decisions, holdings = [], []
    for _, group in ranked.groupby("signal_month", sort=True):
        g = group.iloc[0]
        eligible = group.loc[group[strategy].notna()]
        if liquidity_filter:
            eligible = eligible.loc[eligible.amount_percentile.gt(.2)]
        status = "selected"
        if g.return_period == "outside_archive":
            status = "next_month_outside_archive"
        elif pools == "B_only" and g.pool_status != "research_supported":
            status = "C_pool_excluded"
        elif len(eligible) < size:
            status = "insufficient_factor_coverage"
        dates = {field: g[field] for field in DATES}
        decisions.append({**dates, "n_candidates": len(group), "n_eligible": len(eligible),
                          "selection_status": status})
        if status == "selected":
            selected = eligible.sort_values([strategy, "stock_code"], ascending=[False, True]).head(size)
            rows = selected[["stock_code", "membership_status", "amount_20", "amount_percentile", *DATES]].copy()
            rows["score"] = selected[strategy]
            rows["selection_rank"] = np.arange(1, size + 1)
            rows["target_weight"] = 1 / size
            holdings.append(rows)
    if not holdings:
        return pd.DataFrame(decisions), pd.DataFrame()
    picks = pd.concat(holdings, ignore_index=True)
    assert picks.groupby("signal_month").size().eq(size).all() and picks.target_weight.gt(0).all()
    np.testing.assert_allclose(picks.groupby("signal_month").target_weight.sum(), 1)
    assert not picks.duplicated(KEY).any()
    return pd.DataFrame(decisions), picks


def valid_return(value):
    return math.isfinite(value) and value >= -1


def audit_gaps(root, pending):
    """Check committed sources and independently inspect any available T5 raw cash-equity cache."""
    if pending.empty:
        return pd.DataFrame(columns=KEY), None
    codes = sorted(pending.stock_code.unique())
    daily = factor.read(root / "processed/daily_panel_v2.csv",
                        usecols=["stkcd","trddt","ret","close_raw","close_adj","ret_source"])
    daily = daily.loc[daily.stkcd.isin(codes)].set_index(["stkcd","trddt"], verify_integrity=True)
    with tarfile.open(root / "data.tar") as archive:
        dates = factor.read(archive.extractfile("index_zz500.csv"), usecols=["trddt"]).trddt
    calendar = dates.groupby(dates.str[:7]).agg(list).to_dict()
    bao = factor.read(root / "processed/supplementary_quotes.csv",
                      usecols=["stkcd","trddt","close","preclose","pctChg","adjustflag"])
    bao = bao.loc[bao.stkcd.isin(codes)].set_index(["stkcd","trddt"], verify_integrity=True)
    public = factor.read(root / "cache/market_t6/public_quotes.csv",
                         usecols=["stkcd","trddt","close"]).set_index(["stkcd","trddt"], verify_integrity=True)
    t = daily.loc[daily.ret_source.eq("T"), "ret"]
    comparable = bao.join(t.rename("course"), how="inner")
    failures = comparable.pctChg.div(100).sub(comparable.course).abs().gt(.0001000000001)
    bad_codes = set(comparable.index.get_level_values("stkcd")[failures])
    admitted = (bao.close.gt(0) & bao.preclose.gt(0) & bao.adjustflag.eq(3) &
                bao.pctChg.div(100).ge(-1) &
                bao.pctChg.div(100).sub(bao.close.div(bao.preclose).sub(1)).abs().le(.0001) &
                ~bao.index.get_level_values("stkcd").isin(bad_codes))
    known_ret = daily.ret.to_dict()
    additional = bao.loc[admitted, "pctChg"].div(100).round(8).to_dict()
    raw_unknown = set()
    raw_checked = set()
    rows = []
    for row in pending.itertuples(index=False):
        key = (row.stock_code, row.signal_date)
        anchor = (key in daily.index and
                  (daily.loc[key,"close_raw"] > 0 or daily.loc[key,"close_adj"] > 0))
        extra_anchor = ((key in bao.index and bao.loc[key,"close"] > 0) or
                        (key in public.index and public.loc[key,"close"] > 0))
        absent = 0
        from_extra = 0
        values = []
        for date in calendar[row.return_month]:
            k = (row.stock_code, date)
            value = known_ret.get(k, np.nan)
            if not valid_return(value):
                raw_unknown.add(k)
                if k in additional:
                    value = additional[k]
                    from_extra += 1
            absent += not valid_return(value)
            values.append(value)
        restored = (anchor or extra_anchor) and absent == 0
        rows.append(dict(signal_month=row.signal_month, stock_code=row.stock_code,
                         reconciliation_status="recovered_existing_source" if restored else "still_unresolved",
                         recovered_monthly_return=(math.prod(1 + v for v in values) - 1 if restored else np.nan),
                         daily_returns_still_missing=absent, anchor_still_missing=not (anchor or extra_anchor),
                         existing_source_additional_ret_days=from_extra,
                         existing_source_additional_anchor=bool(extra_anchor and not anchor)))
        if not (anchor or extra_anchor):
            raw_unknown.add(key)
    # Archived raw cache is optional. Inspect only targeted security codes and count previously unstaged matches.
    raw_dir = root / "cache/baostock_t5"
    cache_stats = None
    if raw_dir.is_dir():
        for loc in sorted(raw_dir.glob("??.??????.json.gz")):
            if loc.name[3:9] not in codes:
                continue
            with gzip.open(loc, "rt", encoding="utf-8") as stream:
                payload = json.load(stream)
            q = payload["quote"]
            if q["error_code"] != "0" or not q["rows"]:
                continue
            x = pd.DataFrame(q["rows"], columns=q["fields"])
            code = payload["code"][-6:]
            matched = x.loc[x.date.isin({d for c, d in raw_unknown if c == code})]
            raw_checked.update((code, date) for date in matched.date if (code, date) not in bao.index)
        cache_stats = len(raw_checked)
    return pd.DataFrame(rows), cache_stats


def invest(decisions, picks, outcomes, bench, scenario):
    pools, strategy, size, liquid, slip = scenario
    holdings = picks.merge(outcomes, on=KEY, how="left", validate="one_to_one")
    holdings["valuation_monthly_return"] = holdings.monthly_return.combine_first(holdings.recovered_monthly_return)
    holdings["valuation_return_available"] = holdings.valuation_monthly_return.notna()
    holdings["reconciliation_status"] = holdings.reconciliation_status.fillna("provided_v3")
    previous = pd.Series(dtype=float)
    previous_value = pd.Series(dtype=float)
    chain = 0
    rows = []
    for month in decisions.itertuples(index=False):
        chosen = holdings.loc[holdings.signal_month.eq(month.signal_month)].set_index("stock_code")
        row = month._asdict()
        row.update(benchmark_return=bench.get(month.return_month, np.nan), n_selected=len(chosen), n_valid=0,
                   trade_tax_sale_rate=.001 if month.signal_date < TAX_CHANGE else .0005)
        if chosen.empty:
            previous = pd.Series(dtype=float)
            previous_value = previous.copy()
            row["valuation_status"] = month.selection_status
            rows.append(row)
            continue
        target = chosen.target_weight
        previous_complete = not previous_value.empty and previous_value.notna().all()
        if previous.empty:
            pre_trade = previous
            method = "cash_entry"
        elif previous_complete and (previous*(1 + previous_value)).sum() > 0:
            marked = previous * (1 + previous_value)
            pre_trade = marked / marked.sum()
            method = "drift_adjusted"
        else:
            pre_trade = previous
            method = "target_weight_proxy_prev_unvalued"
        delta = target.subtract(pre_trade, fill_value=0)
        buys, sales = delta.clip(lower=0).sum(), -delta.clip(upper=0).sum()
        assert -1e-12 <= buys <= 1+1e-12 and -1e-12 <= sales <= 1+1e-12
        fee = (COST_RATE + slip / 10000) * (buys + sales) + row["trade_tax_sale_rate"] * sales
        r = chosen.valuation_monthly_return
        nvalid = int(r.count())
        complete = nvalid == size
        gross = float((r * target).sum()) if complete else np.nan
        net = (1 - fee) * (1 + gross) - 1 if complete else np.nan
        if complete and (not previous_complete or previous.empty):
            chain += 1
        row.update(n_valid=nvalid, holding_return_coverage=nvalid/size,
                   valuation_status="complete" if complete else "incomplete_selected_returns",
                   buy_fraction=buys, sell_fraction=sales, turnover_one_way=(buys+sales)/2,
                   traded_fraction=buys+sales, cost_basis=method, cost_fraction=fee,
                   gross_return=gross, net_return=net, valuation_segment=chain if complete else np.nan,
                   gross_active_return=gross-row["benchmark_return"],
                   net_active_return=net-row["benchmark_return"])
        previous, previous_value = target, r
        rows.append(row)
    returns = pd.DataFrame(rows)
    complete = returns.net_return.notna()
    for field in ["gross", "net", "benchmark"]:
        ret = returns[field + "_return"].where(complete)
        returns[field + "_segment_nav"] = (1 + ret).groupby(returns.valuation_segment).cumprod()
        peaks = returns[field + "_segment_nav"].groupby(returns.valuation_segment).cummax().clip(lower=1)
        returns[field + "_segment_drawdown"] = returns[field + "_segment_nav"].div(peaks) - 1
        returns[field + "_conditional_nav"] = (1 + ret).cumprod()
    returns["benchmark_calendar_nav"] = (1 + returns.benchmark_return).cumprod()
    for frame in [returns, holdings]:
        frame["strategy"] = strategy
        frame["pool_scenario"] = pools
        frame["n_target"] = size
        frame["liquidity_filter"] = liquid
        frame["slippage_bp"] = slip
        frame["scenario"] = scenario_name(scenario)
    assert returns.loc[returns.valuation_status.ne("complete"), ["gross_return", "net_return"]].isna().all().all()
    assert returns.loc[complete, "n_valid"].eq(size).all()
    return returns, holdings


def scenario_name(scenario):
    pools, strategy, size, liquid, slip = scenario
    return f"{pools}:{strategy}:{size}:{'liquid' if liquid else 'all'}:{slip}bp"


def compound(s):
    return (1 + s).prod() - 1 if not s.empty else np.nan


def metrics(data, period, scope, require=None):
    data = data.loc[data.return_period.ne("outside_archive")]
    data = data if period == "full" else data.loc[data.return_period.eq(period)]
    if require is not None:
        data = data.loc[data.return_month.isin(require)]
    series = data.loc[data.valuation_status.eq("complete")].sort_values("return_month")
    n = len(series)
    scheduled = len(data)
    # In conditional metrics the benchmark uses precisely the same observed months.
    benchmark = series.benchmark_return
    by_gap = series.return_month.map(lambda x: pd.Period(x, freq="M").ordinal).diff().ne(1).cumsum()
    for kind in ["gross", "net"]:
        v = series[kind + "_return"]
        active = v - benchmark
        conditional = compound(v)
        ann = (1 + conditional)**(12/n) - 1 if n else np.nan
        vol = v.std() * np.sqrt(12)
        ir = active.mean() / active.std() * np.sqrt(12) if active.std() > 0 else np.nan
        ann_bench = (1 + compound(benchmark))**(12/n) - 1 if n else np.nan
        nav = (1 + v).groupby(by_gap).cumprod()
        mdd = (nav / nav.groupby(by_gap).cummax().clip(lower=1) - 1).min()
        contiguous_calendar = (scheduled > 0 and
                               data.return_month.nunique() == scheduled and
                               max(pd.Period(m,freq="M").ordinal for m in data.return_month)
                               - min(pd.Period(m,freq="M").ordinal for m in data.return_month) + 1 == scheduled)
        complete_calendar = scope == "own_complete_months" and n == scheduled and contiguous_calendar
        yield dict(scenario=data.scenario.iloc[0] if scheduled else None, period=period,
                   sample_scope=scope, valuation_basis=kind, calendar_months=scheduled,
                   selected_months=int(data.selection_status.eq("selected").sum()), valued_months=n,
                   missing_holding_months=int(data.valuation_status.eq("incomplete_selected_returns").sum()),
                   missing_or_excluded_calendar_months=scheduled - n,
                   conditional_compound_return=conditional, conditional_annual_return=ann,
                   conditional_annual_volatility=vol, within_segment_max_drawdown=mdd,
                   sharpe_rf0=v.mean()/v.std()*np.sqrt(12) if v.std()>0 else np.nan,
                   paired_benchmark_annual_return=ann_bench,
                   annual_excess_return=ann-ann_bench, annualized_mean_active_return=12*active.mean(),
                   information_ratio=ir, mean_turnover=data.turnover_one_way.mean(),
                   mean_cost=data.cost_fraction.mean(),
                   prev_month_weight_proxy_count=int(data.cost_basis.eq("target_weight_proxy_prev_unvalued").sum()),
                   strict_calendar_annual_return=ann if complete_calendar else np.nan,
                   strict_calendar_max_drawdown=mdd if complete_calendar else np.nan)


def monthly_comparisons(all_returns, scenarios):
    common_primary = set.intersection(*(set(data.loc[data.net_return.notna(),"return_month"])
                                        for scenario, data in scenarios.items() if scenario in SCENARIOS[:4]))
    common_all = set.intersection(*(set(data.loc[data.net_return.notna(),"return_month"]) for data in scenarios.values()))
    mean_cols = ["gross_return","net_return","benchmark_return","net_active_return"]
    metric_rows, tests = [], []
    for scenario, data in scenarios.items():
        for period in factor.PERIODS:
            own = list(metrics(data, period, "own_complete_months"))
            common = list(metrics(data, period, "common_robustness_months", common_all))
            if scenario in SCENARIOS[:4]:
                metric_rows.extend(own)
                metric_rows.extend(metrics(data, period, "common_primary_months", common_primary))
            tests.extend(dict(record_type="scenario", **r) for r in own + common)
        for period in factor.PERIODS:
            scope = data if period == "full" else data.loc[data.return_period.eq(period)]
            scope = scope.loc[scope.benchmark_return.notna()].copy()
            for key, groups in [("market_state", scope.groupby(np.where(scope.benchmark_return.gt(0),"up","flat_or_down"))),
                                ("year", scope.groupby(scope.return_month.str[:4]))]:
                for bucket, sample in groups:
                    valued = sample.loc[sample.net_return.notna()]
                    totals = {f"compound_{col}":compound(valued[col]) for col in mean_cols[:3]}
                    if valued.empty:
                        outperformance = np.nan
                    else:
                        outperformance = totals["compound_net_return"] - totals["compound_benchmark_return"]
                    tests.append(dict(record_type=key, scenario=scenario_name(scenario), period=period,
                                      bucket=bucket, calendar_months=len(sample), valued_months=len(valued),
                                      **valued[mean_cols].mean().add_prefix("mean_").to_dict(), **totals,
                                      compound_net_excess=outperformance,
                                      active_win_rate=valued.net_active_return.gt(0).mean()))
    p = all_returns.loc[all_returns.scenario.eq(scenario_name(SCENARIOS[3]))]
    incl = all_returns.loc[all_returns.scenario.eq(scenario_name(SCENARIOS[-1]))]
    both = set(p.loc[p.net_return.notna(),"return_month"]) & set(incl.loc[incl.net_return.notna(),"return_month"])
    for data in [p, incl]:
        for period in factor.PERIODS:
            tests.extend(dict(record_type="C_pool_paired", **r) for r in metrics(data, period, "C_pool_common_months", both))
    return pd.DataFrame(metric_rows), pd.DataFrame(tests), common_primary


def lock_development_choice(scenarios, ic):
    baseline, multi = (scenarios[s] for s in (SCENARIOS[0], SCENARIOS[3]))
    development = lambda data: data.loc[data.return_period.eq("development") & data.net_return.notna()]
    a, b = development(baseline), development(multi)
    paired = set(a.return_month) & set(b.return_month)
    a = a.loc[a.return_month.isin(paired)]
    b = b.loc[b.return_month.isin(paired)]
    p20 = ic.loc[ic.record_type.eq("summary") & ic.period.eq("development") &
                 ic.factor.eq("momentum_20")].iloc[0]
    p60 = ic.loc[ic.record_type.eq("summary") & ic.period.eq("development") &
                 ic.factor.eq("momentum_60")].iloc[0]
    low = ic.loc[ic.record_type.eq("summary") & ic.period.eq("development") &
                 ic.factor.eq("volatility_20")].iloc[0]
    supported_signs = int(p20.mean_ic > 0) + int(p60.mean_ic > 0) + int(low.mean_ic < 0)
    def ir(frame):
        return frame.net_active_return.mean() / frame.net_active_return.std() * np.sqrt(12)
    if (len(paired) >= 12 and supported_signs >= 2 and b.net_active_return.mean() > 0
            and ir(b) >= ir(a) and b.net_return.std() <= 1.10 * a.net_return.std()):
        choice = "equal_rank"
        reason = "等权多因子通过预设开发期门槛，选作主策略。"
    else:
        choice = "momentum_20"
        reason = "等权多因子未通过全部预设开发期门槛，保留20日动量为基准主线。该选择本身不证明基准具有显著超额。"
    return choice, reason, len(paired), ir(a), ir(b), supported_signs


def charts(returns, robustness, primary, out):
    plt = factor.chart_style()
    from matplotlib.ticker import PercentFormatter
    baseline = returns.loc[returns.scenario.eq(scenario_name(SCENARIOS[0]))].copy()
    multi = returns.loc[returns.scenario.eq(scenario_name(SCENARIOS[3]))].copy()
    chart_comparisons = [(baseline, "20日动量40只"), (multi, "多因子40只")]
    for name, title, column, ylabel in [
        ("03_traditional_net_value","策略成本后净值与同期基准","conditional_nav","条件净值"),
        ("04_traditional_drawdown","连续可估值区间内回撤","segment_drawdown","回撤")]:
        fig, axes = plt.subplots(2, 1, figsize=(10.8, 7), layout="constrained", sharex=True)
        for (frame, label), ax in zip(chart_comparisons, axes):
            dates = pd.to_datetime(frame.return_month + "-01") + pd.offsets.MonthEnd(0)
            if column == "segment_drawdown":
                for _, section in frame.loc[frame.net_return.notna()].groupby("valuation_segment"):
                    first = section.index[0]
                    prev_date = pd.to_datetime(frame.loc[first,"return_month"] + "-01") - pd.Timedelta(days=1)
                    for col, color in [("net_", "#276678"),("benchmark_", "#b66c34")]:
                        ax.plot([prev_date, *dates.loc[section.index]], [0,*section[col+column]],
                                color=color, linewidth=1.3)
                ax.plot([],[], color="#276678", label="策略净收益")
                ax.plot([],[], color="#b66c34", label="同期中证500")
                ax.yaxis.set_major_formatter(PercentFormatter(1))
            else:
                for col, label_series, color in [("net_","策略净收益","#276678"),
                                                  ("benchmark_","同期中证500","#b66c34")]:
                    ax.plot(dates, frame[col+column], label=label_series, color=color, linewidth=1.4,
                            marker=".", markersize=2)
            ax.axvline(pd.Timestamp("2021-01-01"), color="#777777", linestyle=":", linewidth=1)
            ax.set_title(label, loc="left")
            ax.set_ylabel(ylabel)
            ax.legend(frameon=False, ncols=2)
        fig.suptitle(title)
        note = ("同一组合可估值月份复利，缺口留空，净值只反映已估值月份。" if column=="conditional_nav"
                else "每段独立从零回撤起算。竖线标记样本外开始。")
        fig.supxlabel("持有收益月份。"+note, fontsize=9)
        fig.savefig(out / f"figures/{name}.png")
        plt.close(fig)
    pid = scenario_name(next(s for s in SCENARIOS[:4] if s[1] == primary))
    yr = robustness.loc[robustness.record_type.eq("year") & robustness.scenario.eq(pid) & robustness.period.eq("full")]
    fig, ax = plt.subplots(figsize=(10.8, 5.3), layout="constrained")
    x = np.arange(len(yr))
    ax.bar(x-.18, yr.compound_net_return, .36, color="#276678", label=STRATEGIES[primary]+"40只")
    ax.bar(x+.18, yr.compound_benchmark_return, .36, color="#b66c34", label="同期中证500")
    ax.set(xticks=x, xticklabels=[f"{r.bucket}\n{int(r.valued_months)}/{int(r.calendar_months)}月"
                                 for r in yr.itertuples()], ylabel="条件复利收益",
           title="逐年收益及可估值月份")
    ax.yaxis.set_major_formatter(PercentFormatter(1))
    ax.axhline(0,color="#586578",linewidth=.8)
    ax.legend(frameon=False)
    fig.supxlabel("基准与策略使用相同月份。每年下方显示可估值月数／研究日历月数。", fontsize=9)
    fig.savefig(out / "figures/05_yearly_performance.png")
    plt.close(fig)


def rate(x, places=2):
    return f"{x:.{places}%}" if pd.notna(x) else "空缺"


def number(x, places=3):
    return f"{x:.{places}f}" if pd.notna(x) else "空缺"


def make_report(panel, ic, q, metric_table, robustness, all_returns, holdings, choice, cache_stats):
    primary, rationale, dev_n, base_ir, multi_ir, signs = choice
    key = scenario_name(next(s for s in SCENARIOS[:4] if s[1] == primary))
    sample = ic.loc[ic.record_type.eq("summary")].set_index(["factor","period"])
    mono = q.loc[q.record_type.eq("monotonicity")].set_index(["factor","period"])
    factor_lines = []
    for f, name in factor.FACTORS.items():
        vals = []
        for period in factor.PERIODS[:2]:
            a = sample.loc[(f,period)]
            b = mono.loc[(f,period)]
            direction = "上升" if b.increasing_all else "下降" if b.decreasing_all else "非单调"
            p_value = "<0.001" if a.nw_p_two_sided < .001 else number(a.nw_p_two_sided)
            vals.extend((number(a.mean_ic), p_value, rate(b.q5_minus_q1),
                         direction, rate(a.label_missing_rate)))
        factor_lines.append("| " + " | ".join([name,*vals]) + " |")
    correlations = ic.loc[ic.record_type.eq("factor_correlation") &
                          ic.period.eq("development")].copy()
    correlations["abs_corr"] = correlations.mean_rank_correlation.abs()
    strongest = correlations.sort_values("abs_corr",ascending=False).iloc[0]
    supported_dev = [name for f,name in factor.FACTORS.items() if sample.loc[(f,"development"),"nw_p_two_sided"] < .05]
    persisted = [name for f,name in factor.FACTORS.items()
                 if sample.loc[(f,"development"),"nw_p_two_sided"] < .05
                 and sample.loc[(f,"out_of_sample"),"nw_p_two_sided"] < .05
                 and sample.loc[(f,"development"),"mean_ic"] * sample.loc[(f,"out_of_sample"),"mean_ic"] > 0]
    metrics_rows = []
    for r in metric_table.loc[metric_table.sample_scope.eq("own_complete_months") &
                              metric_table.valuation_basis.eq("net")].itertuples():
        strategy = r.scenario.split(":")[1]
        metrics_rows.append(f"| {STRATEGIES[strategy]} | {DISPLAY[r.period]} | {r.valued_months}/{r.calendar_months} | "
                            f"{rate(r.conditional_annual_return)} | {rate(r.conditional_annual_volatility)} | "
                            f"{rate(r.within_segment_max_drawdown)} | {number(r.sharpe_rf0)} | "
                            f"{rate(r.paired_benchmark_annual_return)} | {rate(r.annual_excess_return)} | "
                            f"{number(r.information_ratio)} | {rate(r.mean_turnover)} |")
    paired = metric_table.loc[metric_table.period.eq("out_of_sample") &
                              metric_table.sample_scope.eq("common_primary_months") &
                              metric_table.valuation_basis.eq("net")]
    paired_lines = [f"| {STRATEGIES[r.scenario.split(':')[1]]} | {r.valued_months} | "
                    f"{rate(r.conditional_annual_return)} | {rate(r.annual_excess_return)} | "
                    f"{number(r.information_ratio)} |" for r in paired.itertuples()]
    focus = all_returns.loc[all_returns.scenario.eq(key)]
    focus_hold = holdings.loc[holdings.scenario.eq(key)]
    first_absent = focus.loc[focus.valuation_status.eq("insufficient_factor_coverage"),"return_month"].tolist()
    unvalued = focus.loc[focus.valuation_status.eq("incomplete_selected_returns")]
    actually_recovered = holdings.loc[holdings.reconciliation_status.eq("recovered_existing_source"),KEY].drop_duplicates()
    unresolved_pairs = holdings.loc[holdings.reconciliation_status.eq("still_unresolved"),KEY].drop_duplicates()
    unresolved_codes = focus_hold.loc[focus_hold.reconciliation_status.eq("still_unresolved"),"stock_code"].value_counts()
    top = "、".join(f"{c}（{n}次）" for c,n in unresolved_codes.head(8).items()) or "无"
    market = robustness.loc[robustness.record_type.eq("market_state") &
                            robustness.period.eq("out_of_sample") &
                            robustness.scenario.isin([key, scenario_name(SCENARIOS[3])])]
    regime = [f"| {STRATEGIES[r.scenario.split(':')[1]]} | {'上涨' if r.bucket=='up' else '平盘或下跌'} | "
              f"{int(r.valued_months)} | {rate(r.mean_net_active_return)} | {rate(r.active_win_rate)} |"
              for r in market.itertuples()]
    multi_year = robustness.loc[robustness.record_type.eq("year") & robustness.period.eq("out_of_sample") &
                                robustness.scenario.eq(scenario_name(SCENARIOS[3]))]
    multi_years = "、".join(f"{r.bucket}年 {rate(r.compound_net_excess)}" for r in multi_year.itertuples())
    year = robustness.loc[robustness.record_type.eq("year") & robustness.period.eq("full") &
                           robustness.scenario.eq(key)]
    year_rows = [f"| {r.bucket} | {int(r.valued_months)}/{int(r.calendar_months)} | {rate(r.compound_net_return)} | "
                 f"{rate(r.compound_benchmark_return)} | {rate(r.compound_net_excess)} |" for r in year.itertuples()]
    rob = robustness.loc[robustness.record_type.eq("scenario") & robustness.period.eq("out_of_sample") &
                          robustness.sample_scope.eq("common_robustness_months") & robustness.valuation_basis.eq("net")]
    tested = [f"| {STRATEGIES[s[1]]}，{s[2]}只，{'含C' if s[0]=='B_plus_C' else '仅B'}，"
              f"{'流动性过滤' if s[3] else '无额外过滤'}，滑点{s[4]}bp | {int(r.valued_months)} | "
              f"{rate(r.conditional_annual_return)} | {rate(r.annual_excess_return)} | {number(r.information_ratio)} |"
              for s in SCENARIOS for r in rob.loc[rob.scenario.eq(scenario_name(s))].itertuples()]
    base_multi = metric_table.loc[metric_table.scenario.eq(scenario_name(SCENARIOS[3])) &
                                  metric_table.sample_scope.eq("own_complete_months") &
                                  metric_table.period.eq("out_of_sample")].set_index("valuation_basis")
    main_oos = metric_table.loc[metric_table.scenario.eq(key) &
                                metric_table.sample_scope.eq("own_complete_months") &
                                metric_table.period.eq("out_of_sample")].set_index("valuation_basis")
    missing_semiannual = int(unvalued.return_month.str[-2:].isin(["06","12"]).sum())
    grade = robustness.loc[robustness.record_type.eq("scenario") & robustness.period.eq("out_of_sample") &
                            robustness.sample_scope.eq("own_complete_months") & robustness.valuation_basis.eq("net")]
    grade_own = grade.set_index("scenario").loc[[scenario_name(SCENARIOS[3]),scenario_name(SCENARIOS[-1])]]
    caveat = "本地完整缓存不可用，已检查可复现的现有来源。" if cache_stats is None else f"本地缓存另查得 {cache_stats} 个已提交补充表之外的目标日。"
    return f"""# T8 传统主动选股因子研究与基准回测

以 `{BASE}` 为基准。研究覆盖 {len(panel):,} 个候选股月。执行假设为月末收盘等权建仓，使用月末前一交易日及此前已可见的行情。2020-12-31 信号的因子截至 2020-12-30；2021-01 持有收益只进入样本外分析。成分证据仍受 T7 记录的边界约束，B 级用于主分析。2021-09、2023-01、2023-02 信号月留给 C 级敏感性分析。52,000 个 B 级股票月在历史成分证据表均有对应代码。风险和收益均按持有收益月划分。执行与收益取舍基于 [T7 独立验收](19_final_independent_validation.md)。

## 因子有效性

日收益复利构造动量，波动率为样本标准差，成交额为人民币元日均值。严格采用完整的固定交易日窗，价格倍率断点未进入计算。成交额来源日数见因子面板的 T、B、E 字段，分别对应课程、BaoStock 和东方财富。历史不足保持为空，分组和排名按可见因子值与代码顺序确定。诊断在标签已观测样本上计算，五组均值按月份等权，报告全部分箱的标签缺失率。ICIR 定义为月均 IC 除以月标准差。Newey–West 使用三个月 Bartlett 权重、实际月份间隔与有限样本修正，报告双侧正态 p 值，六因子检验的 p 值未作多重校正。

| 因子 | 开发 IC | 开发 p | 开发高减低 | 开发单调性 | 开发缺标 | 样本外 IC | 样本外 p | 样本外高减低 | 样本外单调性 | 样本外缺标 |
|---|---:|---:|---:|---|---:|---:|---:|---:|---|---:|
{chr(10).join(factor_lines)}

开发期达到单项 p<0.05 的因子为 **{'、'.join(supported_dev) or '无'}**。样本外方向一致且两期均达到该阈值的因子为 **{'、'.join(persisted) or '无'}**。解读时需同时考虑 IC 方向、分组证据和可得标签偏差。开发期绝对相关性最高的一对为 {factor.FACTORS[strongest.factor]} 与 {factor.FACTORS[strongest.factor_pair]}，月均秩相关 {number(strongest.mean_rank_correlation)}。高减低是统计诊断。成交额只做诊断和最低 20% 流动性剔除试验。

## 开发期选择与样本外评价

多因子按 M20、M60、负20日波动的月度百分位等权平均，三个分量均须可得。个股等权，持仓数量比较 30、40、50。40 只主配置无杠杆，收盘理论分配为每只 1/40。对比基准为 20 日动量。预设开发期确认门槛为至少 12 个共同估值月、三分量至少两项 IC 方向符合假设、多因子净平均主动收益为正、净 IR 至少与 M20 持平、日历月收益波动不超过 M20 的 110%。这些配置和门槛不根据样本外表现调整。开发期共同估值 {dev_n} 月，方向符合 {signs}/3，M20 和多因子净 IR 为 {number(base_ir)} 和 {number(multi_ir)}。**{rationale}**

| 策略 | 区间 | 估值／日历月 | 净年化 | 年化波动 | 分段最大回撤 | Sharpe 近似 | 同期基准年化 | 年化超额 | IR | 平均单边换手 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(metrics_rows)}

共同样本用于比较策略，避免估值月份不同直接带来的可比性问题：

| 策略 | 样本外共同月数 | 净年化 | 年化超额 | 净 IR |
|---|---:|---:|---:|---:|
{chr(10).join(paired_lines)}

年化按可估值月复利并使用相同月份的中证500价格指数作对照。年化超额定义为策略和同期基准复利年化差，另列月主动收益均值 × 12。IR 使用月主动收益的标准差。Sharpe 使用零月度无风险代理，课程 `riskfree` 的单位和年化仍未确认。完整日历年化及完整日历回撤在存在缺月时为空。最大回撤按连续可估值区间重新从净值 1 起算，条件累计净值在图和 CSV 中对缺口留空。收益和风险结论均受非随机缺月影响。

## 持仓覆盖与成本

先固定排名及持仓，再读选中标的的持有期标签。对所有情景共 {len(actually_recovered)+len(unresolved_pairs)} 个缺标签股月定向检查课程面板、已提交 BaoStock 补充及公开报价，实际恢复 {len(actually_recovered)} 个，{len(unresolved_pairs)} 个未恢复。{caveat}没有进行行情重下载。主线不可估值的已选月份为 {len(unvalued)} 个，分别为 {"、".join(unvalued.return_month)}。其中 {missing_semiannual} 个落在 6 月或 12 月，缺失在日历上明显集中。缺收益代码包括 {top}。因历史因子数量不足未能建仓的收益月份为 {'、'.join(first_absent) or '无'}。可估值月需全部持仓收益完整。已有部分的月度覆盖率按原持仓计算，未估值持仓未换股或置零。组合月收益全表给出月度覆盖率及分类。

佣金双边各 3bp、滑点双边各 5bp，另测 0 和 10bp。印花税只对卖出计提，按执行日期在 2023-08-28 前用 10bp，自当日起用 5bp。买入和卖出以相对调仓前权重的交易金额比例计，报告半双边换手和双边成交额。前期可估值用收益漂移权重，前期不可估值用上一目标权重作成本代理，排除月份后按研究分段重新从现金建仓。无样本末清仓假设。净收益用扣减调仓成本后的资本乘毛收益因子，费用按调仓前净值估算。该简化忽略费用引起的小额交易金额变化。[财政部 2008 年单边税率](https://www.mof.gov.cn/zhengwuxinxi/caizhengxinwen/200809/t20080919_76432.htm) · [财政部、税务总局 2023 年减半公告](https://www.mof.gov.cn/jrttts/202308/t20230828_3904235.htm)

样本外多因子 40 只的毛／净年化为 {rate(base_multi.loc['gross','conditional_annual_return'])}／{rate(base_multi.loc['net','conditional_annual_return'])}，毛／净年化超额为 {rate(base_multi.loc['gross','annual_excess_return'])}／{rate(base_multi.loc['net','annual_excess_return'])}。基准主线的毛／净年化超额为 {rate(main_oos.loc['gross','annual_excess_return'])}／{rate(main_oos.loc['net','annual_excess_return'])}。

## 稳健性与市场环境

下表使用全部稳健性场景均可估值的共同月份。各场景自身可估值月份及含 C 与仅 B 的配对比较也写入 CSV。多因子 40 只仅 B 与含 C 的自有样本外估值月份分别为 {int(grade_own.valued_months.iloc[0])} 和 {int(grade_own.valued_months.iloc[1])}，条件年化超额分别为 {rate(grade_own.annual_excess_return.iloc[0])} 和 {rate(grade_own.annual_excess_return.iloc[1])}。

| 情景 | 样本外共同月数 | 净年化 | 年化超额 | IR |
|---|---:|---:|---:|---:|
{chr(10).join(tested)}

以下用持有月中证500收益涨跌作事后归因。市场标签未参与选股。

| 策略 | 市场状态 | 样本外估值月 | 平均净主动月收益 | 月胜率 |
|---|---|---:|---:|---:|
{chr(10).join(regime)}

| 持有年 | 主线估值／日历月 | 主线净复利 | 同期指数复利 | 净超额 |
|---|---:|---:|---:|---:|
{chr(10).join(year_rows)}

多因子 40 只在各样本外年份的条件净复利超额为 {multi_years}。年度结果仅覆盖各自可估值月份。

## 解释边界与复现

月末价格可成交仍属模型假设。通用价格面板缺少统一的涨跌停、成交深度、收盘订单截点之前可核实的当日可交易清单和费用凭证。原始收益的现金分红及公司行为口径仍待确认。某些 B 级月份依赖历史重建，需额外核实公告可用时点与指数资格。现有数据支持理论收益与横截面研究，估值断点及执行信息限制贯穿策略结论。

在期中考试目录依次运行 `python3 -B code/07_factor_research.py` 与 `python3 -B code/08_traditional_backtest.py`。需要 pandas、NumPy、SciPy、Matplotlib 及中文字体。旧数据和此前研究结果作为只读输入。
"""


def main():
    root, out = factor.cli(__doc__)
    panel = inputs(root, out)
    ranked = rank_before_labels(panel)
    fixed = {scenario: select(ranked, scenario) for scenario in SCENARIOS}
    # Outcomes enter only after every selection is fixed.
    labels = factor.label_join(root, panel)
    chosen = pd.concat([p[KEY] for _, p in fixed.values()]).drop_duplicates()
    required = chosen.merge(labels, on=KEY, validate="one_to_one")
    gaps, cache_stats = audit_gaps(root, required.loc[~required.return_valid])
    assert cache_stats in (0, None), "Check newly identified raw-cache returns and freeze admissible evidence before publication."
    outcomes = labels[KEY + ["monthly_return","return_valid","return_invalid_reason"]].merge(
        gaps, on=KEY, how="left", validate="one_to_one")
    bench = labels.groupby("return_month").benchmark_monthly_return.first().to_dict()
    assert labels.groupby("return_month").benchmark_monthly_return.nunique().le(1).all()
    simulated, kept = {}, []
    for scenario, (decisions, picks) in fixed.items():
        simulated[scenario], positions = invest(decisions, picks, outcomes, bench, scenario)
        kept.append(positions)
    returns = pd.concat(simulated.values(), ignore_index=True)
    holdings = pd.concat(kept, ignore_index=True)
    weights = holdings.groupby(["scenario","signal_month"]).target_weight.sum()
    np.testing.assert_allclose(weights, 1)
    assert len(returns) == len(SCENARIOS)*107 and not holdings.duplicated(["scenario",*KEY]).any()
    ic = factor.read(out / "output/21_factor_ic_summary.csv")
    q = factor.read(out / "output/22_factor_quantile_returns.csv")
    locked = lock_development_choice(simulated, ic)
    metrics_table, robustness, _ = monthly_comparisons(returns, simulated)
    report = make_report(panel, ic, q, metrics_table, robustness, returns, holdings, locked, cache_stats)
    returns.to_csv(out / "processed/traditional_strategy_returns.csv", index=False, encoding="utf-8-sig")
    holdings.to_csv(out / "processed/traditional_portfolio_holdings.csv", index=False, encoding="utf-8-sig")
    metrics_table.to_csv(out / "output/23_traditional_strategy_metrics.csv", index=False, encoding="utf-8-sig")
    robustness.to_csv(out / "output/24_traditional_strategy_robustness.csv", index=False, encoding="utf-8-sig")
    (out / "output/25_traditional_strategy_research.md").write_text(report, encoding="utf-8")
    charts(returns, robustness, locked[0], out)
    print(f"{len(holdings):,} 条持仓，{len(returns):,} 条情景月，主线为 {STRATEGIES[locked[0]]}。")


if __name__ == "__main__":
    main()
