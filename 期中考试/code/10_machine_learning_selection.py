#!/usr/bin/env python3
"""Fit expanding-window CSI 500 stock selection models and replay T9 valuation."""
import importlib
import json
import math
from pathlib import Path
import sys
import tarfile

import numpy as np
import pandas as pd
from sklearn import __version__ as sklearn_version
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

t8 = importlib.import_module("08_traditional_backtest")
t9 = importlib.import_module("09_low_volatility_final")
f = t8.factor
KEY = f.KEY
BASE = "5b55bd6dc49593d9fa4beff316222a1a1f215968"
MODELS = {
    "Ridge": dict(alpha=1.0),
    "RandomForest": dict(n_estimators=200,max_depth=8,min_samples_leaf=30,max_features=.8,random_state=42,n_jobs=-1),
    "HistGradientBoosting": dict(learning_rate=.05,max_iter=150,max_leaf_nodes=15,min_samples_leaf=50,
                                 l2_regularization=1.,random_state=42,early_stopping=False),
}
FEATURES = {
    **{f"momentum_{n}":(n,"复利连乘 ∏(1+r)−1") for n in (5,20,60)},
    **{f"volatility_{n}":(n,"日收益样本标准差") for n in (20,60)},
    **{f"downside_volatility_{n}":(n,"sqrt(mean(min(r,0)^2))，目标为零日收益") for n in (20,60)},
    **{f"max_drawdown_{n}":(n,"包含起点净值1的最大回撤幅度，非负") for n in (20,60)},
    "beta_60":(60,"个股收益与指数协方差除以指数方差"),
    "correlation_60":(60,"同窗日收益 Pearson 相关系数"),
    "idiosyncratic_volatility_60":(60,"带截距市场模型残差 sqrt(SSE/(n−2))"),
}
XCOLS = [*FEATURES, *(k+"_rank" for k in FEATURES)]
PERIODS = ("validation","development_holdout","out_of_sample","development","full")
MAIN_T9 = t8.scenario_name(t9.MAIN)


def stage_name(month):
    if month < "2018-02":
        return "initial_training"
    if month <= "2020-01":
        return "validation"
    if month <= "2020-12":
        return "development_holdout"
    if month <= "2024-12":
        return "out_of_sample"
    return "outside_archive"


def features(root):
    panel = t8.inputs(root, root)
    panel = panel.loc[panel.pool_status.eq("research_supported")].copy()
    meta = KEY + ["signal_date","factor_cutoff_date","return_month","return_period","pool_status","membership_status","membership_grade"]
    panel = panel[meta+list(FEATURES)[:5]]
    with tarfile.open(root/"data.tar") as archive:
        idx = f.read(archive.extractfile("index_zz500.csv"), usecols=["trddt","ret"]).set_index("trddt",verify_integrity=True).ret
    sessions = idx.index
    assert sessions.is_monotonic_increasing and np.isfinite(idx).all()
    returns = f.read(root/"processed/daily_panel_v2.csv",usecols=["stkcd","trddt","ret"])
    returns = returns.pivot(index="stkcd",columns="trddt",values="ret").reindex(columns=sessions)
    for month, group in panel.groupby("signal_month",sort=True):
        cutoff = group.factor_cutoff_date.iloc[0]
        end = sessions.get_loc(cutoff)
        assert group.factor_cutoff_date.eq(cutoff).all() and group.signal_date.eq(sessions[end+1]).all()
        for n in (20,60):
            dates = sessions[max(0,end-n+1):end+1]
            r = returns.reindex(index=group.stock_code,columns=dates).to_numpy()
            good = np.isfinite(r).all(axis=1) & (len(dates)==n)
            r = r[good]
            rows = group.index[good]
            panel.loc[group.index,f"downside_volatility_{n}"] = np.nan
            panel.loc[group.index,f"max_drawdown_{n}"] = np.nan
            panel.loc[rows,f"downside_volatility_{n}"] = np.sqrt(np.mean(np.minimum(r,0)**2,axis=1))
            nav = np.column_stack([np.ones(len(r)), np.cumprod(1+r,axis=1)])
            panel.loc[rows,f"max_drawdown_{n}"] = np.max(1-nav/np.maximum.accumulate(nav,axis=1),axis=1)
            np.testing.assert_allclose(np.prod(1+r,axis=1)-1,group.loc[rows,f"momentum_{n}"],atol=1e-12)
            np.testing.assert_allclose(r.std(axis=1,ddof=1),group.loc[rows,f"volatility_{n}"],atol=1e-12)
            assert group[f"momentum_{n}"].notna().eq(good).all()
            if n==60:
                m=idx.loc[dates].to_numpy()
                centered=m-m.mean()
                y=r-r.mean(axis=1,keepdims=True)
                ss=np.sum(centered**2)
                prod=np.sum(y*centered,axis=1)
                beta=prod/ss if ss else np.full(len(rows),np.nan)
                corr_den=np.sqrt(ss*np.sum(y**2,axis=1))
                corr=np.divide(prod,corr_den,out=np.full(len(rows),np.nan),where=corr_den>0)
                panel.loc[rows,"beta_60"]=beta
                panel.loc[rows,"correlation_60"]=corr
                panel.loc[rows,"idiosyncratic_volatility_60"]=np.sqrt(np.sum((y-beta[:,None]*centered)**2,axis=1)/(n-2))
        n=5
        dates=sessions[max(0,end-n+1):end+1]
        r=returns.reindex(index=group.stock_code,columns=dates).to_numpy()
        val=np.prod(1+r,axis=1)-1 if len(dates)==n else np.full(len(group),np.nan)
        np.testing.assert_allclose(val,group.momentum_5,atol=1e-12,equal_nan=True)
    for name in FEATURES:
        panel[name+"_rank"]=panel.groupby("signal_month")[name].rank(pct=True)
    panel["stage"]=panel.return_month.map(stage_name)
    assert panel.groupby("signal_month").size().eq(500).all() and not panel.duplicated(KEY).any()
    audit=[]
    for period,g in [("all_B",panel),*panel.groupby("stage")]:
        for name in XCOLS:
            base=name.removesuffix("_rank")
            n, formula=FEATURES[base]
            if name.endswith("_rank"):
                formula="当月500只B级池中可得值的百分位排名，平秩取平均；"+formula
            audit.append(dict(stage=period,feature=name,window_sessions=n,definition=formula,
                              information_cutoff="factor_cutoff_date (previous trading day close)",
                              n_rows=len(g),n_missing=int(g[name].isna().sum()),missing_rate=g[name].isna().mean()))
    v=f.read(root/"processed/monthly_return_labels_v3.csv")
    cols=KEY+["monthly_return","benchmark_monthly_return","return_valid","return_invalid_reason",
              "label_available_after_close","next_session_date","return_end_date"]
    panel=panel.merge(v[cols],on=KEY,validate="one_to_one")
    panel["target"]=panel.monthly_return-panel.benchmark_monthly_return
    assert panel.target.notna().equals(panel.return_valid)
    dates=panel.loc[panel.return_valid,["return_month","next_session_date","return_end_date","label_available_after_close"]].drop_duplicates()
    dates=dates.sort_values("return_month")
    assert dates.return_month.is_unique and dates.label_available_after_close.equals(dates.return_end_date)
    assert (dates.next_session_date.iloc[1:].to_numpy()>dates.return_end_date.iloc[:-1].to_numpy()).all()
    return panel,pd.DataFrame(audit)


