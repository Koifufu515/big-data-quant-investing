#!/usr/bin/env python3
"""T6: read-only source reconciliation and monthly CSI 500 research labels."""
import argparse
import gzip
import hashlib
import json
import os
import sys
import tarfile
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

KEY = ["stkcd", "trddt"]
BASE = "e0b2f520ca37fa7128bca8130d43bd5d8b8ae142"
ARCHIVE = "2bac5bed1488cb181b7b29757f02199d6d2d4f91171847817fdd1214d222e0ea"
LFS = "3d0aa6695fc75107bba7cd6792a6db70d9d26aced0a000875f2a4d670a05b5e5"
START, END, SPLIT = "2016-02-01", "2024-12-31", "2021-01"
PRICE = ["open","high","low","close"]
SOURCE_INPUTS = [
    "大数据与量化投资2026期中考试试卷A.pdf", "data.tar", "processed/daily_panel.csv",
    "processed/monthly_panel.csv", "output/historical_constituents.csv",
    "processed/monthly_constituents.csv", "processed/supplementary_quotes.csv",
    "output/12_constituent_final_report.md", "output/13_quote_supplement_audit.csv",
    "output/14_quote_supplement_report.md", "output/11_signal_return_alignment.csv",
]


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda:f.read(1024*1024), b""):
            h.update(block)
    return h.hexdigest()


def inventory(root):
    previous_code = sorted((root/"code").glob("0[0-4]_*.py"))
    assert len(previous_code)==5
    previous_output = [p for p in (root/"output").iterdir() if p.is_file() and
                       (p.name.startswith("constituent_") or p.name[:2] in
                        {f"{i:02d}" for i in range(15)} or p.name=="historical_constituents.csv")]
    required = sorted(set(SOURCE_INPUTS) | {str(p.relative_to(root)) for p in previous_code+previous_output}
                      | {"code/fetch_constituents.py"})
    items = {name:( (root/name).stat().st_size, digest(root/name)) for name in required}
    assert items["data.tar"][1] == ARCHIVE
    assert items["processed/daily_panel.csv"] == (152472887, LFS), "T3 requires full LFS data"
    return items


def read_csv(path, **kw):
    return pd.read_csv(path, dtype={"stkcd":str}, float_precision="round_trip", low_memory=False, **kw)


def distinct(frame, title, counts):
    exact = int(frame.duplicated().sum())
    compact = frame.drop_duplicates()
    conflicts = int(compact.duplicated(KEY, keep=False).sum())
    counts[title] = (exact, conflicts)
    assert conflicts == 0, f"{title}: conflicting rows for {conflicts} keys"
    return compact


def valid_ret(s):
    return np.isfinite(s) & s.ge(-1)


