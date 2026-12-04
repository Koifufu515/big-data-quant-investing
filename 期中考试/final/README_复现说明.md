# 2026 期中考试 A 卷复现说明

## 运行环境与原始数据

使用 Python 3.10.11、Git、Git LFS 及一种可被 Matplotlib 识别的简体中文字体。验收环境使用 macOS 和 Hiragino Sans GB；亦可使用 Noto Sans CJK SC。报告正文为小四宋体。

从仓库根目录进入「期中考试」运行。首次检出时获取 LFS 实体，确认面板是 CSV 而非指针。

```bash
git lfs install
git lfs pull --include="期中考试/processed/daily_panel.csv"
git lfs ls-files
cd 期中考试
shasum -a 256 processed/daily_panel.csv
```

预期原始研究日面板为 152,472,887 字节，SHA-256 为 `3d0aa6695fc75107bba7cd6792a6db70d9d26aced0a000875f2a4d670a05b5e5`。macOS 可用 `shasum`，Linux 可用 `sha256sum`。若本机未安装 Git LFS，先安装 [Git LFS](https://git-lfs.com/)。

课程原始档案是 `data.tar`，含 `zz500_component_20241231.csv` 和 `index_zz500.csv`。先保留压缩包原路径和内容。试卷见同目录 `大数据与量化投资2026期中考试试卷A.pdf`。

## 安装与核心复现

以下命令将输出写到独立临时目录，已验收文件保持原样。脚本通过原项目路径读取已验收的上游产物，T8 的回测会读取本次 T8 因子输出。按顺序也可逐个检查已提交的输入与重建结果。

```bash
python3 -m venv /tmp/zz500-exam-venv
source /tmp/zz500-exam-venv/bin/activate
python -m pip install -r final/requirements.txt

replay_dir="$(mktemp -d)"
export MPLCONFIGDIR="$replay_dir/mpl"
python -B code/05_build_unified_panel.py --destination "$replay_dir"
python -B code/06_final_validation.py --destination "$replay_dir"
python -B code/07_factor_research.py --destination "$replay_dir"
python -B code/08_traditional_backtest.py --destination "$replay_dir"
python -B code/09_low_volatility_final.py --destination "$replay_dir"
python -B code/10_machine_learning_selection.py --destination "$replay_dir"

cmp processed/low_volatility_final_returns.csv "$replay_dir/processed/low_volatility_final_returns.csv"
cmp output/27_final_backtest_metrics.csv "$replay_dir/output/27_final_backtest_metrics.csv"
cmp output/32_ml_model_validation.csv "$replay_dir/output/32_ml_model_validation.csv"
cmp output/34_ml_strategy_metrics.csv "$replay_dir/output/34_ml_strategy_metrics.csv"
```

在验收主机上使用列出的同版本依赖执行 05 至 10。换操作系统、字体库或数值库版本时，图片字节和数值末位可能不同，应该优先核对指标精度、日期、持仓代码、估值月份与来源字段。主机未回装依赖或重新下载行情。

## 数据来源与缓存

- T5 历史证据见 `output/historical_constituents.csv` 与 `processed/monthly_constituents.csv`，已验收 BaoStock 补充行情见 `processed/supplementary_quotes.csv`。本地若有 `cache/baostock_t5`，脚本会做补充核对。该目录缺席不影响已冻结核心输出的数值，相关审计报告的缓存说明可能不同。
- T6 东方财富公开报价及尝试日志见 `cache/market_t6/public_quotes.csv` 和 `public_attempts.csv`。代码05 读取已固化证据。
- T9 定向东方财富原始回包位于 `cache/market_t9/eastmoney_targeted.json.gz`。代码09按重叠一致性、价格及正成交条件重验，只补持仓收益。代码10复用通过修复的 T9 记录，用 v3 原标签训练。T11 未发起新数据下载。

## 报告专用图重绘

```bash
python -B final/重绘报告图表.py --destination "$replay_dir/report-figures"
```

输出 route.png、trad.png、rob.png，分别对应 Word 图1、图3及图4。

## 正式 Word

打开 `大数据与量化投资_2026期中考试_最终报告.docx`，填写封面的姓名、学号、学院、年级专业和任课教师。目录是原生 Word 字段，分页改变后选择目录并更新整个目录。公式可在 Word 中编辑。研究证据与生成脚本见 [代码交付清单](代码交付清单.md)。