def model(name):
    classes={"Ridge":Ridge,"RandomForest":RandomForestRegressor,"HistGradientBoosting":HistGradientBoostingRegressor}
    steps=[SimpleImputer(strategy="median",keep_empty_features=True,add_indicator=False)]
    if name=="Ridge":
        steps.append(StandardScaler())
    return make_pipeline(*steps,classes[name](**MODELS[name]))


def model_input(x):
    # Indicators exist even if a feature has no missing observations in a particular training fold.
    return np.column_stack([x,x.isna().to_numpy(dtype=float)])


def predict_scores(estimator, x):
    """Aggregate fitted trees in a fixed order and avoid platform-specific BLAS flags for scores."""
    prepared=estimator[:-1].transform(x)
    fitted=estimator.steps[-1][1]
    if isinstance(fitted,RandomForestRegressor):
        return np.mean([tree.predict(prepared) for tree in fitted.estimators_],axis=0)
    if isinstance(fitted,Ridge):
        return np.sum(prepared*fitted.coef_,axis=1)+fitted.intercept_
    return fitted.predict(prepared)


def permutation(estimator, x, y, base, month):
    use=np.isfinite(y)
    if use.sum()<10:
        return []
    original=f.spearman(pd.Series(base[use]),pd.Series(y[use]))
    if not math.isfinite(original):
        return []
    rng=np.random.default_rng(42+pd.Period(month,freq="M").ordinal)
    scores=[]
    for col in FEATURES:
        changes=[]
        for _ in range(3):
            shifted=x.copy()
            shifted[[col,col+"_rank"]]=x[[col,col+"_rank"]].iloc[rng.permutation(len(x))].to_numpy()
            pred=predict_scores(estimator,model_input(shifted))
            changes.append(original-f.spearman(pd.Series(pred[use]),pd.Series(y[use])))
        finite=np.array(changes)[np.isfinite(changes)]
        scores.append(dict(feature=col,return_month=month,n_pairs=int(use.sum()),
                           repetitions=len(finite),mean_ic_drop=finite.mean() if len(finite) else np.nan))
    return scores


