#!/usr/bin/env python3
"""Replay the fixed low-volatility study with auditable, targeted return repair."""
import gzip
import hashlib
import importlib
import json
import math
from pathlib import Path
import tarfile

import numpy as np
import pandas as pd

t8 = importlib.import_module("08_traditional_backtest")
f = t8.factor
BASE = "728b79e15d558ee746a9d48067a97591eade2bb8"
STRATEGY = {"low_volatility_20": "20日低波动", "low_volatility_60": "60日低波动", "momentum_20": "20日动量"}
MAIN = ("B_only", "low_volatility_20", 40, False, 5)
SPECS = [MAIN] + [("B_only","low_volatility_20",n,False,5) for n in (30,50)] + [
    ("B_only",s,40,False,5) for s in ("low_volatility_60","momentum_20")
] + [("B_only","low_volatility_20",40,False,bp) for bp in (0,10)]
CACHE = Path("cache/market_t9/eastmoney_targeted.json.gz")
PERIODS = ("development","out_of_sample","full")
KEY = f.KEY


def replay_quotes(frozen, calendar, daily):
    payload_hash = hashlib.sha256(frozen["response"].encode()).hexdigest()
    info = dict(public_request_url=frozen["url"], public_request_date=frozen["retrieved_date"],
                public_response_sha256=payload_hash, public_overlap_n=0, public_overlap_max_bp=np.nan)
    if frozen["exit_code"]:
        return {}, {}, info | {"free_provider_status":"request_failed"}
    body = json.loads(frozen["response"])
    result = body.get("data")
    if not result or result.get("code") != frozen["stock_code"]:
        return {}, {}, info | {"free_provider_status":"no_security_history"}
    lines = [x.split(",") for x in result.get("klines",[])]
    quotes = {x[0]: tuple(float(x[i]) for i in (2,5,8,9)) for x in lines if len(x) == 11}
    assert len(quotes) == len(lines)
    def infer(date):
        close, lots, pct, change = quotes[date]
        reference = round(close-change, 4)
        if close <= 0 or reference <= 0 or lots <= 0 or not all(map(math.isfinite,[close,reference,lots,pct])):
            return np.nan
        implied = close/reference-1
        return implied if implied >= -1 and abs(implied-pct/100) <= .000051 else np.nan

    overlap = []
    code = frozen["stock_code"]
    for date in quotes:
        if (code,date) not in daily.index:
            continue
        row = daily.loc[(code,date)]
        value = infer(date)
        if row.ret_source == "T" and math.isfinite(row.ret) and math.isfinite(value):
            overlap.append(abs(value-row.ret))
    n = len(overlap)
    worst = max(overlap, default=np.nan)
    info.update(public_overlap_n=n, public_overlap_max_bp=worst*10000)
    if n < 15 or worst > .0001000000001:
        return quotes, {}, info | {"free_provider_status":"overlap_insufficient" if n<15 else "overlap_mismatch"}
    approved = {}
    month = frozen["return_month"]
    sessions = calendar.index
    for date in sessions[sessions.str.startswith(month)]:
        if date not in quotes:
            continue
        i = sessions.get_loc(date)
        prev = sessions[i-1]
        if prev not in quotes:
            continue
        close, _, _, change = quotes[date]
        # Avoid source-dependent treatment at corporate actions or changing reference prices.
        if abs((close-change)-quotes[prev][0]) >= .005:
            continue
        value = infer(date)
        if math.isfinite(value):
            approved[date] = value
    return quotes, approved, info | {"free_provider_status":"passed_overlap"}


