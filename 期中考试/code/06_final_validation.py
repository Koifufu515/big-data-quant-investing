#!/usr/bin/env python3
"""Independently audit T6 and append next-open research returns without trading assumptions."""
import argparse
from collections import Counter
import hashlib
import math
from pathlib import Path
import sys
import tarfile
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

KEY = ["stkcd", "trddt"]
BASE = "791ecbae25840c608e9de2cb16b5280869a174c9"
FIXED_INPUTS = {
    "data.tar": "2bac5bed1488cb181b7b29757f02199d6d2d4f91171847817fdd1214d222e0ea",
    "processed/daily_panel_v2.csv": "4d4799dc6ea4d363750510bf8ac8608d6dae0956cf7332892ea541a67ce96d79",
    "processed/monthly_return_labels_v2.csv": "8428d07dd919ee7d28e04335bbd5ffeb4e9fdd45fe9aa6080a7490ef7ae55502",
}
OHLC = ["open", "high", "low", "close"]


def read_csv(path, **kwargs):
    return pd.read_csv(path, dtype={"stkcd": str, "stock_code": str},
                       float_precision="round_trip", low_memory=False, **kwargs)


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def source_check(root):
    with tarfile.open(root / "data.tar") as archive:
        with archive.extractfile("zz500_component_20241231.csv") as rows:
            course = read_csv(rows, usecols=KEY + ["ret", "close_adj", "volume", "amount"],
                              encoding="gb18030", encoding_errors="surrogateescape")
        with archive.extractfile("index_zz500.csv") as rows:
            index = read_csv(rows).set_index("trddt", verify_integrity=True).sort_index()
    course = course.set_index(KEY, verify_integrity=True)
    daily = read_csv(root / "processed/daily_panel_v2.csv")
    assert daily.duplicated().sum() == daily.duplicated(KEY).sum() == 0
    assert daily.stkcd.str.fullmatch(r"[0-9]{6}").all()
    assert set(daily.trddt) == set(index.index)
    daily = daily.set_index(KEY, verify_integrity=True)
    assert daily.index[daily.course_row.eq(1)].sort_values().equals(course.index.sort_values())
    assert daily.course_row.isin([0, 1]).all()
    assert daily.bao_bar.isin([0, 1]).all() and daily.public_bar.isin([0, 1]).all()
    assert daily[["course_row", "bao_bar", "public_bar"]].any(axis=1).all()
    assert daily.loc[daily.course_row.eq(0), "close_adj"].isna().all()
    raw_fields = [field + "_raw" for field in OHLC]
    assert daily[raw_fields].notna().nunique(axis=1).eq(1).all()
    allowed = {"ret": "TB", "volume": "TB", "amount": "TBE",
               "open_raw": "BEQ", "high_raw": "BEQ", "low_raw": "BEQ", "close_raw": "BEQ"}
    for field, codes in allowed.items():
        source_col = "ohlc_source" if field in raw_fields else field + "_source"
        tags = daily[source_col]
        assert tags.notna().equals(daily[field].notna())
        assert tags.dropna().isin(list(codes)).all()
        assert daily.loc[tags.eq("B"), "bao_bar"].eq(1).all()
        assert daily.loc[tags.isin(["E", "Q"]), "public_bar"].eq(1).all()
    for field in ["ret", "close_adj", "volume", "amount"]:
        have = course[field].dropna()
        np.testing.assert_array_equal(daily.loc[have.index, field], have)
        if field != "close_adj":
            marked = daily.index[daily[field + "_source"].eq("T")]
            assert marked.sort_values().equals(have.index.sort_values())
    bao = read_csv(root / "processed/supplementary_quotes.csv").set_index(KEY, verify_integrity=True)
    public = read_csv(root / "cache/market_t6/public_quotes.csv").set_index(KEY, verify_integrity=True)
    assert daily.loc[daily.bao_bar.eq(1)].index.isin(bao.index).all()
    assert daily.loc[daily.public_bar.eq(1)].index.isin(public.index).all()
    for field in ["volume", "amount", *raw_fields]:
        src_col = "ohlc_source" if field in raw_fields else field + "_source"
        raw = field.removesuffix("_raw")
        for provider in allowed[field].replace("T", ""):
            vals = daily.loc[daily[src_col].eq(provider), field]
            source = bao if provider == "B" else public
            np.testing.assert_array_equal(vals, source.loc[vals.index, raw])
            if provider != "B":
                assert source.loc[vals.index, "provider"].eq(provider).all()
    bao_ret = daily.loc[daily.ret_source.eq("B"), "ret"]
    rows = bao.loc[bao_ret.index]
    np.testing.assert_allclose(bao_ret, rows.pctChg / 100, rtol=0, atol=1e-10)
    assert (bao_ret - (rows.close / rows.preclose - 1)).abs().le(1e-4).all()
    for field, source in {"tradestatus": "tradestatus", "preclose_raw": "preclose",
                          "isST": "isST", "turn_pct": "turn",
                          "foreAdjustFactor": "foreAdjustFactor",
                          "backAdjustFactor": "backAdjustFactor", "adjustFactor": "adjustFactor"}.items():
        values = daily.loc[daily[field].notna(), field]
        assert daily.loc[values.index, "bao_bar"].eq(1).all()
        np.testing.assert_array_equal(values, bao.loc[values.index, source])
    assert daily.tradestatus.dropna().isin([0, 1]).all()
    assert daily.ret.dropna().map(math.isfinite).all() and daily.ret.dropna().ge(-1).all()
    assert daily.close_adj_break.sum() == 5
    return daily, index