def train(panel, stages, names):
    predictions, log, importance = [], [], []
    for signal,g in panel.loc[panel.stage.isin(stages)].groupby("signal_month",sort=True):
        date=g.signal_date.iloc[0]
        start=g.next_session_date.iloc[0]
        history=panel.loc[panel.return_valid & panel.label_available_after_close.lt(date) &
                          panel.return_end_date.lt(start) & panel.signal_month.lt(signal)]
        assert len(g)==500 and len(history)>1000 and g.factor_cutoff_date.lt(date).all()
        assert history.label_available_after_close.lt(date).all() and history.return_end_date.lt(start).all()
        assert history.signal_month.is_monotonic_increasing
        y=history.target.to_numpy()
        x=model_input(history[XCOLS])
        xv=g[XCOLS]
        test=model_input(xv)
        for name in names:
            est=model(name)
            with threadpool_limits(limits=4):
                if name=="Ridge":
                    # On macOS Accelerate can leave FP flags after a finite dense BLAS calculation.
                    # Independently verify the fitted penalized normal equations before using coefficients.
                    with np.errstate(divide="ignore",over="ignore",invalid="ignore"):
                        est.fit(x,y)
                    fitted=est.steps[-1][1]
                    z=est[:-1].transform(x)
                    residual=y-predict_scores(est,x)
                    np.testing.assert_allclose(np.einsum("ij,i->j",z,residual),fitted.alpha*fitted.coef_,
                                               rtol=0,atol=1e-7)
                    assert abs(residual.mean()) < 1e-12
                else:
                    est.fit(x,y)
                values=predict_scores(est,test)
                if g.stage.iloc[0]=="out_of_sample":
                    importance.extend(permutation(est,xv,g.target.to_numpy(),values,g.return_month.iloc[0]))
            assert np.isfinite(values).all()
            result=g[KEY+["signal_date","factor_cutoff_date","return_month","return_period","pool_status",
                           "membership_status","membership_grade","stage"]].copy()
            result["model"]=name
            result["prediction_asof"]=date+" pre_close (Asia/Shanghai)"
            result["predicted_excess_return"]=values
            predictions.append(result)
            log.append(dict(model=name,model_version=f"sklearn-{sklearn_version}/{name}-t10",
                            parameters=json.dumps(MODELS[name],sort_keys=True),signal_month=signal,
                            signal_date=date,return_month=g.return_month.iloc[0],stage=g.stage.iloc[0],
                            n_train=len(history),n_train_cross_sections=history.signal_month.nunique(),
                            last_label_available=history.label_available_after_close.max(),
                            last_train_return_end=history.return_end_date.max(),test_return_start=start,
                            test_return_end=g.return_end_date.iloc[0],n_predictions=len(g),
                            prediction_asof=result.prediction_asof.iloc[0]))
            print(f"{signal} {name}: {len(history)} training, {len(g)} predictions, last label {log[-1]['last_label_available']}",flush=True)
    return pd.concat(predictions,ignore_index=True),pd.DataFrame(log),pd.DataFrame(importance)


def outcomes(root, panel):
    base=f.read(root/"processed/monthly_return_labels_v3.csv")
    t=f.read(root/"processed/low_volatility_final_holdings.csv")
    repair=t.loc[t.reconciliation_status.isin(["recovered_existing_source","recovered_free_public"]),
                 KEY+["reconciliation_status","recovered_monthly_return"]].drop_duplicates()
    assert not repair.duplicated(KEY).any()
    raw=base[KEY+["monthly_return","return_valid","return_invalid_reason"]]
    value=raw.merge(repair,on=KEY,how="left",validate="one_to_one")
    assert value.loc[value.recovered_monthly_return.notna(),"monthly_return"].isna().all()
    bench=base.groupby("return_month").benchmark_monthly_return.first().to_dict()
    return base,value,bench


def scenario_predictions(pred, base, value, bench, model_name, size=40, slip=5):
    keys=KEY+["signal_date","return_month","return_period","pool_status","membership_grade","membership_status"]
    groups=base[keys].copy()
    times=pred[["signal_month","factor_cutoff_date"]].drop_duplicates().set_index("signal_month").factor_cutoff_date
    groups["factor_cutoff_date"]=groups.signal_month.map(times)
    groups=groups.merge(pred[KEY+["predicted_excess_return"]],on=KEY,how="left",validate="one_to_one")
    groups[["amount_20","amount_percentile"]]=np.nan
    scenario=("B_only","predicted_excess_return",size,False,slip)
    decision,hold=t8.select(groups,scenario)
    decision.loc[~decision.signal_month.isin(times.index) & decision.selection_status.eq("insufficient_factor_coverage"),
                 "selection_status"]="outside_prediction_window"
    ret,hold=t8.invest(decision,hold,value,bench,scenario)
    for tab in (ret,hold):
        tab["model"]=model_name
        tab["scenario"]=f"{model_name}:{size}:{slip}bp"
        tab["stage"]=tab.return_month.map(stage_name)
    assert hold.target_weight.eq(1/size).all() and hold.pool_status.eq("research_supported").all()
    assert hold.groupby("signal_month").size().eq(size).all()
    return ret,hold


def prediction_metrics(pred, panel):
    both=pred.merge(panel[KEY+["target"]],on=KEY,validate="many_to_one")
    rows=[]
    for (name,month),g in both.groupby(["model","return_month"],sort=True):
        good=g.target.notna()
        error=g.loc[good,"predicted_excess_return"]-g.loc[good,"target"]
        top=g.sort_values(["predicted_excess_return","stock_code"],ascending=[False,True]).head(40)
        n=int(top.target.count())
        rows.append(dict(record_type="monthly",model=name,stage=g.stage.iloc[0],return_month=month,
                         n_candidates=len(g),n_pairs=int(good.sum()),rank_ic=f.spearman(g.predicted_excess_return,g.target),
                         squared_error_sum=float(np.square(error).sum()),absolute_error_sum=error.abs().sum(),
                         rmse=np.sqrt(np.square(error).mean()),mae=error.abs().mean(),top40_valid=n,
                         top40_observed_only_excess=top.target.mean(),top40_complete_excess=top.target.mean() if n==40 else np.nan))
    monthly=pd.DataFrame(rows)
    summary=[]
    for name,g in monthly.groupby("model"):
        for period in PERIODS:
            subset=period_filter(g,period)
            if subset.empty:
                continue
            ic=subset.rank_ic
            se,z,p=f.hac_mean(subset.return_month,ic)
            top=subset.top40_complete_excess.dropna()
            n=subset.n_pairs.sum()
            summary.append(dict(record_type="summary",model=name,stage=period,n_pairs=n,n_months=len(subset),
                                n_ic_months=ic.count(),rank_ic=ic.mean(),icir=ic.mean()/ic.std(),
                                nw_se=se,nw_z=z,nw_p_two_sided=p,
                                rmse=np.sqrt(subset.squared_error_sum.sum()/n),mae=subset.absolute_error_sum.sum()/n,
                                top40_complete_months=len(top),top40_complete_excess=top.mean(),
                                top40_win_month_share=top.gt(0).mean(),top40_valid=subset.top40_valid.sum(),
                                top40_observed_only_excess=subset.top40_observed_only_excess.mean()))
    return pd.concat([monthly,pd.DataFrame(summary)],ignore_index=True)