def repair(root, stage, pending):
    old, raw_hits = t8.audit_gaps(root, pending)
    assert raw_hits in (0, None)
    cache = stage/CACHE if (stage/CACHE).is_file() else root/CACHE
    fetched = {(x["stock_code"],x["return_month"]):x
               for x in json.loads(gzip.decompress(cache.read_bytes()))}
    assert set(fetched) == set(zip(pending.stock_code,pending.return_month))
    day = f.read(root/"processed/daily_panel_v2.csv",usecols=["stkcd","trddt","ret","ret_source"])
    day = day.loc[day.stkcd.isin(pending.stock_code)].set_index(["stkcd","trddt"],verify_integrity=True)
    with tarfile.open(root/"data.tar") as archive:
        idx = f.read(archive.extractfile("index_zz500.csv"),usecols=["trddt","ret"]).set_index("trddt",verify_integrity=True)
    audit = f.read(root/"output/17_unresolved_data_gaps.csv",usecols=["stkcd","trddt","reason","bao_request_status"])
    audit = audit.set_index(["stkcd","trddt"],verify_integrity=True)
    previous = old.set_index(KEY)
    outcomes = []
    for x in pending.itertuples():
        primary = previous.loc[(x.signal_month,x.stock_code)]
        code = x.stock_code
        dates = idx.index[idx.index.str.startswith(x.return_month)]
        quotes, qualified, provenance = replay_quotes(fetched[(code,x.return_month)],idx,day)
        r = day.ret.reindex(pd.MultiIndex.from_product([[code],dates],names=day.index.names))
        gaps = [date for (_,date),value in r.items() if not t8.valid_return(value)]
        added = {date:qualified[date] for date in gaps if date in qualified}
        remains = sorted(set(gaps)-added.keys())
        complete = not remains and not primary.anchor_still_missing
        existing_complete = pd.notna(primary.recovered_monthly_return)
        if existing_complete:
            recovered = primary.recovered_monthly_return
            status = "recovered_existing_source"
        elif complete:
            values = [added.get(date,value) for (_,date),value in r.items()]
            assert all(map(t8.valid_return,values))
            recovered = math.prod(1+v for v in values)-1
            status = "recovered_free_public"
        else:
            recovered = np.nan
            status = "still_unresolved"
        causes = [str(audit.loc[(code,date),"reason"]) for date in remains if (code,date) in audit.index]
        fail = []
        if primary.anchor_still_missing:
            fail.append("signal_anchor_missing")
        if remains:
            fail.append("unverified_holding_days")
        outcomes.append(dict(signal_month=x.signal_month,stock_code=code,
                             reconciliation_status=status,recovered_monthly_return=recovered,
                             original_missing_days=len(gaps),remaining_missing_days=0 if existing_complete else len(remains),
                             existing_source_additional_ret_days=primary.existing_source_additional_ret_days,
                             existing_source_additional_anchor=primary.existing_source_additional_anchor,
                             free_public_return_days=len(added),free_public_quote_days=sum(d in quotes for d in gaps),
                             free_public_admitted_date_returns="|".join(f"{d}:{v:.12g}" for d,v in sorted(added.items())),
                             absent_dates="|".join(remains) if not existing_complete else "",
                             existing_source_gap_reasons="|".join(sorted(set(causes))),
                             final_gap_reason="|".join(fail) if status=="still_unresolved" else "",
                             free_repair_status=("repaired" if status=="recovered_free_public" else
                                                 "quotes_present_no_full_admissible_chain" if any(d in quotes for d in gaps)
                                                 else "no_usable_response_for_missing_days"),**provenance))
    return pd.DataFrame(outcomes), hashlib.sha256(cache.read_bytes()).hexdigest()


def audit_t8_holdings(root, picks):
    old = f.read(root/"processed/traditional_portfolio_holdings.csv")
    old = old.loc[old.scenario.eq("B_only:low_volatility_20:40:all:5bp")]
    cols = KEY + ["selection_rank","target_weight"]
    pd.testing.assert_frame_equal(old[cols].sort_values(KEY).reset_index(drop=True),
                                  picks[cols].sort_values(KEY).reset_index(drop=True))