def source_frames(root, evidence):
    counts = {}
    with tarfile.open(root/"data.tar") as t:
        assert set(t.getnames()) == {"zz500_component_20241231.csv","index_zz500.csv"}
        with t.extractfile("zz500_component_20241231.csv") as f:
            teacher = read_csv(f, usecols=KEY+["ret","close_adj","volume","amount"],
                               encoding="gb18030", encoding_errors="surrogateescape")
        with t.extractfile("index_zz500.csv") as f:
            index = read_csv(f,usecols=["trddt","ret","riskfree"])
    teacher = distinct(teacher,"课程行情",counts)
    index = index.sort_values("trddt").set_index("trddt",verify_integrity=True)
    days = index.index
    assert days[0] == START and days[-1] == END and set(teacher.trddt)==set(days)
    assert index.ret.notna().all() and valid_ret(index.ret).all()
    t3 = read_csv(root/"processed/daily_panel.csv",usecols=KEY+["stock_row_present","close_adj_break"])
    assert t3.loc[t3.stock_row_present].shape[0]==len(teacher) and not t3.duplicated(KEY).any()
    breaks = pd.MultiIndex.from_frame(t3.loc[t3.close_adj_break,KEY])
    assert len(breaks)==5
    pool = read_csv(root/"processed/monthly_constituents.csv")
    assert pool.groupby("month").size().eq(500).all() and pool.month.nunique()==107
    assert not pool.duplicated(["month","stkcd"]).any()
    month_ends = pd.Series(days, index=days).groupby(days.str[:7]).last()
    assert pool.signal_date.eq(pool.month.map(month_ends)).all()

    bao = read_csv(root/"processed/supplementary_quotes.csv",usecols=[
        *KEY,"code",*PRICE,"preclose","volume","amount","pctChg","adjustflag","tradestatus",
        "isST","turn","retrieved_date","foreAdjustFactor","backAdjustFactor","adjustFactor"])
    bao = distinct(bao,"BaoStock 补充表",counts)
    assert bao.adjustflag.eq(3).all() and bao.code.str[-6:].eq(bao.stkcd).all()
    audit = read_csv(root/"output/13_quote_supplement_audit.csv")
    audit = audit.loc[audit.record_type.eq("code")].set_index("stkcd",verify_integrity=True)
    assert audit.ret_overlap.sum()>0 and audit.ret_overlap.sum()==audit.ret_within_one_bp.sum()
    trusted = set(audit.index[audit.quote_error.astype(str).eq("0") &
                        audit.ret_overlap.eq(audit.ret_within_one_bp)])
    overlap = teacher[KEY+["ret"]].merge(bao[KEY+["pctChg"]],on=KEY,validate="one_to_one")
    comparable = valid_ret(overlap.ret) & valid_ret(overlap.pctChg/100)
    bad_codes = set(overlap.loc[comparable & overlap.ret.sub(overlap.pctChg/100).abs().gt(.0001000000001),"stkcd"])
    trusted -= bad_codes
    ext = read_csv(evidence)
    ext = distinct(ext,"公开定向行情",counts)
    assert ext.provider.isin(["E","Q"]).all()
    assert ext.loc[ext.provider.eq("Q"),"amount"].isna().all()
    assert ext.response_sha256.str.fullmatch(r"[0-9a-f]{64}").all()
    assert ext[PRICE].gt(0).to_numpy().all()
    return teacher, index, pool, bao, ext, audit, trusted, breaks, counts, int(comparable.sum()), bad_codes


def check_local_cache(root, teacher, bao):
    location = root/"cache/baostock_t5"
    if not location.is_dir():
        return (False,0,0,0,0)
    files = sorted(location.glob("??.??????.json.gz"))
    source_by_code = {code:group.set_index("trddt") for code,group in bao.groupby("code")}
    teacher_by_code = {code:group.set_index("trddt").ret for code,group in teacher.groupby("stkcd")}
    verified = comparable = within = success = 0
    for file in files:
        with gzip.open(file,"rt") as h:
            payload = json.load(h)
        if payload["quote"]["error_code"]!="0":
            continue
        success += 1
        code = payload["code"]
        q = payload["quote"]
        if not q["rows"]:
            continue
        raw = pd.DataFrame(q["rows"],columns=q["fields"]).set_index("date",verify_integrity=True)
        if code in source_by_code:
            staged = source_by_code[code]
            expected = raw.loc[staged.index, PRICE+["preclose","volume","amount","pctChg","tradestatus"]].apply(pd.to_numeric,errors="coerce")
            np.testing.assert_allclose(staged[expected.columns], expected, rtol=1e-13, atol=1e-12,equal_nan=True)
            verified += len(staged)
        if code[-6:] in teacher_by_code:
            pair = pd.concat([teacher_by_code[code[-6:]],pd.to_numeric(raw.pctChg,errors="coerce")/100],
                             axis=1,join="inner")
            f = valid_ret(pair.iloc[:,0]) & valid_ret(pair.iloc[:,1])
            comparable += int(f.sum())
            within += int((f & pair.iloc[:,0].sub(pair.iloc[:,1]).abs().le(.0001000000001)).sum())
    assert comparable==within
    return (True,len(files),success,verified,comparable)