def period_filter(frame,period):
    v=frame.return_month
    if period=="development":
        return frame.loc[v.between("2018-02","2020-12")]
    if period=="full":
        return frame.loc[v.between("2018-02","2024-12")]
    return frame.loc[frame.stage.eq(period)]


def freeze(pred, panel, base, value, bench):
    assert pred.stage.eq("validation").all()
    freeze_date=panel.loc[panel.stage.eq("development_holdout"),"signal_date"].min()
    label_end=base.groupby("return_month").return_end_date.first()
    available=pred.return_month.map(label_end).lt(freeze_date)
    selection=pred.loc[available].copy()
    assert set(pred.loc[~available,"return_month"])=={"2020-01"}
    summary=prediction_metrics(selection,panel).query("record_type == 'summary' and stage == 'validation'").copy()
    full=prediction_metrics(pred,panel).query("record_type == 'summary' and stage == 'validation'")
    summary=summary.merge(full[["model","rank_ic","n_months"]].rename(
        columns={"rank_ic":"full_validation_rank_ic","n_months":"full_validation_months"}),on="model",validate="one_to_one")
    aux=[]
    for name,g in selection.groupby("model"):
        returns,_=scenario_predictions(g,base,value,bench,name)
        s=period_filter(returns,"validation")
        n=next(r for r in t8.metrics(s,"full","own_complete_months") if r["valuation_basis"]=="net")
        aux.append(dict(model=name,validation_net_annual_excess=n["annual_excess_return"],
                        valuation_complete_months=n["valued_months"],freeze_signal_date=freeze_date,
                        last_label_for_selection=selection.return_month.map(label_end).max()))
    result=summary.merge(pd.DataFrame(aux),on="model",validate="one_to_one")
    assert result.last_label_for_selection.lt(result.freeze_signal_date).all()
    result=result.sort_values(["rank_ic","validation_net_annual_excess","model"],ascending=[False,False,True])
    winner=result.model.iloc[0]
    result["selected"]=result.model.eq(winner)
    return winner,result


def compare_strategies(returns,hold,traditional,traditional_hold,bench,winner):
    key=f"{winner}:40:5bp"
    main=returns.loc[returns.scenario.eq(key)]
    period_calendar=main.loc[main.return_month.between("2018-02","2024-12")].copy()
    index=period_calendar.copy()
    index["scenario"]="CSI500"
    index["gross_return"]=index["net_return"]=index.benchmark_return
    index["valuation_status"]="complete"
    index["selection_status"]="benchmark_calendar"
    index[["turnover_one_way","cost_fraction"]]=np.nan
    index["cost_basis"]="index"
    table=pd.concat([returns,traditional,index],ignore_index=True)
    data={s:g for s,g in table.groupby("scenario")}
    common=set.intersection(*(set(data[s].loc[data[s].net_return.notna(),"return_month"])
                              for s in [key,MAIN_T9,"CSI500"]))
    rows=[]
    sensitivity=set.intersection(*(set(g.loc[g.net_return.notna(),"return_month"]) for g in data.values() if g.model.eq(winner).all()))
    for s,g in data.items():
        for period in PERIODS:
            sub=period_filter(g,period)
            if sub.empty:
                continue
            h=traditional_hold if s==MAIN_T9 else hold.loc[hold.scenario.eq(s)]
            for scope, months in [("own_complete_months",None),("matched_ml_t9_index",common),("matched_ml_robustness",sensitivity)]:
                if scope=="matched_ml_t9_index" and s not in [key,MAIN_T9,"CSI500"]:
                    continue
                if scope=="matched_ml_robustness" and s in [MAIN_T9,"CSI500"]:
                    continue
                invest=period_filter(h,period)
                if months is not None:
                    invest=invest.loc[invest.return_month.isin(months)]
                for record in t8.metrics(sub,"full",scope,months):
                    rows.append(record | {"period":period,"holding_rows":len(invest),
                                          "holding_coverage":invest.valuation_return_available.mean() if len(invest) else np.nan})
    for s,g in data.items():
        if s not in [key,MAIN_T9]:
            continue
        o=period_filter(g,"out_of_sample").loc[lambda a:a.return_month.isin(common)]
        for tag, block in o.groupby(np.where(o.benchmark_return.gt(0),"index_up","index_flat_or_down")):
            rows.append(dict(scenario=s,period="out_of_sample",sample_scope="matched_regime_diagnostic",
                             valuation_basis="net",market_regime=tag,valued_months=len(block),
                             average_active_monthly_return=(block.net_return-block.benchmark_return).mean()))
    return pd.DataFrame(rows),common


def make_coverage(hold,root):
    gaps=f.read(root/"output/17_unresolved_data_gaps.csv",usecols=["stkcd","trddt","hold","missing_ret","reason"])
    gaps=gaps.loc[gaps.hold & gaps.missing_ret].assign(return_month=lambda a:a.trddt.str[:7])
    g=gaps.groupby(["stkcd","return_month"]).agg(
        audited_missing_sessions=("trddt",lambda x:"|".join(sorted(set(x)))),
        audited_gap_reasons=("reason",lambda x:"|".join(sorted(set(x))))).reset_index().rename(columns={"stkcd":"stock_code"})
    result=hold.merge(g,on=["stock_code","return_month"],how="left",validate="many_to_one")
    result["coverage_status"]=np.select([result.return_valid,result.valuation_return_available],
                                        ["original_v3","t9_vetted_repair"],default="unresolved")
    return result


