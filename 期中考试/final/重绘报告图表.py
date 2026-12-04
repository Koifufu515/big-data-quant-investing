import argparse
import sys
from pathlib import Path
import pandas as pd
import numpy as np
import importlib
from matplotlib.ticker import PercentFormatter
parser=argparse.ArgumentParser(description="据冻结证据重绘 Word 图1、图3与图4")
parser.add_argument("--project-dir",type=Path,default=Path(__file__).resolve().parents[1])
parser.add_argument("--destination",type=Path,required=True)
args=parser.parse_args()
root=args.project_dir.resolve(strict=True)
out=args.destination.resolve()
out.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(root/'code'))
f=importlib.import_module('07_factor_research')
plt=f.chart_style()
teal,orange,grey='#21687b','#b1663b','#6b7586'
fig,ax=plt.subplots(figsize=(10,2.1),layout='constrained')
ax.set(xlim=(0,1),ylim=(0,1)); ax.axis('off')
for i,(title,subtitle) in enumerate([('数据校验','课程行情与历史股票池'),('月末信号','前一交易日截断特征'),('两类选股','低波动排序与机器学习'),('组合评价','成本后净收益与同期指数')]):
 x=.12+.25*i
 ax.text(x,.57,title,ha='center',fontsize=14,color=teal,weight='bold')
 ax.text(x,.30,subtitle,ha='center',fontsize=9,color=grey)
 if i<3:
  ax.annotate('',xy=(x+.164,.58),xytext=(x+.095,.58),arrowprops={'arrowstyle':'->','color':grey})
fig.savefig(out/'route.png');plt.close(fig)
a=pd.read_csv(root/'processed/low_volatility_final_returns.csv').query("scenario == 'B_only:low_volatility_20:40:all:5bp'")
d=pd.to_datetime(a.return_month+'-01')+pd.offsets.MonthEnd()
fig,ax=plt.subplots(figsize=(9.6,3.6),layout='constrained')
for k,n,c in [('net','传统低波动',orange),('benchmark','同期中证500',grey)]:
 ax.plot(d,a[k+'_conditional_nav'],label=n,color=c,marker='.',markersize=3)
ax.axvline(pd.Timestamp('2021-01-01'),color=grey,linestyle=':')
ax.set(ylabel='条件净值（起点为1）',xlabel='持有收益月份');ax.legend(frameon=False)
fig.savefig(out/'trad.png');plt.close(fig)
rob=pd.read_csv(root/'output/28_final_robustness.csv',low_memory=False).query("record_type=='common_sample' and valuation_basis=='net'")
labs={'low_volatility_20':'20日低波动','low_volatility_60':'60日低波动','momentum_20':'20日动量'}
keys=list(rob.scenario.unique()); y=np.arange(len(keys))
fig,ax=plt.subplots(figsize=(9.6,4.1),layout='constrained')
for i,(p,n,c) in enumerate([('development','开发期','#eac5a3'),('out_of_sample','样本外',orange)]):
 g=rob.loc[rob.period.eq(p)].set_index('scenario').reindex(keys)
 ax.barh(y+(i-.5)*.31,g.annual_excess_return,.31,color=c,label=n)
ax.set(yticks=y,yticklabels=[f'{labs[k.split(":")[1]]}／{k.split(":")[2]}只／{k.split(":")[-1]}' for k in keys],xlabel='相对同月中证500的净年化超额')
ax.invert_yaxis();ax.xaxis.set_major_formatter(PercentFormatter(1));ax.axvline(0,color=grey,linewidth=.8)
fig.legend(loc='outside lower center',ncols=2,frameon=False)
fig.savefig(out/'rob.png');plt.close(fig)