def required_keys(pool, days):
    pos = pd.Series(np.arange(len(days)),index=days)
    signals = pool[["month","signal_date"]].drop_duplicates().sort_values("month")
    signals["start"] = signals.signal_date.map(pos)
    signals["end"] = signals.start.shift(-1,fill_value=-1).astype(int)
    members = pool.merge(signals,on=["month","signal_date"],validate="many_to_one")
    keys = []
    for code, group in members.groupby("stkcd"):
        a = group.start.to_numpy()
        b = group.end.to_numpy()
        holding = np.zeros(len(days),bool)
        feature = np.zeros(len(days),bool)
        anchor = np.zeros(len(days),bool)
        opens = np.zeros(len(days),bool)
        for start,end in zip(a,b):
            feature[max(0,start-59):start+1] = True
            anchor[start] = True
            if end >= 0:
                holding[start+1:end+1] = True
                opens[start+1] = True
        used = feature|holding
        keys.append(pd.DataFrame(dict(stkcd=code,trddt=days[used],anchor=anchor[used],
                       hold=holding[used],feature=feature[used],next_open=opens[used])))
    needed = pd.concat(keys,ignore_index=True).set_index(KEY,verify_integrity=True)
    return needed,signals


def merge_daily(teacher, bao, public, needed, trusted, breaks):
    t = teacher.set_index(KEY,verify_integrity=True)
    b = bao.set_index(KEY,verify_integrity=True)
    e = public.set_index(KEY,verify_integrity=True)
    b = b.loc[b.index.intersection(needed.index)]
    e = e.loc[e.index.intersection(needed.index)]
    ids = t.index.union(b.index).union(e.index).sort_values()
    original = t.reindex(ids)
    b = b.reindex(ids)
    e = e.reindex(ids)
    d = pd.DataFrame(index=ids)
    d["course_row"] = ids.isin(t.index).astype("int8")
    d["close_adj"] = original.close_adj
    d["close_adj_break"] = ids.isin(breaks).astype("int8")
    from_bao = b.pctChg.div(100).round(8)
    b_price_formula = b.close.div(b.preclose).sub(1)
    ret_ok = valid_ret(from_bao) & b.close.gt(0) & b.preclose.gt(0)
    ret_ok &= from_bao.sub(b_price_formula).abs().le(.0001)
    ret_ok &= ids.get_level_values("stkcd").isin(trusted)
    course_ok = valid_ret(original.ret)
    d["ret"] = original.ret.where(course_ok).combine_first(from_bao.where(ret_ok))
    d["ret_source"] = np.select([course_ok, ~course_ok & ret_ok],["T","B"],default="")
    for field in ["volume","amount"]:
        bv = b[field].where(b[field].ge(0))
        from_teacher = original[field].notna()
        d[field] = original[field].combine_first(bv)
        d[field+"_source"] = np.select([from_teacher,bv.notna()],["T","B"],default="")
    em_amount = d.amount.isna() & e.amount.ge(0)
    d.loc[em_amount,"amount"] = e.loc[em_amount,"amount"].astype(float)
    d.loc[em_amount,"amount_source"] = "E"
    d["volume"] = d.volume.astype("Int64")
    has_b = b[PRICE].gt(0).all(axis=1)
    has_e = e[PRICE].gt(0).all(axis=1) & ~has_b
    for field in PRICE:
        d[field+"_raw"] = b[field].where(has_b).combine_first(e[field].where(has_e))
    d["ohlc_source"] = np.select([has_b,has_e],["B",e.provider.fillna("").to_numpy()],default="")
    d["preclose_raw"] = b.preclose.where(b.preclose.gt(0))
    d["tradestatus"] = b.tradestatus.astype("Int8")
    d["isST"] = b.isST.astype("Int8")
    d["turn_pct"] = b.turn
    for field in ["foreAdjustFactor","backAdjustFactor","adjustFactor"]:
        d[field] = b[field]
    d["bao_bar"] = b.adjustflag.eq(3).astype("int8")
    d["public_bar"] = e.response_sha256.notna().astype("int8")
    assert not d.index.has_duplicates
    for field in ["ret","close_adj","volume","amount"]:
        have = original[field].notna()
        if field == "ret":
            have &= course_ok
        np.testing.assert_array_equal(d.loc[have,field].astype(float),original.loc[have,field])
    assert d["ret"].notna().eq(d.ret_source.ne("")).all()
    assert d.ret_source.eq("B").sum() == (~course_ok & ret_ok).sum()
    assert d.loc[d.course_row.eq(0),"close_adj"].isna().all()
    return d