def plots(stage,validation,pm,returns,trad,common,importance,winner):
    plt=f.chart_style()
    from matplotlib.ticker import PercentFormatter
    key=f"{winner}:40:5bp"
    palette=["#21687b","#b1663b","#6b7586"]
    fig,ax=plt.subplots(figsize=(8.2,4.5),layout="constrained")
    ax.bar(validation.model,validation.rank_ic,yerr=1.96*validation.nw_se,color=palette,capsize=4)
    ax.axhline(0,color=palette[-1],linewidth=.8)
    ax.set(title="验证期模型比较",ylabel="月均秩 IC",xlabel="误差线为三阶 Newey–West 标准误 × 1.96")
    fig.savefig(stage/"figures/10_ml_model_comparison.png")
    plt.close(fig)
    p=pm.loc[pm.record_type.eq("monthly")&pm.model.eq(winner)]
    fig,ax=plt.subplots(figsize=(10,4.5),layout="constrained")
    for state,g in p.groupby("stage",sort=False):
        title={"validation":"验证","development_holdout":"开发留出","out_of_sample":"样本外"}[state]
        ax.scatter(pd.to_datetime(g.return_month+"-01"),g.rank_ic,s=16,label=title)
    ax.axhline(0,color=palette[-1],linewidth=.8)
    ax.axvline(pd.Timestamp("2021-01-01"),color=palette[-1],linestyle=":")
    ax.set(title=f"{winner} 月度横截面预测能力",ylabel="Spearman 秩 IC",xlabel="持有收益月份")
    ax.legend(frameon=False,ncols=3)
    fig.savefig(stage/"figures/11_ml_rank_ic.png")
    plt.close(fig)
    m=returns.loc[returns.scenario.eq(key)&returns.return_month.between("2021-01","2024-12")]
    m=m[["return_month","net_return","benchmark_return"]].merge(trad[["return_month","net_return"]],
        on="return_month",suffixes=("_ml","_t9"),validate="one_to_one")
    aligned=m.return_month.isin(common)
    d=pd.to_datetime(m.return_month+"-01")+pd.offsets.MonthEnd()
    seg=aligned.ne(aligned.shift()).cumsum()
    for draw in (False,True):
        fig,ax=plt.subplots(figsize=(10,4.5),layout="constrained")
        for col,name,color in zip(["net_return_ml","net_return_t9","benchmark_return"],["机器学习","低波动","中证500"],palette):
            x=m[col].where(aligned)
            nav=(1+x).groupby(seg).cumprod() if draw else (1+x).cumprod()
            y=nav/nav.groupby(seg).cummax().clip(lower=1)-1 if draw else nav
            ax.plot(d,y,marker=".",markersize=4,label=name,color=color)
        if draw:
            ax.yaxis.set_major_formatter(PercentFormatter(1))
        ax.set(title="样本外共同月份"+("分段回撤" if draw else "条件净值"),
               ylabel="回撤" if draw else "条件净值",xlabel="持有收益月份。缺月留空。")
        ax.legend(frameon=False,ncols=3)
        label="13_ml_strategy_drawdown" if draw else "12_ml_strategy_nav"
        fig.savefig(stage/f"figures/{label}.png")
        plt.close(fig)
    render_feature_importance(stage,importance,winner)


def render_feature_importance(stage,importance,winner):
    """Render the report chart from stored permutation importance, without fitting models."""
    labels = {
        "downside_volatility_60": "60日下行波动率",
        "volatility_20": "20日波动率",
        "idiosyncratic_volatility_60": "60日特质波动率",
        "correlation_60": "60日相关性",
        "momentum_5": "5日动量",
        "momentum_60": "60日动量",
        "max_drawdown_20": "20日最大回撤",
        "max_drawdown_60": "60日最大回撤",
        "momentum_20": "20日动量",
        "volatility_60": "60日波动率",
        "beta_60": "60日贝塔",
        "downside_volatility_20": "20日下行波动率",
    }
    p=importance.loc[importance.record_type.eq("summary")].sort_values("mean_ic_drop")
    assert p.feature.is_unique and set(p.feature) == set(labels)
    plt=f.chart_style()
    fig,ax=plt.subplots(figsize=(9,5.5),layout="constrained")
    ax.barh(p.feature.map(labels),p.mean_ic_drop,color="#21687b")
    ax.axvline(0,color="#6b7586",linewidth=.8)
    ax.set(title=f"{winner} 样本外置换重要性",ylabel="特征及其横截面排名",xlabel="月均秩 IC 降幅")
    fig.savefig(stage/"figures/14_ml_feature_importance.png",dpi=360)
    plt.close(fig)


