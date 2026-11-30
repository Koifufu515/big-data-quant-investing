# T6 · 数据资产与来源合并审计

基准 GitHub `main` 提交 `e0b2f520ca37fa7128bca8130d43bd5d8b8ae142`。试卷、课程档案、T1–T5 产物与处理脚本已盘点。本地 `daily_panel.csv` 为 152,472,887 字节，SHA-256 与远端 Git LFS 对象一致。缓存存在，检查到 656 个证券响应文件、548 个成功响应，独立核对 190,668 条已交付 BaoStock 数据和 505,685 条课程重叠收益。无本地缓存时可用已提交的 T5 补充行情及逐证券来源审计复现；缓存提供本机独立复核。

<details>
<summary>资产及校验值</summary>

| 既有资产 | 字节 | SHA-256 |
| --- | --- | --- |
| code/00_data_audit.py | 33938 | 96682b938c148d344b97c2e48747a1473f08328c2f27455c4eb211162b3b9d66 |
| code/01_followup_audit.py | 52572 | 0e6c61486b58a2238686a06946a848391f9adc75b78b0bd9dee493edbb25022d |
| code/02_build_research_dataset.py | 27901 | 33976872b9e621761fc45127f940f63e8d3c8b04dfcc6276aaf927fbd0c682bb |
| code/03_validate_research_dataset.py | 25682 | 445f22746fa38baac13ddd84f7bc4d78e837205dcd1d9696d7ae34d3400e7574 |
| code/04_complete_market_data.py | 36121 | 6904c9b1365e97fcb8b693dde10ac3b0d3eebe26ebff860a4fea035f3e1c1e10 |
| code/fetch_constituents.py | 37890 | 84badb269f30b59596463935279fa6beed905cb67058edddc5adb146899406e9 |
| data.tar | 66811904 | 2bac5bed1488cb181b7b29757f02199d6d2d4f91171847817fdd1214d222e0ea |
| output/00_data_audit.log | 9055 | 4f37f3920d10befc7be55de76440c510bb8c9c41297b5d7b602475346d2d5861 |
| output/00_data_audit.md | 21239 | 49aea8ae5b8b8f230d97da5473c6fb74cbfdcf7a00b2d328b4aba137a57cb284 |
| output/01_data_dictionary.csv | 2618 | 92af504e5ceae81f6b42150729e1bcda059b41983b64496e6080d870a6b05df2 |
| output/02_missing_audit.csv | 2391 | 335ae881034681582ccb8e9e3fb3581626fdf9ac8fe357c09d25cc5cf52a057b |
| output/03_data_quality.csv | 6079 | 49bc8bec954aa587ebc82da9c2213fa195f6397458400aa589c546ff212842e2 |
| output/04_constituent_reconciliation.md | 10921 | 481804e8e1f962898d6a435a504b2d6eb39cb82105655ab15c0761a452ada5c1 |
| output/05_constituent_reconciliation.csv | 26260 | 0c10af2985c6f13c8a12050bc3f2200cba9bddee30cc13f0b46be5299fc6d80a |
| output/06_return_consistency.csv | 83964 | 58f410f6de36f2c3059b7651703765637921d195cdd93d4491edb6a0cc2c3f55 |
| output/07_followup_data_requirements.md | 18704 | d4ffa71274ee9e5e23dcf3d3aa08fa50bf86a2afab1f102d31a90c8af2e72c73 |
| output/08_data_processing_report.md | 11115 | 0c62f078577e231c2fc741a58ca0dc264dc2973ca16869917ae924633520de99 |
| output/09_monthly_return_audit.csv | 12536 | f47e8e46545cdc81d33620500a49f532fdd34ac370a720b98242f2790ddf05c8 |
| output/10_final_data_validation.md | 11625 | 0acb98b90066e1adfc3f73d3fbd5f851d60ce18f442c3fc6bb30d31f4afe2a39 |
| output/11_signal_return_alignment.csv | 24450797 | 9b4625ca5674cbe09c83505673f7c04c0beaea85098d83bcd123c0a0290bd2c3 |
| output/12_constituent_final_report.md | 3077 | 1a9e0eacfacbcce222b0ad28e3cfa4d6db177959b6cdc2a0a81e1ae291eabed5 |
| output/13_quote_supplement_audit.csv | 2540198 | f19b4afe824eab9bd03dde46baf85b9affed9c7a901801f785f9e3f9543ccfcd |
| output/14_quote_supplement_report.md | 6290 | 694dc8303ef3e1eb8c1f961ec53b7512eb2cbe4d4ebda58f681750256f5d0802 |
| output/constituent_coverage_report.md | 16991 | 67057c583686560ddc61c984a2bb723675e4b57d2238653988a44af733cad3a5 |
| output/constituent_source_audit.csv | 89179 | 8bfb0accba108c75d95a8f4edcf23ec0de5e82639b575b5f94422e5d9ee2c3e6 |
| output/historical_constituents.csv | 13784544 | bc7f78a272c41e7052debad03b03523afe8d7a9043e05904ce471905ea92715b |
| processed/daily_panel.csv | 152472887 | 3d0aa6695fc75107bba7cd6792a6db70d9d26aced0a000875f2a4d670a05b5e5 |
| processed/monthly_constituents.csv | 9544112 | f298cccdb725e7b0507df5c6bd15bdaaafff371809f947a1aacf10506ba0180e |
| processed/monthly_panel.csv | 23175912 | 0038adb30f40a744b88c246d300ecabca0c9349ca4b3f0b3fa4dcda511c8ac61 |
| processed/supplementary_quotes.csv | 33790687 | 1bfda622e1f0fe9ff94d9a48677a729f09ac01c46534a7c35ffe37909c5abfe2 |
| 大数据与量化投资2026期中考试试卷A.pdf | 188125 | 57674cb15b2bad6216a4c4e14410a957db9938c35ac9bbb6c088a702c88cd30c |