def classify_gaps(needed, daily, audit):
    values = daily.reindex(needed.index)
    d = needed.copy()
    d["missing_ret"] = d.hold & values.ret.isna()
    d["missing_anchor"] = d.anchor & ~values.close_adj.gt(0) & ~values.close_raw.gt(0)
    d["feature_ret_missing"] = d.feature & values.ret.isna()
    d["missing_open"] = d.next_open & ~values.open_raw.gt(0)
    d["open_status_unverified"] = d.next_open & values.open_raw.gt(0) & values.tradestatus.isna()
    d["volume_missing"] = values.volume.isna()
    d["amount_missing"] = values.amount.isna()
    gaps = d.loc[d.iloc[:,4:].any(axis=1)].copy()
    status = values.loc[gaps.index,["tradestatus","course_row","bao_bar","public_bar"]]
    codes = gaps.index.get_level_values("stkcd")
    dates = gaps.index.get_level_values("trddt")
    lookup = audit.reindex(codes)
    ipo = lookup.ipodate.fillna("").to_numpy()
    end = lookup.outdate.fillna("").to_numpy()
    request = lookup.quote_error.fillna("not_requested").astype(str).to_numpy()
    gaps["trade_status"] = status.tradestatus
    gaps["bao_request_status"] = request
    gaps["reason"] = np.select([
        (ipo!="")&(dates<ipo), (end!="")&(dates>=end),
        status.tradestatus.eq(0).fillna(False).to_numpy(dtype=bool),
        status.public_bar.eq(1).to_numpy(),
        request=="not_requested", request!="0",
        status.bao_bar.eq(1).to_numpy(),
    ],["before_listing","delisted","confirmed_suspension","public_price_only_or_trade_status_unknown",
       "bao_not_requested","bao_request_failed","bao_present_required_field_missing"],
       default="no_qualified_source_for_key")
    assert gaps.reason.notna().all()
    return gaps.reset_index()


def labels_for_months(pool, signals, index, daily):
    days = index.index
    rows = []
    for signal in signals.itertuples():
        group = pool.loc[pool.month.eq(signal.month)].sort_values("stkcd")
        codes = group.stkcd.tolist()
        next_month = str(pd.Period(signal.month, freq="M")+1)
        row = group[["stkcd","signal_date","evidence_grade","pool_status","membership_status"]].rename(
            columns={"stkcd":"stock_code","evidence_grade":"membership_grade"}).reset_index(drop=True)
        row.insert(0,"signal_month",signal.month)
        row["return_month"] = next_month
        row["pool_status"] = row.pool_status.replace({"provisional":"candidate"})
        row["signal_period"] = "development" if signal.month<SPLIT else "out_of_sample"
        row["return_period"] = ("outside_archive" if signal.end<0 else
                                "development" if next_month<SPLIT else "out_of_sample")
        start_lookup = pd.MultiIndex.from_product([codes,[signal.signal_date]],names=KEY)
        anchor = daily.reindex(start_lookup)
        ok_anchor = anchor.close_adj.gt(0) | anchor.close_raw.gt(0)
        row["signal_close_anchor_present"] = ok_anchor.to_numpy()
        row["anchor_source"] = np.select([anchor.close_adj.gt(0),anchor.close_raw.gt(0)],
                                         ["T",anchor.ohlc_source.fillna("").to_numpy()],default="")
        for width in (20,60):
            hist = days[max(0,signal.start-width+1):signal.start+1]
            history_keys = pd.MultiIndex.from_product([codes,hist],names=KEY)
            values = daily.ret.reindex(history_keys).notna().to_numpy().reshape(len(codes),len(hist))
            row[f"history_ret_days_{width}"] = values.sum(axis=1)
            row[f"history_complete_{width}"] = row[f"history_ret_days_{width}"].eq(width)
        row["trade_execution_status"] = "unconfirmed"
        n = 0 if signal.end<0 else signal.end-signal.start
        row["expected_trading_days"] = n
        if not n:
            row["next_session_date"] = ""
            row["return_end_date"] = ""
            row["actual_valid_trading_days"] = 0
            row["return_valid"] = False
            row["monthly_return"] = np.nan
            row["benchmark_monthly_return"] = np.nan
            row["return_invalid_reason"] = "next_month_outside_archive"
            row["return_source"] = ""
            row["next_open_status"] = "outside_archive"
            row["next_open_price_present"] = False
            row["next_open_trade_state_observed"] = False
            row["next_open_source"] = ""
        else:
            hold = days[signal.start+1:signal.end+1]
            keys = pd.MultiIndex.from_product([codes,hold],names=KEY)
            bars = daily.reindex(keys)
            rets = bars.ret.to_numpy().reshape(len(codes),n)
            good = np.isfinite(rets) & (rets>=-1)
            count = good.sum(axis=1)
            ok = ok_anchor.to_numpy() & (count==n)
            baocount = bars.ret_source.eq("B").to_numpy().reshape(len(codes),n).sum(axis=1)
            row["next_session_date"] = hold[0]
            row["return_end_date"] = hold[-1]
            row["actual_valid_trading_days"] = count
            row["return_valid"] = ok
            row["monthly_return"] = np.where(ok,np.prod(1+rets,axis=1)-1,np.nan)
            row["benchmark_monthly_return"] = (1+index.loc[hold,"ret"]).prod()-1
            row["return_invalid_reason"] = np.select([
                ~ok_anchor.to_numpy() & (count<n), ~ok_anchor.to_numpy(), count<n],
                ["anchor_and_daily_return_missing","no_signal_close_anchor","missing_daily_return"],default="")
            row["return_source"] = np.select([ok & (baocount==0),ok & (baocount==n),ok],
                                               ["course","baostock","course+baostock"],default="")
            firstday = bars.iloc[::n]
            opened = firstday.open_raw.gt(0).to_numpy()
            suspended = firstday.tradestatus.eq(0).fillna(False).to_numpy(dtype=bool)
            normal = firstday.tradestatus.eq(1).fillna(False).to_numpy(dtype=bool)
            row["next_open_price_present"] = opened
            row["next_open_trade_state_observed"] = suspended | normal
            row["next_open_source"] = firstday.ohlc_source.fillna("").to_numpy()
            row["next_open_status"] = np.select([suspended,opened & normal,opened],
                                                 ["suspended","normal_with_open","open_trade_state_unknown"],
                                                 default="missing_open")
        row["label_available_after_close"] = row.return_end_date.where(row.return_valid,"")
        rows.append(row)
    result = pd.concat(rows,ignore_index=True)
    assert len(result)==53500 and result.groupby("signal_month").size().eq(500).all()
    assert not result.duplicated(["signal_month","stock_code"]).any()
    assert result.monthly_return.notna().eq(result.return_valid).all()
    assert result.return_invalid_reason.ne("").eq(~result.return_valid).all()
    assert result.loc[result.signal_month.eq("2020-12"),"return_period"].eq("out_of_sample").all()
    return result