def compliance(root):
    return """# T10 A 卷第二题要求核对

已查阅试卷 A 的机器学习题及 [数据就绪](18_exam_data_readiness.md)、[独立验收](19_final_independent_validation.md) 和 [传统策略报告](26_low_volatility_final_research.md)。

| 试卷要求 | 现有条件 | T10 实施 |
|---|---|---|
| 预测任务与标签 5 分 | 个股收盘到收盘收益、指数收益及标签可得日期已核验 | 预测个股下月收益减同月中证500，严格按交易时点截断训练 |
| 特征工程与信息边界 5 分 | 课程与补充日收益、统一交易日历及历史股票池 | 五类因子、池内排名、训练折中位数、缺失指示，统一信号日前一交易日截断 |
| 模型训练与验证 15 分 | 2016–2024 月度标签及日期 | 三种预设回归模型，扩展窗口逐月训练，按月不重叠检查，开发验证选择后冻结，留出及样本外测评 |
| 组合衔接和投资评价 15 分 | T9 审计过的持仓和成本方法 | 40只等权多头、月末收盘假设，与指数及T9比较完全相同的可估值月，分别报告预测及投资效果 |

附件的边界按信号月执行，结果按持有收益月标记。2018-01 至 2019-12 的验证信号对应 2018-02 至 2020-01 的收益。2020-01 至 2020-11 信号对应 2020-02 至 12 月的留出收益。2020-12 信号对应 2021-01 样本外收益。2019-12 信号的 2020-01 收益到首个留出信号日收盘后才可见，保留为验证诊断，但冻结模型时剔除。2016-02 至 2017-12 为初始训练信号区间，首个验证月只能使用其中已经观测的标签。

试卷机器学习题允许选择指数或成分股及模型类型。仅 B 级、使用三种固定超参数、40 只仓位、滑点敏感性为本轮研究设计。主组合40只，50只仅按要求用于稳健性检验。C 级和期末无持有窗月份不进入研究组合。B 级为研究支持，资格公告时点仍可能不完整。

预测标签统一使用核验后的 v3 原值。T9 定向补数只用于估值。缺标签不填零、缺估值不换股。月末真实成交与价格可得性未获验证，基准为价格指数，Sharpe 沿用零无风险近似。最终 Word 按试卷提交要求在 T11 整合。
"""