def check_pool(labels, pool):
    mapped = pool.rename(columns={"month": "signal_month", "stkcd": "stock_code",
                                  "evidence_grade": "membership_grade"})
    fields = ["signal_month", "stock_code", "signal_date", "membership_grade",
              "membership_status", "pool_status"]
    mapped["pool_status"] = mapped.pool_status.replace({"provisional": "candidate"})
    order = ["signal_month", "stock_code"]
    pd.testing.assert_frame_equal(labels[fields].sort_values(order).reset_index(drop=True),
                                  mapped[fields].sort_values(order).reset_index(drop=True))
    counts = labels.groupby("signal_month").size()
    assert len(counts) == 107 and counts.eq(500).all()
    assert not labels.duplicated(order).any()
    assert labels.trade_execution_status.eq("unconfirmed").all()


def check_value(actual, expected):
    if pd.isna(expected):
        assert pd.isna(actual)
    elif isinstance(expected, float):
        assert math.isclose(actual, expected, rel_tol=0, abs_tol=1e-12), (actual, expected)
    elif expected == "":
        assert pd.isna(actual) or actual == ""
    else:
        assert actual == expected, (actual, expected)


def day_bar_status(exists, opening, trade):
    if not exists:
        return "no_market_record"
    if trade == 0:
        return "confirmed_suspension"
    if trade == 1:
        return "normal_with_open" if opening else "normal_missing_open"
    return "open_trade_state_unknown" if opening else "record_without_open_or_trade_state"