def portfolio_statistics(returns, holdings):
    scenarios = {key:g for key,g in returns.groupby("scenario")}
    common = set.intersection(*(set(g.loc[g.net_return.notna(),"return_month"]) for g in scenarios.values()))
    main = t8.scenario_name(MAIN)
    summary, robustness = [], []
    for key,g in scenarios.items():
        h = holdings.loc[holdings.scenario.eq(key)]
        for period in PERIODS:
            positions = h if period=="full" else h.loc[h.return_period.eq(period)]
            for record in t8.metrics(g,period,"own_complete_months"):
                record.update(holding_total=len(positions),holding_valued=int(positions.valuation_return_available.sum()),
                              holding_coverage=positions.valuation_return_available.mean())
                robustness.append(dict(record_type="own_sample",**record))
                if key==main:
                    summary.append(record)
            for record in t8.metrics(g,period,"common_months",common):
                robustness.append(dict(record_type="common_sample",**record))
        # Market states and years are diagnostics and never enter portfolio selection.
        ok = g.loc[g.net_return.notna()].copy()
        for var in ["development","out_of_sample","full"]:
            p = ok if var=="full" else ok.loc[ok.return_period.eq(var)]
            for kind, groups in [("year",p.groupby(p.return_month.str[:4])),
                                 ("market_state",p.groupby(np.where(p.benchmark_return.gt(0),"up","flat_or_down")))]:
                for bucket,s in groups:
                    a,b = t8.compound(s.net_return), t8.compound(s.benchmark_return)
                    robustness.append(dict(record_type=kind,scenario=key,period=var,bucket=bucket,valued_months=len(s),
                                           conditional_compound_return=a,benchmark_compound_return=b,compound_excess=a-b,
                                           mean_active_monthly_return=s.net_active_return.mean(),
                                           active_win_rate=s.net_active_return.gt(0).mean()))
        for period in PERIODS:
            p = ok if period=="full" else ok.loc[ok.return_period.eq(period)]
            for n in (1,3,6):
                best = p.sort_values(["net_active_return","return_month"],ascending=[False,True]).head(n)
                keep = p.drop(best.index)
                for record in t8.metrics(keep,"full","drop_top_active_months"):
                    record["period"] = period
                    robustness.append(dict(record_type="drop_top_active_months",bucket=str(n),
                                           removed_months="|".join(best.return_month),**record))
                loo = []
                if n == 1 and len(p)>1:
                    for i in p.index:
                        test=p.drop(i)
                        active=((1+test.net_return).prod()**(12/len(test))
                                -(1+test.benchmark_return).prod()**(12/len(test)))
                        loo.append(active)
                    robustness.append(dict(record_type="leave_one_out",scenario=key,period=period,
                                           valued_months=len(p),min_loo_annual_excess=min(loo),max_loo_annual_excess=max(loo)))
    return pd.DataFrame(summary),pd.DataFrame(robustness)


def charts(main, robust, stage):
    plt = f.chart_style()
    from matplotlib.ticker import PercentFormatter
    palette = ["#245f6d","#b36536"]
    dates = pd.to_datetime(main.return_month+"-01")+pd.offsets.MonthEnd()
    for label,title,field,ylabel in [
        ("06_low_volatility_nav","20日低波动40只：成本后净值","conditional_nav","条件净值"),
        ("07_low_volatility_drawdown","20日低波动40只：分段回撤","segment_drawdown","回撤")]:
        fig,ax=plt.subplots(figsize=(10.5,4.6),layout="constrained")
        for prefix,legend,color in zip(("net","benchmark"),("低波动组合","同月中证500"),palette):
            ax.plot(dates,main[prefix+"_"+field],color=color,marker=".",markersize=3,label=legend)
        if field=="segment_drawdown":
            ax.yaxis.set_major_formatter(PercentFormatter(1))
        ax.axvline(pd.Timestamp("2021-01-01"),linestyle=":",color="#64748b")
        ax.set(title=title,ylabel=ylabel,xlabel="持有收益月份")
        ax.legend(frameon=False)
        fig.supxlabel("缺月留空。竖虚线标记样本外起点。"+
                      ("连续区间从净值 1 计算回撤。" if field=="segment_drawdown" else "仅对有完整收益的月份复利。"),
                      fontsize=9)
        fig.savefig(stage/f"figures/{label}.png")
        plt.close(fig)
    key=t8.scenario_name(MAIN)
    annual=robust.query("record_type == 'year' and period == 'full' and scenario == @key")
    fig,ax=plt.subplots(figsize=(10.5,4.7),layout="constrained")
    x=np.arange(len(annual))
    ax.bar(x-.18,annual.conditional_compound_return,.36,color=palette[0],label="低波动组合")
    ax.bar(x+.18,annual.benchmark_compound_return,.36,color=palette[1],label="同月中证500")
    ax.set(xticks=x,xticklabels=[f"{r.bucket}\n{int(r.valued_months)}月" for r in annual.itertuples()],
           title="低波动组合逐年收益",xlabel="持有年及可估值月数",ylabel="条件复利收益")
    ax.axhline(0,color="#64748b",linewidth=.8)
    ax.yaxis.set_major_formatter(PercentFormatter(1))
    ax.legend(frameon=False)
    fig.savefig(stage/"figures/08_low_volatility_annual_returns.png")
    plt.close(fig)
    fig,ax=plt.subplots(figsize=(10.5,5.2),layout="constrained")
    d=robust.query("record_type == 'common_sample' and valuation_basis == 'net'")
    keys=[t8.scenario_name(s) for s in SPECS]
    y=np.arange(len(keys))
    for i,(period,name,color) in enumerate(zip(PERIODS,("开发期","样本外"),palette)):
        values=d.loc[d.period.eq(period)].set_index("scenario").reindex(keys)
        ax.barh(y+(i-.5)*.32,values.annual_excess_return,.32,color=color,
                label=f"{name}（{int(values.valued_months.iloc[0])}月）")
    ax.set(yticks=y,yticklabels=[f"{STRATEGY[s[1]]}／{s[2]}只／滑点{s[4]}bp" for s in SPECS],
           title="预设稳健性情景的净年化超额",xlabel="共同月份对中证500的年化超额")
    ax.invert_yaxis()
    ax.xaxis.set_major_formatter(PercentFormatter(1))
    ax.axvline(0,color="#64748b",linewidth=.8)
    fig.legend(loc="outside lower center", ncols=2, frameon=False)
    fig.savefig(stage/"figures/09_low_volatility_robustness.png")
    plt.close(fig)