def report(validation, pm, metrics, importance, winner, coverage, panel):
    rate,num=t8.rate,t8.number
    key=f"{winner}:40:5bp"
    a=[]
    for r in validation.itertuples():
        a.append(f"| {r.model} | {num(r.rank_ic)} | {num(r.icir)} | {num(r.nw_p_two_sided,4)} | "
                 f"{rate(r.rmse)} | {rate(r.mae)} | {int(r.valuation_complete_months)} | {rate(r.validation_net_annual_excess)} |")
    pred=pm.loc[pm.record_type.eq("summary") & pm.model.eq(winner)].set_index("stage")
    m=metrics.loc[metrics.valuation_basis.eq("net")]
    names={key:"机器学习",MAIN_T9:"T9 低波动","CSI500":"中证500"}
    pnames={"validation":"验证期","development_holdout":"开发期留出","out_of_sample":"样本外","development":"开发期预测段","full":"全预测期"}
    ow=m.loc[m.sample_scope.eq("own_complete_months")&m.scenario.eq(key)]
    fair=m.loc[m.sample_scope.eq("matched_ml_t9_index")&m.period.eq("out_of_sample")]
    metrics_rows=lambda rows: "\n".join(
        f"| {names.get(r.scenario,r.scenario)} | {pnames[r.period]} | {int(r.valued_months)} | {rate(r.holding_coverage)} | "
        f"{rate(r.conditional_compound_return)} | {rate(r.conditional_annual_return)} | {rate(r.conditional_annual_volatility)} | "
        f"{rate(r.within_segment_max_drawdown)} | {num(r.sharpe_rf0)} | {rate(r.annual_excess_return)} | {num(r.information_ratio)} |"
        for r in rows.itertuples())
    h="| 策略 | 区间 | 估值月 | 逐股覆盖 | 净累计 | 净年化 | 年化波动 | 分段回撤 | Sharpe | 年化超额 | IR |\n|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"
    all_own=m.loc[m.sample_scope.eq("own_complete_months")&m.period.eq("out_of_sample")&m.scenario.isin(names)]
    rr=m.loc[m.sample_scope.eq("own_complete_months") & m.period.eq("out_of_sample") & m.scenario.str.startswith(winner+":")]
    stable="\n".join(f"| {r.scenario.split(':')[1]} | {r.scenario.split(':')[2]} | {int(r.valued_months)} | "
                     f"{rate(r.annual_excess_return)} | {num(r.information_ratio)} |" for r in rr.itertuples())
    imp=importance.loc[importance.record_type.eq("summary")].nlargest(3,"mean_ic_drop")
    tops="、".join(f"`{r.feature}`（{num(r.mean_ic_drop,4)}）" for r in imp.itertuples())
    o=ow.loc[ow.period.eq("out_of_sample")].iloc[0]
    p=pred.loc["out_of_sample"]
    u=pred.loc["development_holdout"]
    own_hold=coverage.loc[coverage.scenario.eq(key)]
    unresolved=int(own_hold.coverage_status.eq("unresolved").sum())
    repairs=int(own_hold.coverage_status.eq("t9_vetted_repair").sum())
    fm=fair.set_index("scenario")
    diff=fm.loc[key,"conditional_annual_return"]-fm.loc[MAIN_T9,"conditional_annual_return"]
    ml=own_hold.loc[own_hold.stage.eq("out_of_sample"),KEY]
    top=ml.merge(panel[KEY+["volatility_20_rank","downside_volatility_60_rank","momentum_20_rank"]],on=KEY,validate="one_to_one")
    equity_style=top[["volatility_20_rank","downside_volatility_60_rank","momentum_20_rank"]].mean()
    diagnostic=m.loc[m.sample_scope.eq("matched_regime_diagnostic") & m.scenario.eq(key)]
    regime="，".join(f"{'指数上涨' if r.market_regime=='index_up' else '指数平盘或下跌'}的 {int(r.valued_months)} 月平均主动收益 {rate(r.average_active_monthly_return)}" for r in diagnostic.itertuples())
    matched_sens=m.loc[m.sample_scope.eq("matched_ml_robustness") & m.period.eq("out_of_sample")]
    sens_range=(matched_sens.annual_excess_return.min(),matched_sens.annual_excess_return.max())
    return f"""# 中证500机器学习选股实证研究

## 1. 研究问题与机器学习方法

检验历史价格风险特征能否预测成分股下月相对收益，以及模型的40只等权多头组合是否优于传统低波动。基准提交 `{BASE}`，试卷核对见 [合规表](30_ml_task_compliance.md)。

## 2. 预测目标与标签定义

目标为 v3 个股的下月收盘到收盘收益减同期中证500价格指数收益。标签到持有期最后一个交易日收盘后才可得。缺失标签保留为空，训练和预测评估以可观测标签为准。

## 3. 数据来源与样本构造

每个可预测 B 级月份保留全体500只。2021-09、2023-01、2023-02 信号月为 C 级，明确排除。2024-12 无下一期标签。个股标识、渠道、资格及收益完整性均不参与预测。课程与已核验补充行情保留旧数据口径。

## 4. 特征工程与信息时点

12 个原始特征包括复利动量、波动率、下行波动、最大回撤及市场暴露，再增加其当月 B 池百分位。市场模型用同窗指数日收益与含截距回归。窗口端点严格为信号日前一个交易日收盘。特征缺失使用当期训练折中位数，若训练折整列缺失则使用实现的零占位，始终附带缺失指示。仅 Ridge 标准化。横截面当期排名以全池已观测特征计算，未来标签不影响排名。[特征审计](31_ml_feature_audit.csv)

## 5. 模型选择及参数

Ridge 使用平方损失与 L2（alpha=1），两种树模型使用平方误差。随机森林200棵树、深度8、叶最少30、特征比例0.8。直方图梯度提升学习率0.05、迭代150、叶最多15、叶最少50、L2为1。关闭自动提前停止，避免内部随机划分。固定种子42。按冻结时已可用的验证平均 IC 优先、净年化超额辅助排序，冻结 **{winner}**。

| 模型 | 冻结用验证平均IC | ICIR | NW p | RMSE | MAE | 估值月 | 净年化超额 |
|---|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(a)}

## 6. 时间序列训练与验证

以信号日逐月扩展。训练只使用可得日严格早于预测信号日，且标签期末早于预测持有开始日的完整标签。同月横截面整体分配，模型训练不做任何随机时间划分。程序核对原始标签窗无重叠，并在每折强制剔除任何交叠标签。验证收益月份是 2018-02 至 2020-01，留出为 2020-02 至 2020-12，样本外为 2021-01 至 2024-12。竞争模型仅在验证期拟合。2019-12 信号的 2020-01 收益在首个留出信号收盘前尚不可得，因此仅用于事后验证诊断，模型冻结依据此前已知的23个验证月。2020-12 信号对应 2021-01 样本外，后续只按固定模型逐月重新拟合。

## 7. 预测效果评价

样本外月均 Rank IC {num(p.rank_ic)}，ICIR {num(p.icir)}，三阶 Newey–West 双侧 p 为 {num(p.nw_p_two_sided,4)}。RMSE {rate(p.rmse)}，MAE {rate(p.mae)}。按未经定向补数的 v3 评估，Top40 完整月份 {int(p.top40_complete_months)}，平均月超额 {rate(p.top40_complete_excess)}，跑赢比例 {rate(p.top40_win_month_share)}。部分可观测 Top40 均值另列作覆盖诊断。

## 8. 预测结果与投资组合构建

先预测全部500只，再按预测超额从高到低及代码顺序固定前40只，各2.5%。月末收盘模拟建仓到下月末。复用 T9 同一成本与估值引擎。主策略共复用 {repairs} 项 T9 修复，仍缺 {unresolved} 项入选股月。原名单和权重保持，组合月缺一只即留空。

## 9. 开发期表现

留出月均 IC {num(u.rank_ic)}，用于冻结后的检验。开发期无模型预测的初始训练期不纳入回测。以下风险指标使用策略自身完整月份的配对指数。Sharpe 使用零月无风险近似，净值按可估值月复利，回撤按连续可估值区间测算。

{h}
{metrics_rows(ow)}

## 10. 样本外表现

在与 T9 的共同月份中，{regime}。市场状态仅用于事后归因。主线平均单边换手 {rate(o.mean_turnover)}，平均单月成本 {rate(o.mean_cost,3)}。课程无风险计量、真实收盘成交和总收益口径仍需确认。

{h}
{metrics_rows(all_own)}

## 11. 与传统低波动率策略比较

下表仅用三者共同可估值月。机器学习相对 T9 的样本外条件净年化差为 {rate(diff)}。当共同月份少于日历月份，完整投资路径与完整期业绩无法识别。

{h}
{metrics_rows(fair)}

## 12. 稳健性分析

调整股票数和滑点仅作为事后压力测试。佣金仍为双边各3bp，卖出印花税按历史节点变化。各情景与自身月份的指数配对，全部机器学习情景共同估值月上的年化超额介于 {rate(sens_range[0])} 至 {rate(sens_range[1])}。CSV 同时列出三条主线及各机器学习情景的共同样本。不同模型预测能力使用第5节同一验证窗口比较。

| 持股数 | 单边滑点 | 完整样本外月 | 净年化超额 | IR |
|---:|---:|---:|---:|---:|
{stable}

## 13. 特征重要性与经济解释

对冻结模型在各样本外横截面内联合置换每个因子的原值与排名，重算缺失标志。每月三次，固定种子，统计平均 IC 降幅。最高的三个为 {tops}。样本外入选股票已观测的20日波动、60日下行波动与20日动量平均百分位分别为 {rate(equity_style.volatility_20_rank)}、{rate(equity_style.downside_volatility_60_rank)}、{rate(equity_style.momentum_20_rank)}，描述组合实际风格。降幅衡量模型在实际样本对变量的依赖，相关变量可彼此替代，结果不识别因果。

## 14. 研究结论及局限性

预测排序、可完整计价的组合表现及实盘执行是独立证据。样本外 Rank IC 未达到 5% 显著水平，共同月份净年化落后 T9，实证未显示机器学习有增量优势。缺月可能系统性集中，动态交易约束与流动性缺少验证。本轮不调优已完成的传统策略，不改 T1–T9 文件。

运行 `python3 -B code/10_machine_learning_selection.py` 重建。环境为 Python {sys.version.split()[0]}、scikit-learn {sklearn_version}、pandas {pd.__version__}、NumPy {np.__version__}。逐月拟合与预测时点见日志及验证表。
"""