</details>

## 实际合并

课程原表有 **1,060,520 个唯一股票日**，其中 **1,060,519 个有效日 ret**，另有 1 个无有效收益的课程日。最终 **1,096,991 条**，新增 **36,471 个外部股票日**。数据范围是考试日期内全部原始行与复核后的目标补充行。较短窗口采用 20/60 个观测交易日作为覆盖诊断，不构造因子。月末股票池及持有窗先固定，后续数据只用于核算覆盖。

| 字段 | T | B | E | Q | 无值 |
| --- | --- | --- | --- | --- | --- |
| ret | 1060519 | 36431 | 0 | 0 | 41 |
| volume | 1060028 | 36587 | 0 | 0 | 376 |
| amount | 1060028 | 36587 | 33 | 0 | 343 |
| 未复权 OHLC | 0 | 61373 | 105 | 0 | 1035513 |
| close_adj | 1060520 | 0 | 0 | 0 | 36471 |

来源字段 `T` 表示课程，`B` 表示 BaoStock，`E` 表示东方财富，Q 表示腾讯，空白表示缺失。未复权 OHLC 以整组字段择源。前收、交易状态、ST、换手率和复权因子仅来自 BaoStock，使用原字段，`bao_bar` 与 `public_bar` 表明来源行存在。课内 `close_adj` 原值以及五条倍率断点标记保留。单位为价格和成交额元、成交量股、日收益小数、换手率百分比。有效课程 ret、原有量额逐键保留。字段缺口按源验证后补充，最终面板未合成未复权前收或新复权序列。

BaoStock 的 `pctChg / 100` 使用 T5 重叠检验与本轮 24,899 条有效重叠再核对，存在超阈值的代码数 0，此类代码的该来源收益禁止补值。个股填充值须通过单行 `close/preclose − 1` 核对，容差 1bp。课程从无覆盖的代码使用来源级重叠证据及行级公式核验；该规则不认证分红总收益。停牌使用明确的 `tradestatus=0`，原始日收益为空时保持缺失；供应商实报的 0 可以使用。

| 输入 | 折叠完全重复 | 冲突键涉及行 |
| --- | --- | --- |
| 课程行情 | 0 | 0 |
| BaoStock 补充表 | 0 | 0 |
| 公开定向行情 | 0 | 0 |

完全重复折叠，非同值重复报错。原 TSV/CSV、此前研究文件均只读，产物发出前重新校验输入哈希。在期中考试目录内用 Python 3 和 pandas、NumPy 运行 `python3 -B code/05_build_unified_panel.py` 可重建面板与审计。需要检出原 Git LFS 数据文件。T5 本机原始缓存仅用于额外核对，缺少缓存时不影响面板结果。

## 免费行情的小样本与扩大查询

试验代码为 000540、300114、601868、600039、000998。东方财富未复权接口四个代码得到历史响应，300114 无数据。601868 和 600039 有 1,990 个可与原始 BaoStock 日线核对的日键，四个 OHLC 字段逐项均相符，成交额在相对 0.01% 容差内全符；成交量由手换算至股后存在整手舍入，退回已有精确股数。涨跌幅 1,981/1,990 条在 1bp 内，存在四舍五入及口径差。对无重叠的 000540、000998，以课程收益和量额作额外可比核验。东方财富共 2,204 个有效课程收益可比键，2,200 个在 1bp 内。课内复权价和外部原价不直接比较。

东方财富扩大查询集中返回错误。对同样五个代码试用腾讯未复权日线，300114、601868、600039 和 BaoStock 的 3,192 个可比键逐项 OHLC 均相符。腾讯没有纳入成交量、成交额、收益和交易状态，只使用 OHLC。按缺开盘、锚点和成交额优先定向扩展，记录于 `cache/market_t6/public_attempts.csv`。该表保留 24 个东方财富和 12 个腾讯目标查询结果。五只试验股改用固定日期区间后，腾讯再次返回 HTTP 501，本轮未从该渠道取得可用于目标缺口的新行情。纳入构建的原始 OHLC 及成交额日期片段由 `cache/market_t6/public_quotes.csv` 固化（SHA-256 `80dba909e07820ce026f00a22c22183d72b9e13e51f48ecb21a04095543dca52`）。东方财富报出的舍入收益和成交量均未纳入；当前试验未提供交易状态。BaoStock 单连接复测返回 10002007 网络接收错误，沿用已取得且验证的缓存。 [东方财富免费日线入口](https://push2his.eastmoney.com/api/qt/stock/kline/get) · [腾讯免费日线入口](https://web.ifzq.gtimg.cn/appstock/app/fqkline/get) · [BaoStock 字段说明](https://www.baostock.com/mainContent?file=pythonAPI.md)

来源取得记录数为 36 个代码请求，状态分布见下表。

| 结果 | 代码数 |
| --- | --- |
| E / ok | 3 |
| E / transport_error | 21 |
| Q / no_target_date | 2 |
| Q / transport_error | 1 |
| Q / transport_error,transport_error | 9 |