def report(root, stats, robust, main, hold, repairs, cache_hash):
    rate=t8.rate
    num=t8.number
    key=t8.scenario_name(MAIN)
    names={"development":"开发期","out_of_sample":"样本外","full":"全样本"}
    ic=f.read(root/"output/21_factor_ic_summary.csv").query("record_type == 'summary'")
    q=f.read(root/"output/22_factor_quantile_returns.csv").query("record_type == 'monotonicity'")
    ic_rows=[]
    for period in PERIODS[:2]:
        for factor in ("volatility_20","volatility_60"):
            a=ic.loc[ic.factor.eq(factor)&ic.period.eq(period)].iloc[0]
            b=q.loc[q.factor.eq(factor)&q.period.eq(period)].iloc[0]
            ic_rows.append(f"| {names[period]} | {factor.split('_')[1]}日波动 | {int(a.n_ic_months)} | "
                           f"{num(a.mean_ic)} | {num(a.icir)} | {a.nw_p_two_sided:.4g} | "
                           f"{rate(b.q5_minus_q1)} | {'下降' if b.decreasing_all else '非单调'} |")
    net=stats.query("valuation_basis == 'net'").set_index("period")
    gross=stats.query("valuation_basis == 'gross'").set_index("period")
    metrics=[]
    for p in PERIODS:
        r=net.loc[p]
        metrics.append(f"| {names[p]} | {int(r.valued_months)}/{int(r.selected_months)}/{int(r.calendar_months)} | "
                       f"{rate(r.holding_coverage)} | {rate(r.conditional_compound_return)} | "
                       f"{rate(gross.loc[p,'conditional_annual_return'])} | {rate(r.conditional_annual_return)} | "
                       f"{rate(r.conditional_annual_volatility)} | {rate(r.within_segment_max_drawdown)} | "
                       f"{num(r.sharpe_rf0)} | {rate(r.paired_benchmark_annual_return)} | "
                       f"{rate(r.annual_excess_return)} | {num(r.information_ratio)} | {rate(r.mean_turnover)} |")
    common=robust.query("record_type == 'common_sample' and valuation_basis == 'net'")
    sen=[]
    for spec in SPECS:
        a=common.loc[common.scenario.eq(t8.scenario_name(spec))].set_index("period")
        sen.append(f"| {STRATEGY[spec[1]]} | {spec[2]} | {spec[4]} | "
                   f"{rate(a.loc['development','annual_excess_return'])} | "
                   f"{rate(a.loc['out_of_sample','annual_excess_return'])} | "
                   f"{num(a.loc['out_of_sample','information_ratio'])} |")
    yr=robust.query("record_type == 'year' and period == 'out_of_sample' and scenario == @key")
    yr_rows=[f"| {r.bucket} | {int(r.valued_months)} | {rate(r.conditional_compound_return)} | "
             f"{rate(r.benchmark_compound_return)} | {rate(r.compound_excess)} |" for r in yr.itertuples()]
    states=robust.query("record_type == 'market_state' and period == 'out_of_sample' and scenario == @key")
    st="，".join(f"{'指数上涨' if r.bucket=='up' else '指数平盘或下跌'} {int(r.valued_months)} 个月，平均净主动月收益 {rate(r.mean_active_monthly_return)}" for r in states.itertuples())
    drop=robust.query("record_type == 'drop_top_active_months' and period == 'out_of_sample' and scenario == @key and valuation_basis == 'net'")
    drop_text="，".join(f"剔除最强 {r.bucket} 个月后为 {rate(r.annual_excess_return)}" for r in drop.itertuples())
    loo=robust.query("record_type == 'leave_one_out' and period == 'out_of_sample' and scenario == @key").iloc[0]
    old=hold.loc[~hold.return_valid]
    recovered=int(old.valuation_return_available.sum())
    remain=main.loc[main.valuation_status.eq("incomplete_selected_returns"),"return_month"].tolist()
    n_req=repairs.public_response_sha256.ne(hashlib.sha256(b"").hexdigest()).sum()
    n_pass=repairs.free_provider_status.eq("passed_overlap").sum()
    o, dev=net.loc["out_of_sample"],net.loc["development"]
    return f"""# 中证500低波动率主动选股研究

## 1. 研究背景与问题提出

研究问题是月末从当时的中证500成分股中买入过去波动率较低的40只股票，能否提高风险调整后的收益。T9 在提交 `{BASE}` 上固定策略，并分别进行开发期与样本外评价。选择低波动作为主方案基于开发期负向 IC 和关于风险约束的经济假说。开发期组合收益也是需要通过的独立检验。40 只及 20 日窗口按研究方案固定，样本外结果未用于改参数。

## 2. 数据来源与样本构造

数据包括课程个股、指数与利率，重建历史成分资格，T6 统一日线及 T7 收盘到收盘标签。每月先保留原 500 只候选，主分析使用 B 级研究支持名单，2021-09、2023-01、2023-02 信号月排除。2024-12 信号超出持有收益档案范围。

在所有预设情景中，仅对原选中但收益缺失的 {len(repairs)} 个股票月查询东方财富免费日线，{n_req} 个返回响应，{n_pass} 个通过重叠检验。其余请求无有效回包，免费行情是否存在仍待核实。每个股票月须有至少 15 个课程重叠日且最大收益偏差不超过 1bp。以未复权收盘价和当日涨跌额反推参考价，校验供应商显示涨跌幅的舍入误差。目标日须有正成交量且前一交易日收盘价与推算参考价一致，避免对异常参考价、停牌或公司行为做推测。原始响应及请求状态已固化，压缩包 SHA-256 为 `{cache_hash}`。补数只进入持仓估值且保留旧标签。[东方财富日线接口](https://push2his.eastmoney.com/api/qt/stock/kline/get)

## 3. 投资策略设计

采用截止到信号日前一个交易日的最近 20 日有效日收益样本标准差。必须有完整观察窗，同分按股票代码排序。信号日月末收盘理论执行，持有至下月末。2020-12-31 信号使用截至 2020-12-30 的信息，2021-01 持有收益属于样本外。20 日动量与 60 日低波动使用相同日历、股票池和成本口径。

## 4. 低波动率因子的经济逻辑

杠杆约束和跟踪基准考核可能促使投资者买入高风险股票争取高回报。对高波动、彩票型收益的偏好也可能抬高这类股票估值。低波动组合可能在下跌期更抗跌，而在高弹性股票主导的上涨期落后。当前样本外实测为{st}。这些为一致性证据，无法确认风险约束、行业配置或投资者偏好各自的贡献。本文使用个股总波动率，区别于文献中的市场贝塔。[Baker、Bradley 与 Wurgler（2011）](https://www.hbs.edu/ris/Publication%20Files/Benchmarks%20as%20Limits%20to%20Arbitrage_4c97001f-33d4-426e-8c74-6fbc00b3482e.pdf) · [Frazzini 与 Pedersen（2014）](https://doi.org/10.1016/j.jfineco.2013.10.005)

## 5. 因子有效性检验

以下为 T8 全横截面统一标签的统计检验。T9 补数只针对已入选持仓，维持原 IC 样本可避免让新增数据集中于低波动排序最前端。IC 是逐月横截面 Spearman，p 值使用三阶 Newey–West 双侧检验。高减低指波动率最高和最低五分组的月均收益差。

| 区间 | 因子 | IC月数 | 平均IC | ICIR | p值 | 五组高减低 | 单调性 |
|---|---|---:|---:|---:|---:|---:|---|
{chr(10).join(ic_rows)}

IC 衡量排序相关性。开发期20日波动率的五组收益不单调，且高低端平均收益差接近零。集中买入40只会改变行业和个股权重，并形成不同于全横截面的风险暴露，再叠加交易成本，开发期负 IC 与组合跑输可以同时出现。

## 6. 投资组合构建方法

40 只各 2.5%，全额多头，无杠杆。原始低波动持仓逐月与 T8 的股票代码、名次及权重完全一致。主策略原先缺收益的入选股月共 {len(old)} 个，修复 {recovered} 个，剩余 {len(old)-recovered} 个。仍无法完整估值的收益月份为 {'、'.join(remain) or '无'}。缺失收益留空，保留原名单与权重。补齐个股后的完整组合月数与 T8 相同，因为涉及的两个月仍有其他持仓缺失。每只股票的来源、失败原因、目标日和补齐结果见覆盖表。[逐股覆盖](29_final_holding_coverage.csv)

## 7. 回测方法与评价指标

完整组合月按权重加总个股全月收益。所有收益及风险指标与完全匹配的中证500价格指数月份比较。条件累计收益为可估值月复利，年化使用 12 除以可估值月数作指数，波动率为月度样本标准差乘根号12，IR 为月主动收益均值除以其标准差再乘根号12。年化超额为策略和同期指数复利年化之差。最大回撤按连续可估值区间逐段从净值1计算。缺月隔断真实净值路径，完整日历年化及回撤留空。Sharpe 使用零月度无风险利率近似，课程利率口径仍未知。换手是买卖权重变化绝对值之和的一半，在有决策的月份计算。缺失上期收益时使用上期目标权重近似，排除月后从现金重新起算。

| 区间 | 完整／已选／日历月 | 逐股覆盖率 | 净累计 | 毛年化 | 净年化 | 净波动 | 分段净回撤 | Sharpe | 指数年化 | 年化超额 | IR | 换手 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(metrics)}

## 8. 开发期实证结果

开发期组合净年化 {rate(dev.conditional_annual_return)}，同期指数年化 {rate(dev.paired_benchmark_annual_return)}，年化超额 {rate(dev.annual_excess_return)}。方向明确的负 IC 在本期未转化为正组合超额。开发期结果没有触发再选窗口或股票数量。

## 9. 样本外实证结果

样本外已选 {int(o.selected_months)} 个月中，{int(o.valued_months)} 个月完整估值（{rate(o.valued_months/o.selected_months)}），占 48 个日历月的 {rate(o.valued_months/o.calendar_months)}。逐股收益覆盖率为 {rate(o.holding_coverage)}。净年化 {rate(o.conditional_annual_return)}，年化超额 {rate(o.annual_excess_return)}，IR {num(o.information_ratio)}。开发期与样本外的组间收益形态及市场环境差异支持分期评价。行业、风格及不同月份的数据缺口亦可能改变相对结果，本数据无法识别其因果作用。

| 年份 | 完整月数 | 净累计 | 同期指数 | 累计收益差 |
|---|---:|---:|---:|---:|
{chr(10).join(yr_rows)}

单独移除任何一个样本外已估值月，年化超额介于 {rate(loo.min_loo_annual_excess)} 和 {rate(loo.max_loo_annual_excess)}。原年化超额为 {rate(o.annual_excess_return)}，{drop_text}。按月主动收益选择被剔除月份，仅用于事后集中度诊断。

## 10. 稳健性检验

下表所有情景使用共同可估值月。0、5、10bp 指单边滑点，佣金和卖出印花税均保留。未用样本外数据选取任何参数。

| 规则 | 股票数 | 滑点bp | 开发净年化超额 | 样本外净年化超额 | 样本外IR |
|---|---:|---:|---:|---:|---:|
{chr(10).join(sen)}

## 11. 交易成本分析

佣金双边各 3bp，基准滑点双边各 5bp。印花税只对卖出征收，2023-08-28 前 10bp，自该日起 5bp。组合尽量使用收益漂移后的权重测成交量。成本按调仓前资产比例扣减、再乘持有期收益因子。样本外平均单边换手 {rate(o.mean_turnover)}，平均单月成本 {rate(o.mean_cost,3)}，毛到净年化超额从 {rate(gross.loc['out_of_sample','annual_excess_return'])} 降至 {rate(o.annual_excess_return)}。交易成本与滑点均属经济假设。[财政部单边征税](https://www.mof.gov.cn/zhengwuxinxi/caizhengxinwen/200809/t20080919_76432.htm) · [财政部、税务总局减半公告](https://www.mof.gov.cn/jrttts/202308/t20230828_3904235.htm)

## 12. 研究结论与局限性

20日低波动率具有横截面统计证据，适合作为期中考试最终传统策略，用于呈现从因子到组合的研究和分期检验。其开发期未战胜基准，样本外结论仅适用于已估值月份，缺口集中在特定月份可能影响代表性。真实收盘成交、涨跌停、流动性、公司行为、成分公告可见时间和无风险利率仍是限制。此处未开展机器学习。

运行 `python3 -B code/09_low_volatility_final.py` 可从此前交付物及冻结回包重建。依赖 pandas、NumPy、SciPy、Matplotlib 及中文字体。
"""