def coverage_by_month(labels):
    rows = labels.assign(
        candidate=1, valid=labels.return_valid.astype(int),
        mixed=labels.return_source.eq("course+baostock"), bao_only=labels.return_source.eq("baostock"),
        next_open_available=labels.next_open_price_present, next_open_state_observed=labels.next_open_trade_state_observed,
        next_open_normal=labels.next_open_status.eq("normal_with_open"),
        next_open_suspended=labels.next_open_status.eq("suspended"),
        next_open_unknown=labels.next_open_status.eq("open_trade_state_unknown"),
        missing_anchor=~labels.signal_close_anchor_present,
        missing_holding_ret=labels.actual_valid_trading_days.lt(labels.expected_trading_days),
    )
    fields = ["candidate","valid","mixed","bao_only","next_open_available","next_open_normal",
              "next_open_suspended","next_open_unknown","next_open_state_observed","missing_anchor","missing_holding_ret",
              "history_complete_20","history_complete_60"]
    result = rows.groupby(["signal_month","signal_date","return_month","return_period","pool_status","membership_grade"],
                          as_index=False)[fields].sum()
    assert result.candidate.eq(500).all() and result.valid.sum()==labels.return_valid.sum()
    return result


def md_table(headers, rows):
    escape = lambda r: "| "+" | ".join(str(v).replace("|","&#124;") for v in r)+" |"
    return "\n".join([escape(headers),escape(["---"]*len(headers)),*(escape(r) for r in rows)])