def make_labels(daily, calendar, labels):
    sessions = list(calendar.index)
    positions = {date: i for i, date in enumerate(sessions)}
    calendar_months = calendar.groupby(calendar.index.str[:7]).apply(lambda x: list(x.index)).to_dict()
    returns = daily.ret.to_dict()
    from_bao = set(daily.index[daily.ret_source.eq("B")])
    enriched = []
    samples = []
    for month, group in labels.groupby("signal_month", sort=True):
        expected_signal = calendar_months[month][-1]
        signal_pos = positions[expected_signal]
        next_month = str(pd.Period(month, freq="M") + 1)
        hold = calendar_months.get(next_month, [])
        start, end = (hold[0], hold[-1]) if hold else ("", "")
        benchmark = math.prod(1 + calendar.ret[date] for date in hold) - 1 if hold else np.nan
        signal_period = "development" if expected_signal < "2021-01-01" else "out_of_sample"
        return_period = ("outside_archive" if not hold else
                         "development" if start < "2021-01-01" else "out_of_sample")
        assert group.signal_date.eq(expected_signal).all()
        assert group.signal_period.eq(signal_period).all() and group.return_period.eq(return_period).all()
        assert group.return_month.eq(next_month).all()
        if hold:
            assert sessions[signal_pos + 1] == start and expected_signal < start <= end
        first = daily.reindex(pd.MultiIndex.from_product([group.stock_code, [start]], names=KEY))
        prior = daily.reindex(pd.MultiIndex.from_product([group.stock_code, [expected_signal]], names=KEY))
        history = sessions[max(0, signal_pos - 59):signal_pos + 1]
        assert history[-1] == expected_signal
        chunk = []
        for row, entry, anchor in zip(group.itertuples(index=False), first.itertuples(), prior.itertuples()):
            code = row.stock_code
            r = [returns.get((code, day), math.nan) for day in hold]
            n = sum(math.isfinite(value) and value >= -1 for value in r)
            have_anchor = anchor.close_adj > 0 or anchor.close_raw > 0
            anchor_src = "T" if anchor.close_adj > 0 else anchor.ohlc_source if have_anchor else ""
            valid = bool(hold and have_anchor and n == len(hold))
            expected = math.prod(1 + value for value in r) - 1 if valid else np.nan
            if not hold:
                reason = "next_month_outside_archive"
            elif not have_anchor:
                reason = "anchor_and_daily_return_missing" if n != len(hold) else "no_signal_close_anchor"
            else:
                reason = "missing_daily_return" if n != len(hold) else ""
            bao_days = sum((code, day) in from_bao for day in hold)
            ret_source = ""
            if valid:
                ret_source = "baostock" if bao_days == len(hold) else "course+baostock" if bao_days else "course"
            for field, value in {"return_source": ret_source, "next_session_date": start, "return_end_date": end,
                                 "expected_trading_days": len(hold), "actual_valid_trading_days": n,
                                 "benchmark_monthly_return": benchmark, "return_valid": valid,
                                 "signal_close_anchor_present": have_anchor, "anchor_source": anchor_src,
                                 "monthly_return": expected, "return_invalid_reason": reason,
                                 "label_available_after_close": end if valid else ""}.items():
                check_value(getattr(row, field), value)
            for width in [20, 60]:
                observed = sum(math.isfinite(returns.get((code, day), math.nan)) for day in history[-width:])
                assert getattr(row, f"history_ret_days_{width}") == observed
                assert getattr(row, f"history_complete_{width}") == (observed == width)
            exists = entry.course_row == 1 or entry.bao_bar == 1 or entry.public_bar == 1
            has_open, has_close = entry.open_raw > 0, entry.close_raw > 0
            state = day_bar_status(exists, has_open, entry.tradestatus) if hold else "outside_archive"
            assert has_open == row.next_open_price_present
            assert (entry.tradestatus in (0, 1)) == row.next_open_trade_state_observed
            if has_open:
                assert pd.notna(entry.ohlc_source) and entry.ohlc_source == row.next_open_source
            missing_tail = sum(not math.isfinite(value) or value < -1 for value in r[1:])
            failures = []
            if not hold:
                failures.append("next_month_outside_archive")
            else:
                if not exists:
                    failures.append("no_first_session_market_record")
                else:
                    if not has_open:
                        failures.append("missing_first_session_open")
                    if not has_close:
                        failures.append("missing_first_session_close")
                if missing_tail:
                    failures.append("missing_subsequent_daily_returns")
            open_valid = not failures
            open_value = (entry.close_raw / entry.open_raw * math.prod(1 + value for value in r[1:]) - 1
                          if open_valid else np.nan)
            chunk.append(dict(
                feature_window_end_date=expected_signal,
                candidate_split_by_signal=signal_period,
                next_open_record_present=bool(hold and exists),
                next_open_close_price_present=has_close,
                next_open_observation_status=state,
                first_session_open_raw=entry.open_raw,
                first_session_close_raw=entry.close_raw,
                next_open_followup_expected_days=max(0, len(hold) - 1),
                next_open_followup_valid_days=max(0, len(hold) - 1) - missing_tail,
                next_open_return_valid=open_valid,
                next_open_monthly_return=open_value,
                next_open_return_invalid_reason="|".join(failures),
                next_open_label_available_after_close=end if open_valid else "",
            ))
            if valid and month in {"2016-02", "2018-05", "2020-12", "2021-09", "2023-02", "2024-11"}:
                if not samples or samples[-1][0] != month:
                    samples.append((month, code, start, end, n, expected, row.monthly_return))
        enriched.append(pd.DataFrame(chunk, index=group.index))
    result = labels.join(pd.concat(enriched))
    dec = result.loc[result.signal_month.eq("2020-12")]
    assert len(dec) == 500 and dec.signal_date.eq("2020-12-31").all()
    assert dec.next_session_date.eq("2021-01-04").all() and dec.return_end_date.eq("2021-01-29").all()
    assert dec.signal_period.eq("development").all() and dec.return_period.eq("out_of_sample").all()
    last = result.loc[result.signal_month.eq("2024-12")]
    assert len(last) == 500 and last[["monthly_return", "next_open_monthly_return"]].isna().all().all()
    assert last.next_open_return_invalid_reason.eq("next_month_outside_archive").all()
    assert result.return_valid.sum() == 52024
    assert result.next_open_monthly_return.notna().eq(result.next_open_return_valid).all()
    assert result.next_open_return_invalid_reason.ne("").eq(~result.next_open_return_valid).all()
    assert result.loc[result.next_open_return_valid, "next_open_monthly_return"].map(math.isfinite).all()
    pd.testing.assert_frame_equal(result[labels.columns], labels)
    return result, samples