def finish(root,stage,panel,audit,validation_pred,validation_log,subsequent=None):
    base,value,bench=outcomes(root,panel)
    winner,validation=freeze(validation_pred,panel,base,value,bench)
    print(f"Frozen model from development validation: {winner}",flush=True)
    new,trainlog,importance=(subsequent if subsequent is not None else
                              train(panel,["development_holdout","out_of_sample"],[winner]))
    assert new.model.eq(winner).all()
    pred=pd.concat([validation_pred,new],ignore_index=True)
    assert not pred.duplicated(["model",*KEY]).any()
    assert pred.groupby(["model","signal_month"]).size().eq(500).all()
    log=pd.concat([validation_log,trainlog],ignore_index=True)
    assert log.last_label_available.lt(log.signal_date).all() and log.last_train_return_end.lt(log.test_return_start).all()
    pm=prediction_metrics(pred,panel)
    selected=pred.loc[pred.model.eq(winner)]
    all_runs=[scenario_predictions(selected,base,value,bench,winner,n,bp) for n,bp in [(40,5),(30,5),(50,5),(40,0),(40,10)]]
    returns=pd.concat([a for a,_ in all_runs],ignore_index=True)
    hold=pd.concat([b for _,b in all_runs],ignore_index=True)
    assert returns.loc[returns.valuation_status.ne("complete"),"net_return"].isna().all()
    trad=f.read(root/"processed/low_volatility_final_returns.csv").query("scenario == @MAIN_T9").copy()
    th=f.read(root/"processed/low_volatility_final_holdings.csv").query("scenario == @MAIN_T9").copy()
    for tab in [trad,th]:
        tab["stage"]=tab.return_month.map(stage_name)
    met,common=compare_strategies(returns,hold,trad,th,bench,winner)
    coverage=make_coverage(hold,root)
    importance["record_type"]="monthly"
    imp=importance.groupby("feature").mean_ic_drop.agg(["mean","std","count"]).reset_index().rename(
        columns={"mean":"mean_ic_drop","std":"ic_drop_std","count":"n_months"})
    importance=pd.concat([importance,imp.assign(record_type="summary")],ignore_index=True)
    for rel,df in {
        "processed/ml_predictions.csv":pred,
        "processed/ml_holdings.csv":hold,
        "processed/ml_strategy_returns.csv":returns,
        "output/31_ml_feature_audit.csv":audit,
        "output/32_ml_model_validation.csv":pd.concat([validation.assign(record_type="model_selection"),log.assign(record_type="monthly_fit")],ignore_index=True),
        "output/33_ml_prediction_metrics.csv":pm,
        "output/34_ml_strategy_metrics.csv":met,
        "output/35_ml_holding_coverage.csv":coverage,
        "output/36_ml_feature_importance.csv":importance,
    }.items():
        df.to_csv(stage/rel,index=False,encoding="utf-8-sig")
    (stage/"output/30_ml_task_compliance.md").write_text(compliance(root),encoding="utf-8")
    (stage/"output/37_ml_research_report.md").write_text(report(validation,pm,met,importance,winner,coverage,panel),encoding="utf-8")
    lines=[f"T10 actual fit log | baseline {BASE} | sklearn {sklearn_version} | frozen {winner}"]
    lines.extend(f"{r.signal_month} {r.model} train={r.n_train} last_label={r.last_label_available} "
                 f"prediction={r.prediction_asof} n={r.n_predictions}" for r in log.itertuples())
    lines.append(f"PASS candidate cross-sections, information cutoff and label censoring, non-overlap, "
                 f"positions and valuation coverage. {len(pred)} predictions, {len(hold)} positions.")
    (stage/"output/38_ml_run.log").write_text("\n".join(lines)+"\n",encoding="utf-8")
    plots(stage,validation,pm,returns,trad,common,importance,winner)
    print(f"{winner}: {len(pred)} predictions, {len(hold)} holdings, {len(log)} fits.",flush=True)


def main():
    root,stage=f.cli(__doc__)
    panel,audit=features(root)
    p,l,_=train(panel,["validation"],list(MODELS))
    finish(root,stage,panel,audit,p,l)


if __name__=="__main__":
    main()