def reports(items, teacher, daily, labels, coverage, gaps, counts, cache_result, comparable, bad_codes, evidence, attempts):
    comparable_gt = int(valid_ret(teacher.ret).sum())
    cache, cache_n, cache_ok, cache_verified, cache_pairs = cache_result
    assets = md_table(("既有资产","字节","SHA-256"), [(name,n,h) for name,(n,h) in items.items()])
    fields = md_table(("字段","T","B","E","Q","无值"),[
        (f, int(daily[f+"_source"].eq("T").sum()), int(daily[f+"_source"].eq("B").sum()),
         int(daily[f+"_source"].eq("E").sum()),0,int(daily[f].isna().sum())) for f in ("ret","volume","amount")
    ]+[
        ("未复权 OHLC",0,int(daily.ohlc_source.eq("B").sum()),int(daily.ohlc_source.eq("E").sum()),int(daily.ohlc_source.eq("Q").sum()),
         int(daily.ohlc_source.eq("").sum())),
        ("close_adj",int(daily.close_adj.notna().sum()),0,0,0,int(daily.close_adj.isna().sum())),
    ])
    source = f"""# T6 · 数据资产与来源合并审计

基准 GitHub `main` 提交 `{BASE}`。试卷、课程档案、T1–T5 产物与处理脚本已盘点。本地 `daily_panel.csv` 为 152,472,887 字节，SHA-256 与远端 Git LFS 对象一致。缓存{'存在' if cache else '缺失'}，检查到 {cache_n:,} 个证券响应文件、{cache_ok:,} 个成功响应，独立核对 {cache_verified:,} 条已交付 BaoStock 数据和 {cache_pairs:,} 条课程重叠收益。无本地缓存时可用已提交的 T5 补充行情及逐证券来源审计复现；缓存提供本机独立复核。

<details>
<summary>资产及校验值</summary>

{assets}

</details>

## 实际合并

课程原表有 **{len(teacher):,} 个唯一股票日**，其中 **{comparable_gt:,} 个有效日 ret**，另有 {len(teacher)-comparable_gt} 个无有效收益的课程日。最终 **{len(daily):,} 条**，新增 **{int(daily.course_row.eq(0).sum()):,} 个外部股票日**。数据范围是考试日期内全部原始行与复核后的目标补充行。较短窗口采用 20/60 个观测交易日作为覆盖诊断，不构造因子。月末股票池及持有窗先固定，后续数据只用于核算覆盖。

{fields}

来源字段 `T` 表示课程，`B` 表示 BaoStock，`E` 表示东方财富，Q 表示腾讯，空白表示缺失。未复权 OHLC 以整组字段择源。前收、交易状态、ST、换手率和复权因子仅来自 BaoStock，使用原字段，`bao_bar` 与 `public_bar` 表明来源行存在。课内 `close_adj` 原值以及五条倍率断点标记保留。单位为价格和成交额元、成交量股、日收益小数、换手率百分比。有效课程 ret、原有量额逐键保留。字段缺口按源验证后补充，最终面板未合成未复权前收或新复权序列。

BaoStock 的 `pctChg / 100` 使用 T5 重叠检验与本轮 {comparable:,} 条有效重叠再核对，存在超阈值的代码数 {len(bad_codes)}，此类代码的该来源收益禁止补值。个股填充值须通过单行 `close/preclose − 1` 核对，容差 1bp。课程从无覆盖的代码使用来源级重叠证据及行级公式核验；该规则不认证分红总收益。停牌使用明确的 `tradestatus=0`，原始日收益为空时保持缺失；供应商实报的 0 可以使用。

{md_table(("输入","折叠完全重复","冲突键涉及行"),[(k,*v) for k,v in counts.items()])}

完全重复折叠，非同值重复报错。原 TSV/CSV、此前研究文件均只读，产物发出前重新校验输入哈希。在期中考试目录内用 Python 3 和 pandas、NumPy 运行 `python3 -B code/05_build_unified_panel.py` 可重建面板与审计。需要检出原 Git LFS 数据文件。T5 本机原始缓存仅用于额外核对，缺少缓存时不影响面板结果。

## 免费行情的小样本与扩大查询

试验代码为 000540、300114、601868、600039、000998。东方财富未复权接口四个代码得到历史响应，300114 无数据。601868 和 600039 有 1,990 个可与原始 BaoStock 日线核对的日键，四个 OHLC 字段逐项均相符，成交额在相对 0.01% 容差内全符；成交量由手换算至股后存在整手舍入，退回已有精确股数。涨跌幅 1,981/1,990 条在 1bp 内，存在四舍五入及口径差。对无重叠的 000540、000998，以课程收益和量额作额外可比核验。东方财富共 2,204 个有效课程收益可比键，2,200 个在 1bp 内。课内复权价和外部原价不直接比较。

东方财富扩大查询集中返回错误。对同样五个代码试用腾讯未复权日线，300114、601868、600039 和 BaoStock 的 3,192 个可比键逐项 OHLC 均相符。腾讯没有纳入成交量、成交额、收益和交易状态，只使用 OHLC。按缺开盘、锚点和成交额优先定向扩展，记录于 `cache/market_t6/public_attempts.csv`。该表保留 24 个东方财富和 12 个腾讯目标查询结果。五只试验股改用固定日期区间后，腾讯再次返回 HTTP 501，本轮未从该渠道取得可用于目标缺口的新行情。纳入构建的原始 OHLC 及成交额日期片段由 `cache/market_t6/public_quotes.csv` 固化（SHA-256 `{digest(evidence)}`）。东方财富报出的舍入收益和成交量均未纳入；当前试验未提供交易状态。BaoStock 单连接复测返回 10002007 网络接收错误，沿用已取得且验证的缓存。 [东方财富免费日线入口](https://push2his.eastmoney.com/api/qt/stock/kline/get) · [腾讯免费日线入口](https://web.ifzq.gtimg.cn/appstock/app/fqkline/get) · [BaoStock 字段说明](https://www.baostock.com/mainContent?file=pythonAPI.md)

来源取得记录数为 {len(attempts)} 个代码请求，状态分布见下表。

{md_table(("结果","代码数"),[(f"{p} / {status}", n) for (p,status),n in attempts.groupby(["provider","result"]).size().items()])}
"""
    supported = labels.pool_status.eq("research_supported")
    complete = labels.return_valid
    main = coverage[coverage.pool_status.eq("research_supported")]
    doubtful = coverage[~coverage.pool_status.eq("research_supported")]
    missing = labels.loc[~complete & labels.expected_trading_days.gt(0)]
    by_month = missing.signal_month.value_counts().head(8)
    troublesome = missing.stock_code.value_counts().head(8)
    rates = md_table(("类型","信号月","股票月","实际完整标签","20 日完整历史","60 日完整历史",
                      "有开盘价","交易状态已知","有开盘且交易状态正常","有开盘但交易状态未知"),
        [(title,len(c),int(c.candidate.sum()),int(c.valid.sum()),int(c.history_complete_20.sum()),
          int(c.history_complete_60.sum()),int(c.next_open_available.sum()),int(c.next_open_state_observed.sum()),int(c.next_open_normal.sum()),int(c.next_open_unknown.sum()))
         for title,c in [("B 级",main),("C 级",doubtful),("全部",coverage)]])
    ready=f"""# T6 · 考试研究数据可用性

## 试卷要求

试卷 A 卷要求传统主动选股（60%），在当时有效的中证 500 成分中每月选 30–50 只，禁止做空和杠杆。依据月末可用信息形成决策，在月末收盘或下一交易日开盘执行。需给出策略原理、数据与组合规则、净值、年化收益与波动、最大回撤、Sharpe、相对指数的年化超额和信息比率、归因及稳健性。机器学习题（40%）允许使用指数或成分股，需明确定义目标、标签可观测性、时间排序验证、滚动更新、重叠标签隔离和预测／投资效果。开发期 2016–2020，最终样本外 2021–2024。考试最终提交 Word 分析报告与代码。试卷未规定 252 日特征窗。 [试卷 A 卷](../大数据与量化投资2026期中考试试卷A.pdf)

## 107 个月与实际标签

107 个信号月均保留 500 只候选，共 53,500 个股票月。104 个 B 级月份标记 `research_supported`；2021-09、2023-01、2023-02 为 C 级，继续保留个股资格未知标记。先固定股票池，再核验收益，缺少未来行情的股票仍保留。成分资格、标签完整和交易可执行性分别输出。

{rates}

收盘到收盘研究标签实际生成 **{int(complete.sum()):,} 个**，其中 B 级 **{int((supported & complete).sum()):,} 个**。分母 53,500 含 2024-12 的 500 个无下一月记录，剩余样本内不完整股月 {len(missing):,} 个。2020-12-31 的信号对应 2021-01-04 起的样本外标签，标签期末收盘后才可观测。每个完整标签必须有期初收盘锚点及下一月所有原始或已通过审查的补充日收益，按 `∏(1+ret)-1` 计算。基准是课程价格指数同窗连乘。下月覆盖未参与期初资格判定。

[逐月有效数量和来源等级](16_monthly_coverage_by_grade.csv) · [逐股月标签](../processed/monthly_return_labels_v2.csv)

## 剩余问题

样本内无有效标签较多的月份和股票如下，详细股票日、原因和受影响字段见缺口表。年度开头历史覆盖按课内日历统计，早期不足的 20/60 日窗口保持不完整。

{md_table(("信号月","无完整标签股票数"),by_month.items())}

{md_table(("代码","样本内缺标签月数"),troublesome.items())}

{md_table(("未解决股票日主因","行数"),gaps.reason.value_counts().items())}

20/60 日指标表示窗口内日收益连续可用，为数据盘点；价格类特征还需核查口径、倍率断点及信息时点。开盘价与 `tradestatus=1` 只说明存在日线报价及正常交易状态，真实撮合还需核验涨跌停、一字板、费用、开盘流动性与可提交时点。所有行的 `trade_execution_status` 保留为 `unconfirmed`。开盘价为空的记录无法据此估计次日开盘收益。

- 传统量化研究可使用 B 级月末股票池、已验证历史日收益、原始量额和完整收盘持有期标签。C 级截面可作敏感性诊断，资格不足以进入严格口径。
- 个股机器学习可用 B 级完整标签作为监督目标。特征计算按信号时点截断，训练集还须按期末可观测时点截断和处理重叠。完整标签比例不构成筛选期初股票池的规则。
- 真实成交回测仍受成分证据、交易状态与价格、费用、公司行动及供应商补充不足限制。课内 `riskfree` 的原值留在课内文件，单位和年化仍待确认。

[逐股票日剩余缺口](17_unresolved_data_gaps.csv) · [来源审计](15_source_merge_audit.md)
"""
    return source, ready


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-dir",type=Path,default=Path(__file__).resolve().parents[1])
    parser.add_argument("--destination",type=Path)
    parser.add_argument("--evidence-dir",type=Path)
    args = parser.parse_args()
    if not __debug__:
        parser.error("asserts must be enabled")
    root = args.project_dir.resolve(strict=True)
    out = (args.destination or root).resolve()
    evidence = (args.evidence_dir or root/"cache/market_t6").resolve(strict=True)
    admitted = evidence/"public_quotes.csv"
    attempts = pd.read_csv(evidence/"public_attempts.csv")
    items = inventory(root)
    teachers,index,pool,bao,public,audit,trusted,breaks,duplicates,comparable,bad = source_frames(root,admitted)
    cache = check_local_cache(root,teachers,bao)
    needed,signals = required_keys(pool,index.index)
    daily = merge_daily(teachers,bao,public,needed,trusted,breaks)
    labels = labels_for_months(pool,signals,index,daily)
    coverage = coverage_by_month(labels)
    gaps = classify_gaps(needed,daily,audit)
    source, ready = reports(items, teachers, daily, labels, coverage, gaps, duplicates, cache,
                            comparable,bad,admitted,attempts)
    assert inventory(root)==items
    destinations = {
        "processed/daily_panel_v2.csv":daily.reset_index(),
        "processed/monthly_return_labels_v2.csv":labels,
        "output/16_monthly_coverage_by_grade.csv":coverage,
        "output/17_unresolved_data_gaps.csv":gaps,
        "output/15_source_merge_audit.md":source,
        "output/18_exam_data_readiness.md":ready,
    }
    for name in destinations:
        path = out/name
        assert not path.is_symlink()
        path.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=out) as staging:
        for name,content in destinations.items():
            path = Path(staging)/Path(name).name
            if isinstance(content,str):
                path.write_text(content,encoding="utf-8")
            else:
                content.to_csv(path,index=False,encoding="utf-8-sig")
        for name in destinations:
            os.replace(Path(staging)/Path(name).name,out/name)
    print(f"{len(daily):,} 日频行，{len(labels):,} 股月，{labels.return_valid.sum():,} 完整收益标签",flush=True)


if __name__=="__main__":
    main()