def monthly_coverage(labels):
    statuses = ["normal_with_open", "open_trade_state_unknown", "confirmed_suspension",
                "normal_missing_open", "record_without_open_or_trade_state", "no_market_record",
                "outside_archive"]
    rows = []
    for month, group in labels.groupby("signal_month", sort=True):
        stats = dict(signal_month=month, signal_date=group.signal_date.iloc[0],
                     return_month=group.return_month.iloc[0], pool_status=group.pool_status.iloc[0],
                     membership_grade=group.membership_grade.iloc[0], candidates=len(group),
                     close_return_valid=int(group.return_valid.sum()),
                     next_open_return_valid=int(group.next_open_return_valid.sum()),
                     next_open_return_missing=int((~group.next_open_return_valid).sum()),
                     next_open_price_present=int(group.next_open_price_present.sum()),
                     history_complete_20=int(group.history_complete_20.sum()),
                     history_complete_60=int(group.history_complete_60.sum()))
        for status in statuses:
            selected = group.next_open_observation_status.eq(status)
            stats[status] = int(selected.sum())
            stats[status + "_return_valid"] = int((selected & group.next_open_return_valid).sum())
        assert sum(stats[s] for s in statuses) == len(group)
        assert sum(stats[s + "_return_valid"] for s in statuses) == stats["next_open_return_valid"]
        rows.append(stats)
    table = pd.DataFrame(rows)
    assert len(table) == 107 and table.candidates.eq(500).all()
    return table