def main():
    root, stage=f.cli(__doc__)
    panel=t8.inputs(root,stage)
    ranks=t8.rank_before_labels(panel)
    ranks["low_volatility_60"]=-ranks.volatility_60
    fixed={s:t8.select(ranks,s) for s in SPECS}
    audit_t8_holdings(root,fixed[MAIN][1])
    labels=f.label_join(root,panel)
    chosen=pd.concat([pick[KEY] for _,pick in fixed.values()]).drop_duplicates()
    pending=chosen.merge(labels,on=KEY,validate="one_to_one").query("not return_valid")
    repairs,digest=repair(root,stage,pending)
    outcomes=labels[KEY+["monthly_return","return_valid","return_invalid_reason"]].merge(repairs,on=KEY,how="left",validate="one_to_one")
    benchmark=labels.groupby("return_month").benchmark_monthly_return.first().to_dict()
    result=[t8.invest(decisions,picks,outcomes,benchmark,s) for s,(decisions,picks) in fixed.items()]
    returns=pd.concat([x[0] for x in result],ignore_index=True)
    holdings=pd.concat([x[1] for x in result],ignore_index=True)
    main,hold=result[0]
    for table in [hold,holdings]:
        assert table.loc[table.return_valid,"valuation_monthly_return"].equals(table.loc[table.return_valid,"monthly_return"])
        assert table.loc[table.reconciliation_status.eq("still_unresolved"),"valuation_monthly_return"].isna().all()
    assert main.loc[main.valuation_status.eq("incomplete_selected_returns"),["gross_return","net_return"]].isna().all().all()
    assert hold.groupby("signal_month").size().eq(40).all() and hold.target_weight.eq(.025).all()
    stats, robust=portfolio_statistics(returns,holdings)
    cols=KEY+["return_month","return_period","selection_rank","target_weight","return_valid","valuation_return_available",
              "monthly_return","valuation_monthly_return","return_invalid_reason","reconciliation_status"]
    coverage=hold[cols+list(repairs.columns.difference(cols))].copy()
    coverage["existing_sources_cover_holding_return"]=coverage.reconciliation_status.isin(["provided_v3","recovered_existing_source"])
    coverage["free_source_coverage_status"]=coverage.free_repair_status.fillna("already_complete")
    outputs={"output/27_final_backtest_metrics.csv":stats,"output/28_final_robustness.csv":robust,
             "output/29_final_holding_coverage.csv":coverage,
             "processed/low_volatility_final_returns.csv":returns,
             "processed/low_volatility_final_holdings.csv":holdings}
    for name,frame in outputs.items():
        frame.to_csv(stage/name,index=False,encoding="utf-8-sig")
    (stage/"output/26_low_volatility_final_research.md").write_text(
        report(root,stats,robust,main,hold,repairs,digest),encoding="utf-8")
    charts(main,robust,stage)
    print(hold.reconciliation_status.value_counts().to_string())
    print(stats.loc[stats.valuation_basis.eq("net"),["period","valued_months","holding_coverage","conditional_annual_return","annual_excess_return"]].to_string(index=False))


if __name__=="__main__":
    main()