def report(daily, index, labels, coverage, samples):
    b = coverage.loc[coverage.pool_status.eq("research_supported")]
    c = coverage.loc[coverage.pool_status.eq("candidate")]
    eligible_b = b.loc[b.signal_month.ne("2024-12")]
    missing = Counter(reason for reasons in labels.next_open_return_invalid_reason if reasons
                      for reason in reasons.split("|"))
    near_split = labels.loc[labels.signal_month.eq("2020-12")]
    windows = labels.groupby("signal_period").agg(
        rows=("stock_code", "size"), h20=("history_complete_20", "sum"),
        h60=("history_complete_60", "sum"))
    fields = {"课程复权收盘": "close_adj", "日收益": "ret", "成交量": "volume", "成交额": "amount",
              "未复权开盘": "open_raw", "未复权收盘": "close_raw", "交易状态": "tradestatus"}
    audit = []
    for title, field in fields.items():
        tag = {"open_raw": "ohlc_source", "close_raw": "ohlc_source", "close_adj": None,
               "tradestatus": None}.get(field, field + "_source")
        present = daily[field].notna()
        tags = daily[tag].value_counts() if tag else pd.Series({"T" if field == "close_adj" else "B": present.sum()})
        values = " / ".join(f"{provider} {count:,}" for provider, count in tags.sort_index().items())
        audit.append(f"| {title} | {present.sum():,} | {(~present).sum():,} | {values} |")
    sample_rows = [f"| {m} | {code} | {start} | {end} | {n} | {expected:.12f} | {stored:.12f} |"
                   for m, code, start, end, n, expected, stored in samples]
    by_grade = []
    for title, g in [("B", b), ("C", c), ("合计", coverage)]:
        by_grade.append(
            f"| {title} | {len(g)} | {g.candidates.sum():,} | {g.close_return_valid.sum():,} | "
            f"{g.next_open_return_valid.sum():,} | {g.normal_with_open_return_valid.sum():,} | "
            f"{g.open_trade_state_unknown_return_valid.sum():,} | "
            f"{g.confirmed_suspension_return_valid.sum():,} | {g.no_market_record.sum():,} | "
            f"{g.history_complete_20.sum():,} | {g.history_complete_60.sum():,} |")
    missing_rows = [f"| `{reason}` | {count:,} |" for reason, count in missing.most_common()]
    rf = index.riskfree
    return f"""# T7 最终独立验收与次日开盘收益

以 GitHub `{BASE}` 为基准。运行环境为 Python {sys.version.split()[0]}、pandas {pd.__version__}、NumPy {np.__version__}。使用本地课程包、T5 来源表、T6 面板及其公开行情缓存，无新增行情下载。原始包和两个 T6 面板在运行前后进行 SHA-256 比对。脚本在项目目录执行 `python3 -B code/06_final_validation.py` 即可重建三个数据及报告文件。

## 日频面板独立验收

共有 **{len(daily):,}** 个股票日、{len(index):,} 个交易日。重复全行 0 条，重复股票—交易日键 0 条。逐键比对课程原值、BaoStock 和定向公开报价。课程收益、成交量、成交额及复权收盘原值保留，BaoStock 填补收益另与 `pctChg / 100` 及当日收盘与前收关系比对。未复权 OHLC 每行从同一来源整组取值。5 条课程复权价格异常标记继续保留。交易状态只在有 BaoStock 证据时出现。

| 字段 | 有值 | 缺失 | 来源及条数 |
|---|---:|---:|---|
{chr(10).join(audit)}

T 为课程，B 为 BaoStock，E 为东方财富。零值与空值区分。没有股票日行和股票日行内字段缺失也分别记录。

## 收盘到收盘标签、样本划分及特征日期

107 个信号月均为 500 只，从 T5 独立核对股票代码、日期和资格证据。按课程指数原始日历取下一月全部交易日，用 Python `math.prod` 逐条复算 53,500 个候选记录的完整性和 **{labels.return_valid.sum():,}** 条有效收益，并核对锚点、来源、缺失原因、基准同期收益和标签可得日期。2024-12 全部 500 条记录保留，两类收益均为空。

| 信号月 | 股票 | 下一月首日 | 下一月末日 | 日收益数 | 独立复算 | T6 |
|---|---|---|---|---:|---:|---:|
{chr(10).join(sample_rows)}

开发期和样本外按 **信号日期** 划分，`candidate_split_by_signal` 与 T6 的 `signal_period` 相同。2020-12-31 属于开发期信号，持有窗为 2021-01-04 至 2021-01-29，{near_split.return_valid.sum()} 条有效收盘标签最早在 2021-01-29 收盘后可用。收益日历的样本外标记继续保留。训练或调参时按实际拟合时点截断两类标签，只有已观测标签才能使用。缺少盘中时刻证据时保守要求标签可得日严格早于拟合信号日。若开发集冻结于 2020 年末，须排除这批尚未观察到结果的 12 月信号标签。

逐行以原始交易日历重验 20/60 日窗口。窗口右端是信号月末交易日，含信号日收盘，未检测到窗口超出信号日或与信号日期错位。当天收盘价须等收盘后才可用于选股，本口径配合下一交易日执行。若采用月末收盘执行，需要明确订单截点并选择该时点之前可得的特征。当前检查覆盖日收益窗口，将来新增字段仍须验证可得时点。全量候选记录保留，未来收益及开盘状态均未参与期初分池。

| 信号期 | 候选股月 | 20 日完整 | 60 日完整 |
|---|---:|---:|---:|
{chr(10).join(f"| {key} | {row.rows:,} | {row.h20:,} | {row.h60:,} |" for key, row in windows.iterrows())}

## 次日开盘收益及逐月覆盖

`next_open_monthly_return = 首日未复权收盘价 / 首日未复权开盘价 × ∏(1 + 首日之后的日收益) − 1`。两价取同一来源。首日整日收益不参与连乘，月末信号收盘锚点只用于旧标签。下一月首日至末日由课程指数日历确定。缺失后续日收益保持空白。新标签使用已有日收益口径，包含可能混合的课程及 BaoStock 日收益，现金分红总收益口径仍待核实。这是按报价计算的毛收益。停牌报价仍可产生算术结果，状态列和覆盖表单列这类记录；该值不能作为可执行收益。交易执行状态继续为 `unconfirmed`。

| 等级 | 月数 | 候选股月 | 收盘标签完整 | 开盘标签可计算 | 其中状态正常 | 其中状态未知 | 其中已确认停牌 | 首日无记录 | 20 日完整 | 60 日完整 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(by_grade)}

B 级有下一月数据的 {len(eligible_b)} 个月中，每月可计算开盘收益的股票介于 {eligible_b.next_open_return_valid.min()} 至 {eligible_b.next_open_return_valid.max()} 只。逐月表包括有开盘无状态、明确停牌、有行情但缺开盘、无行情等互斥状态。缺失原因可并存，所以下表计数可以重复覆盖同一股票月。

| 原因 | 股月数量 |
|---|---:|
{chr(10).join(missing_rows)}

[逐月次日开盘覆盖](20_next_open_return_coverage.csv) · [v3 标签](../processed/monthly_return_labels_v3.csv)

## 无风险利率与交易成本

课程 `riskfree` 有 {rf.notna().sum():,} 个值，逐交易日存储，{rf.nunique()} 个不同取值，范围 {rf.min():.6f} 至 {rf.max():.6f}。复查原始字段与已有溯源，单位、计息频率、报价可得时间、换算基准和年化口径均未知。保留原值，暂缓基于该列的超额收益与 Sharpe 计算，等待课程说明或可核验替代数据。信息比率另需按持有窗口对齐基准收益。[T2 利率核验](07_followup_data_requirements.md)

佣金及最低收费宜按账户假设参数化，滑点及冲击按成交模型做敏感性分析。印花税按卖出方向和交易日期使用当时的政策税率。2023-08-28 起减半，样本期内因此至少需要两个税率区间。本轮未扣除任何成本。[财政部、税务总局公告](https://www.mof.gov.cn/jrttts/202308/t20230828_3904235.htm)

## 研究就绪结论

- **传统量化选股可以开始。** 以 B 级月末池及信号当日或更早的行情做研究。2021-09、2023-01、2023-02 为 C 级，资格证据不足，保留作敏感性分析。
- **个股机器学习可以开始。** 使用收盘到收盘标签和符合时点的特征。开盘标签可用于另行定义的预测任务，但其覆盖受来源及交易状态影响，分析时需单独核算。训练须按实际标签可得时间截断。
- **真实成交回测条件仍不足。** 需要补齐或核实关键开盘报价及状态、涨跌停和一字板、开盘流动性、费用参数、复权与公司行动。另外需要明确 C 级资格、无风险利率及后续特征时点。报价与正常状态只能用于覆盖统计。未进行因子设计、选股、训练或正式回测。
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-dir", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--destination", type=Path)
    args = parser.parse_args()
    root = args.project_dir.resolve(strict=True)
    dest = (args.destination or root).resolve()
    for path, expected in FIXED_INPUTS.items():
        assert sha256(root / path) == expected, f"Input differs from 791ecba: {path}"
    daily, index = source_check(root)
    v2 = read_csv(root / "processed/monthly_return_labels_v2.csv")
    check_pool(v2, read_csv(root / "processed/monthly_constituents.csv"))
    labels, samples = make_labels(daily, index, v2)
    coverage = monthly_coverage(labels)
    outputs = {
        "processed/monthly_return_labels_v3.csv": labels,
        "output/20_next_open_return_coverage.csv": coverage,
        "output/19_final_independent_validation.md": report(daily, index, labels, coverage, samples),
    }
    for path, expected in FIXED_INPUTS.items():
        assert sha256(root / path) == expected, f"Input changed during audit: {path}"
    for path in outputs:
        target = dest / path
        assert not target.is_symlink()
        target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=dest) as staging:
        staged = Path(staging)
        for path, data in outputs.items():
            file = staged / Path(path).name
            if isinstance(data, str):
                file.write_text(data, encoding="utf-8")
            else:
                data.to_csv(file, index=False, encoding="utf-8-sig")
        reread = read_csv(staged / "monthly_return_labels_v3.csv")
        pd.testing.assert_frame_equal(reread[v2.columns], v2)
        np.testing.assert_array_equal(reread.next_open_monthly_return, labels.next_open_monthly_return)
        for path in outputs:
            (staged / Path(path).name).replace(dest / path)
    print(f"{len(daily):,} 个唯一股票日；{len(labels):,} 个候选股月；"
          f"{labels.return_valid.sum():,} 条收盘标签复算通过；"
          f"{labels.next_open_return_valid.sum():,} 条开盘标签。")


if __name__ == "__main__":
    main()
