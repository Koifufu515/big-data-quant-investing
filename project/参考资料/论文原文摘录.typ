// 复用《厦大毕业论文模板.typ》的正文版心、字体、段落及标题样式。
#set document(title: "论文原文摘录")

#let song = ("Times New Roman", "SimSun", "Songti SC")
#let hei = ("Arial", "SimHei", "Heiti SC")
#let kai = ("Times New Roman", "KaiTi", "Kaiti SC")
#let margins = (top: 30mm, bottom: 25.4mm, x: 31.7mm)

#set text(font: song, size: 12pt, lang: "zh", region: "CN")
#set page(paper: "a4", margin: margins, numbering: "1", number-align: center + bottom)
#set par(justify: true, leading: 0.5em, spacing: 0.75em,
  first-line-indent: (amount: 2em, all: true))
#show par: set text(top-edge: 0.8em, bottom-edge: -0.2em)
#show strong: set text(font: ("Times New Roman", "SimHei", "Heiti SC"))
#show list: set par(first-line-indent: 0pt)
#show enum: set par(first-line-indent: 0pt)

#show heading: it => {
  let style = (
    (size: 15pt, above: 24pt, below: 18pt, align: center),
    (size: 14pt, above: 18pt, below: 12pt, align: left),
    (size: 12pt, above: 12pt, below: 12pt, align: left),
  ).at(calc.min(it.level, 3) - 1)
  block(width: 100%, above: style.above, below: style.below, sticky: true)[
    #set par(justify: false, first-line-indent: 0pt)
    #align(style.align, text(font: hei, size: style.size, weight: "bold")[
      #if it.numbering != none {
        context (it.numbering)(..counter(heading).at(it.location()))
      }
      #it.body
    ])
  ]
}


#show figure.caption: set text(size: 10pt)
#show figure.caption: set par(first-line-indent: 0pt)
#show table: set par(first-line-indent: 0pt)

#show figure.caption: set text(size: 10pt)
#show figure.caption: set par(first-line-indent: 0pt)
#let paper-image(path, caption, width) = figure(image(path, width: width), numbering: none, supplement: none, caption: caption)
#let explanation(body) = block(breakable: true, above: 9pt, below: 9pt)[
  #set par(first-line-indent: (amount: 2em, all: true))
  #body
]
#let stage(label, detail) = [
  #text(font: hei, weight: "bold", label) #linebreak()
  #detail
]
#let flow(cells, widths) = table(
  columns: widths, inset: 6pt, align: center + horizon,
  stroke: .45pt + rgb("#6b7280"),
  fill: (_, _) => rgb("#f7f8fa"),
  ..cells,
)

#let evidence(where, paragraphs) = [
  #block(sticky: true)[#set par(first-line-indent: 0pt)
    #text(font: hei, size: 10.5pt)[原文摘录　#where]]
  #set text(font: "Times New Roman", size: 10pt, lang: "en", fill: rgb("#39414a"))
  #set par(first-line-indent: 0pt, leading: .42em, spacing: .55em)
  #for para in paragraphs {
    text(para)
    parbreak()
  }
]

= 论文原文摘录


#show heading: it => block(sticky: true, above: 10pt, below: 7pt)[
  #set par(first-line-indent: 0pt)
  #text(font: hei, weight: "bold", size: (15pt, 13pt, 12pt).at(calc.min(it.level, 3) - 1), it.body)
]


== 一、研究背景与论文贡献

=== 个股定价、检验资产与传统排序

#evidence("引言，第 2447–2448 页", ("Despite recent advances in data and estimation techniques, a model that prices individual stocks remains elusive. Empirically, this ultimate objective is often replaced by a more feasible one: pricing a cross-section of characteristic-based portfolios, such as single or double sorts and long-short anomalies. In doing so, the researcher hopes that the inference she draws about a model that spans these test assets is informative about the model that prices individual stocks. However, this requires a crucial assumption, mostly taken for granted, that the chosen managed portfolios span the same investment opportunity set as that formed by individual stocks, conditional on firm characteristics. We show that traditional single/double sorts and their combinations and portfolios based on return prediction via popular machine learning techniques fail this requirement.", "The traditional way of building managed portfolios relies on unconditional single and double sorts, for example, the 25 size and value portfolios of Fama and French (1993). These cross-sections suffer from a severe curse of dimensionality while failing to reflect the joint effect of multiple characteristics and neglecting their interactions. Stacking multiple single/double sorts together does not address the underlying problem: even with hundreds of portfolios, they still miss important interaction effects, while at the same time being full of duplicate portfolios and noisy repackaging of the same underlying economic risks. We show that this approach to building portfolios drastically fails to span the SDF even in large dimensions and leads to incorrect conclusions when used to evaluate or construct asset pricing models. AP Trees, in contrast, address all of the crucial problems of conventional sorts: complex interactions, the curse of dimensionality, repackaging, and duplication.",))

=== 资产定价树与论文主要贡献



#evidence("引言，第 2448 页；摘要，第 2447 页", ("Our solution, Asset Pricing Trees (AP Trees), provides a new way to group individual stocks into managed portfolios that reflect the information embedded in a given set of characteristics. This solution delivers a small cross-section of interpretable and well-diversified portfolios that, importantly, together span the SDF projected on individual stock returns. Our method is rooted in the idea of decision trees and builds on the appeal of popular standard double and triple sorts. It has two key elements: (i) constructing potential tree-based portfolios (conditional sorts) and (ii) the pruning of the overall portfolio set based on the global SDF spanning requirement. Pruning reveals which characteristics to use in sorts and where to split a cross-section of firms to get a small set of long-only portfolios that together span the SDF.", "We build cross-sections of asset returns for a given set of characteristics, that is, managed portfolios serving as test assets, as well as building blocks for tradable risk factors. We use decision trees to endogenously group similar stocks together by selecting optimal portfolio splits to span the stochastic discount factor, projected on individual stocks. Our portfolios are interpretable and well diversified, reflecting many characteristics and their interactions. Compared to combinations of dozens (even hundreds) of single/double sorts, as well as machine-learning prediction-based portfolios, our cross-sections are low-dimensional yet have up to three times higher out-of-sample Sharpe ratios and alphas.",))

== 二、资产定价树的构造

=== 条件排序与树节点

#evidence("第 I.D–E 节，第 2460–2461 页；图 1，第 2449 页", ("Figure 1, Panel A, provides an example of a conditional tree of depth 3, where stocks are first sorted by size, then value, and then size again (i.e., all potential portfolios—final and intermediate nodes—rely on up to three consecutive splits). At time t, all stocks that have valid size and value information from t − 1 are first sorted into groups 11 and 12 based on their size at t − 1. Group 11 is then split into 111 and 112, and group 12 is split into 121 and 122. The key point here is that the marginal splitting value for groups 11 and 12 might not be equal to the unconditional median, since they are based on the conditional information of the previous size split. Finally, the four groups 111, 112, 121, and 122 are further split into two portfolios each, to form eight level-three portfolios. The notation of each node therefore reflects a unique chosen path along the tree with a specified list and order of split criteria.10 Conditional splits have two effects: they capture conditional dependence between characteristics and ensure portfolio diversification by controlling the number of stocks in each node.", "The recursive overlapping structure of portfolios in an AP Tree is a unique feature that makes it a particularly appealing choice for building test assets. AP-Trees create managed portfolios in both final and intermediate nodes, continuous in the underlying firm characteristic values. Children nodes of a tree correspond to more granular splits based on the underlying information. Keeping two children nodes separate therefore is equivalent to deciding to make a particular split in the tree, and is beneficial if it leads to a better span of the SDF projected on returns. Choosing only the parent node (and removing the children nodes) provides a natural way to merge two portfolios if the split does not help the overall objective function. Hence, selecting a sparse set of portfolios from the intermediate and final nodes of an AP Tree corresponds to deciding on how to split the tree, a process we call pruning. Importantly, such a decision should be based on the overall objective function in mind: the optimal set of portfolios/splits for total return prediction could be very different from the optimal set that aims to span the SDF. Our selection procedure for a sparse set of portfolios is discussed in detail in Section II and is based on the latter.",))

=== 个股收益上的随机贴现因子

#evidence("第 I.A 节，第 2455 页；原文式（1）", ("Our goal is to find the SDF that prices individual stocks (hereafter referred to as the SDF). Given the space of all individual stock returns Rt in excess of the risk-free rate, under no-arbitrage there is a unique SDF Mtstock with the lowest variance, or equivalently a conditional MVE tangency portfolio, which is spanned by the excess returns of individual assets and prices individual stock returns. Cross-sectional asset pricing research links conditional expected stock returns to a large set of firm characteristics. Given a set of characteristics Ct−1 as the available information set, a conditional SDF MtC is constructed by its projection on the space of individual stock excess returns Rt as follows:",))

== 三、AP 剪枝与投资组合筛选

=== 整体定价目标与稳健矩估计

#evidence("第 II 节，第 2466 页", ("Our AP Pruning is a novel approach for selecting a small set of AP Tree nodes with the most nonredundant pricing information for spanning the SDF. Our selection procedure is based on a global robust asset pricing objective. Importantly, we consider both final and intermediate nodes of all the trees simultaneously, reflecting sparsity in both depth and types of the splits. AP Pruning has two elements: (i) selection of an optimal sparse set of AP Tree portfolios spanning the SDF is achieved by LASSO, and (ii) additional shrinkage in the first and second moments provides robust moments that protect against overfitting and deliver reliable portfolio selection. In this section, we provide a summary of the procedure. Formal mathematical statements, detailed derivations, and implementation descriptions are presented in the Internet Appendix.", "Consider the whole cross-section of excess returns on portfolios built with AP Trees and denote their sample estimates of the mean and covariance matrix by μ̂ and Σ̂, respectively. In population, the SDF Mᶜₜ that prices all AP Tree portfolios satisfies E[Rᵐᵃⁿᵃᵍᵉᵈₜ Mᶜₜ] = 0 and has the well-known explicit solution ω = Σ⁻¹μ for the SDF weights. We solve this SDF moment problem applied to all final and intermediate nodes of AP Trees for any possible combination of splits. The naive sample estimate ω̂_naive = Σ̂⁻¹μ̂ suffers from substantial overfitting in a high-dimensional setting. AP Pruning, defined below, replaces sample moments with robust moment estimates and finds a sparse SDF that minimizes the weighted pricing errors for all tree portfolios.",))

=== 从训练到测试的 AP 剪枝

#evidence("第 II 节，定义 1，第 2466–2467 页", ("Divide the data into three nonintersecting subsamples for use in training, validation, and testing. AP Pruning for out-of-sample evaluation consists of the following steps:", "(1) For a given set of values of tuning parameters λ0, λ1, and λ2, use training data to estimate the robust SDF weights ω̂(λ₀, λ₁, λ₂):", "where 1 denotes a vector of ones, ∥ω∥1 = ΣNi=1 |wi|, and N is the number of assets.", "(2) On the validation data select the tuning parameters (λ0, λ1, λ2) that maximize the Sharpe ratio of the robust SDF. This determines the SDF weights ωˆrobust.", "(3) On the previously unused testing subsample of data evaluate the fully out-of-sample performance of the SDF and the properties of the selected individual portfolios.", "(1) The LASSO-type shrinkage leads to a sparse representation of the SDF, selecting a small number of AP-Tree basis assets.", "(2) The robust mean estimate shrinks the sample average portfolio returns toward their cross-sectional average value, since the highest (lowest) sample returns in a large cross-section are likely to be overestimated (underestimated).",))

=== 稳健切点组合及其等价性



#evidence("第 II 节，定义 2 与命题 2，第 2468 页", ("DEFINITION 2 (Robust Tangency Portfolio): Divide the data into three nonintersecting subsamples for use in training, validation, and testing. The robust tangency portfolio of AP Trees is constructed as follows: (1) For a given set of tuning parameters μ₀, λ₁, and λ₂, use the training data to solve [equation (2)], where 1 denotes a vector of ones, ‖ω‖₂² = Σᵢ ωᵢ², ‖ω‖₁ = Σᵢ |wᵢ|, and r_f is the risk-free rate. (2) Use the validation data to estimate the Sharpe ratio of the optimal portfolio from equation (2) as a function of tuning parameters (μ₀, λ₁, λ₂). Select parameters that maximize the Sharpe ratio, which yield the weights of the tangency portfolio. (3) On the previously unused testing subsample, evaluate the fully out-of-sample performance of the tangency portfolio and the properties of the selected individual portfolios.", "PROPOSITION 2 (Equivalence of AP-Pruning and Robust Tangency Portfolio): AP-Pruning in Definition 1 is equivalent to the robust tangency portfolio construction in Definition 2. The target return corresponds to mean shrinkage, while the ridge penalty corresponds to variance shrinkage.",))

== 四、实证设计与主要研究发现

=== 样本、特征和基准组合

#evidence("第 III.A–B 节，第 2471–2472 页", ("We use standard data from CRSP/Compustat to construct portfolios based on firm-specific characteristics from January 1964 to December 2016, and the one-month Treasury bill rate as a proxy for the risk-free rate, yielding 53 years of monthly observations.", "To build sorting variables for decision trees and standard portfolio sorts, we construct 10 firm-specific characteristics from the Kenneth French Data Library, based on accounting and market data. Market-based measures are updated monthly, while all of the accounting variables are updated at the end of June, following convention. A full description of the data can be found in Table A.I in Appendix A.", "To establish baseline empirical results closest to the current literature, we start with a triplet of stock-specific characteristics—size and two other variables—which implies a set of 36 cross-sections based on three variables each. We consider a cross-section of AP Trees with depth four and its closest analogue in the literature: 32 and 64 triple sorts.18 All of the portfolios are value-weighted, and we exclude level-four nodes based on a single characteristic to avoid what could be considered an unfair advantage of AP Trees going into extreme tails.19 We select 40 AP Tree portfolios in the baseline empirical application, which makes the dimension of pruned trees comparable to Fama-French triple-sorted 32 and 64 portfolios. Below, we investigate this choice further. Our main results are based on measuring out-of-sample forward-looking performance of portfolios. We divide all of the data into three samples as described in Figure 5.",))

=== 三特征横截面与传统排序的比较

#evidence("第 IV.A 节，第 2473–2475 页", ("We start by evaluating out-of-sample SDFs spanned by cross-sections of different basis assets, based on three characteristics. Figure 6, Panel A, presents monthly Sharpe ratios (SR), achievable with AP Trees, triple sorts, and the cross-section-specific long-short portfolios XSF (accompanied by the market factor). Cross-sections are sorted based on the SR achievable with 40 AP Tree portfolios. Full results are reported in Table B.II of Appendix B.", "Could it be that the difference in SR is simply driven by a higher loading on conventional risk factors? This does not seem to be the case. Figure 6, Panel B confirms that the pricing error of the robust SDF, constructed from AP Trees, is the highest among different basis assets. In fact, the pattern in these pricing errors aligns exactly with the total SR achieved for different characteristics. While the Fama-French five-factor model successfully spans some of the cross-sections built with triple sorts, it fails to capture the information reflected in the AP Tree portfolios. Consider, for example, the case of size, value, and profitability (cross-section 2). The SDF spanned by triple sorts does not have a significant alpha when pitted against Fama-French five factors, while the one built from AP Trees has a t-statistic of 8.", "Conventional factor models, as measured by XS-R2, also fail to explain the spread of average returns within AP Tree cross-sections (see Figure 6, Panel C). Typically, cross-sections that obtain an R2 of more than 80% would be considered well explained by the set of factors, and this is indeed largely the case for triple sorts and the Fama-French five-factor model. In contrast, the average level fit of the model is hardly over 50% using AP-Tree cross-sections, with some of the cross-sections having an XS-R2 below 25%.",))

=== 规模、经营盈利能力和投资案例

#evidence("第 IV.E 节，第 2481–2482 页", ("Table I presents summary statistics for the cross-sections built using AP Trees and triple sorts. SDFs spanned by AP Trees have higher SR and generally larger pricing errors α (or, equivalently, lower cross-sectional XS-R2) than the conventional portfolios, based on the unconditional quantiles. Interestingly, the performance of the SDF based on only 10 portfolios is already very close to the full SDF based on 40 test assets. This is reassuring, since smaller cross sections are intuitively very appealing and allow for easier interpretation of the spanning tests, sources of risk premia, or factors based on them. Furthermore, this decision is guided directly by data-driven selection from the validation sample. Figure 10, Panel A shows that a small number of original test assets is indeed enough to span most of the SDF, without introducing the danger of overfitting.",))

=== 删除交互节点的检验

#evidence("第 IV.C 节，第 2478 页", ("We now turn to identifying the sources of the AP Trees performance. One of the advantages of using AP Trees lies in their natural ability to impose various constraints on the set of potential basis assets, which can be achieved by simply removing particular nodes of the trees before applying the pruning procedure. Nonlinearity of characteristic impact has been the focus of many recent papers in asset pricing (see, for example, Freyberger, Neuhierl, and Weber (2020)). However, this nonlinearity can come from two major sources: a nonlinear impact of a particular characteristic on asset returns/volatility and complicated general interaction effects among characteristics. To test these competing channels, we remove all of the interaction nodes with different characteristics of the trees. The resulting AP Trees essentially reflect the universe of single-sorted basis assets. While the robust mean-variance approach of Section II still allows us to track the nonlinear impact of stand-alone characteristics, it shuts down the channel for interactions. Importantly, our approach does not require exact parametrization of these effects, that is, combining conditional sorts with pruning allows us to capture general forms of nonlinearities without having to model them explicitly.", "Figure 8 reveals that even when facing only three characteristics at a time, out-of-sample Sharpe ratios without interactions are on average half as large as those of AP Trees that include interaction nodes. This further highlights the importance of modeling dependencies of the conditioning information in the SDF (and resulting cross-sections). Based on Figure 6, Panel A, SRs of the MVE portfolios that are based on simple cross-section-specific long-short factors XSF are lower than those of AP Trees even when the latter do not include interaction nodes. This suggests that the SDF places asymmetric weights on the extreme quantiles of single-sorted portfolios, which form the long and short legs of conventional factors. Therefore, nonlinearities matter even in the absence of characteristic interactions.",))

=== 收益预测组合和 V 树对照

#evidence("第 IV.D 节，第 2480–2481 页", ("We use the best-performing deep neural network of Gu, Kelly, and Xiu (2020) to predict next-period returns based on current-period characteristics and sort stocks into decile portfolios based on the prediction.22 The first decile portfolio is a value-weighted average of the 10% of stocks with the highest predicted returns. We also consider portfolios based on return prediction via random forest, another popular ML technique exploiting a collection of characteristic-based decision trees for return prediction.23 Deep neural network and random forest are the two best-performing methods for return prediction (see Gu, Kelly, and Xiu (2020)) and hence provide an appropriate benchmark for off-the-shelf ML tools. We build robust MVE portfolios from 10 prediction deciles formed using both methods (labeled DL-MV and RF-MV for deep learning and random forest, respectively). In addition, we consider a popular value-weighted long-short strategy, labeled DL-LS and RF-LS, which buys stocks in the highest prediction decile and sells those in the lowest one.", "Figure 9 presents out-of-sample SRs and pricing errors of the SDFs spanned by AP Trees, V Trees, and ML-based portfolios based on return prediction. First, AP-Trees clearly stand out in terms of SRs, which are always two to three times larger than those of alternative cross-sections. The Fama-French five-factor model is successful in spanning at least half of the cross-sections based on leading ML methods, yet it fails in AP Trees. In addition, the figure also clearly indicates that information in the mean is crucial in selecting basis assets: V-Trees provide the least informative and easiest-to-price cross-sections, even though they start from the same conditional sorting and stability-inducing ridge penalty in the pruning as AP Trees. Their performance is poor since targeting just the variance in selecting basis assets is an obviously wrong criterion. Finally, leading return-prediction portfolios (DL-MV, DL-LS, RF-MV, and RF-LS) display similar poor performance. While flexible off-the-shelf ML methods do a great job at predicting returns per se, these are not the right tools for building a cross-section of asset returns, and they require significant adaptation rooted in economic theory. In other words, optimal signal extraction for an asset pricing problem requires an asset pricing objective.",))

=== 十项公司特征下的比较

#evidence("第 V 节，第 2493 页", ("Using the best (sparse and robust) combination of the 25 × 9 double-sorted portfolios is probably the best one could do within the standard framework, allowing one to achieve monthly out-of-sample SRs of about 0.4 to 0.45, depending on the number of portfolios. AP Trees, however, raise that bar even higher: on average, they provide a 0.1 increase in the monthly SR relative to the 25 × 9 double-sorted portfolios (in relative terms, this is roughly a 20% increase over 25 × 9 double sorts and a 80% to 100% increase over anomaly-based deciles). Interestingly, most of the empirical performance of the SDF is achieved with about 20 to 30 portfolios, indicating large redundancies and repackaging in the cross section sorted by 10 characteristics.",))

== 五、基于 AP Trees 的组合构建与样本外配置

=== 估计基础组合并固定配置权重

#evidence("第 III.B 节，第 2472–2473 页；基准组合市值加权见同节第 2472 页", ("Training sample. We use the first 20 years of data to estimate portfolio characteristics and fix their selection for a range of tuning parameters values. We form AP-Trees of depth four and estimate average returns and covariances for both final and intermediate nodes that are then used to construct an efficient portfolio frontier with elastic net regularization. For different levels of shrinkage (lasso, ridge, and target expected return), we select optimal test assets and form the corresponding SDF spanned by them. The same procedure is applied to triple sorts and other benchmark test assets, allowing us to focus on the effect of using different basis assets.", "Validation sample. Ten years of returns are used to select tuning parameters. We track the performance of the portfolio frontier (formed in the training sample) based on validation data, and select optimal shrinkage to maximize its Sharpe ratio. A LASSO penalty is used to set the number of non-zero weights to the target number of portfolios, K, delivering portfolio selection. We then fix the chosen portfolios and their weights in the SDF.", "Testing sample. The last 23 years of data are used to compare the performance of different basis assets, achieved fully out-of-sample.",))

=== 固定选中节点并重新估计权重

#evidence("第 IV.F 节，第 2489–2491 页", ("All of our results thus far assume a constant projection of the SDF on the set of basis assets. To study time variation in these weights, we fix the portfolio selection based on the training and validating samples and estimate the optimal robust combination of the basis assets on a rolling window of 20 years.", "Figure 13 summarizes our findings. First, time variation in the SDF weights seems to be important empirically for both triple sorts and AP Trees. It definitely improves the out-of-sample performance of the robust SDF, as it allows us to achieve a higher SR with almost all of the cross-sections. The difference is large, both statistically and economically. Second, using AP Trees with flexible weights uniformly dominates triple sorts across the whole set of characteristics, including short-term reversal, which presented a challenge earlier (cross-sections 30, 4, and 11).",))

== 六、稳健性检验、研究局限与结论

=== 限制小盘股暴露后的结果

#evidence("第 IV.E 节，第 2489–2490 页", ("Finally, the flexible nature of AP Trees allows us to directly investigate the role of small caps in the SDFs spanned by different test assets. Table III, Panel A, presents results after removing all nodes with an average size quantile below 40% of the market-wide distribution, thus implicitly not allowing for splits that lead to portfolios with too many small-cap stocks. We find that AP Tree portfolios are still harder to price and remain more informative about the SDF, even after removing portfolios consisting of small-cap stocks. Following Kozak, Nagel, and Santosh (2020), we also start with the universe of liquid stocks that have capitalization above 0.01% of the total market, which currently corresponds to roughly the 600 largest stocks in the United States (Panel B). This removes not only micro- but also many small- to medium-cap stocks. As expected, SRs and pricing errors become significantly lower than when using the whole data set, but the qualitative difference between AP Trees and conventional sorting remains. For example, the out-of-sample SR of the SDF spanned by 10 AP-Tree portfolios is almost double that of triple sorts. Furthermore, all AP Tree SDFs alphas remain significant even at the level of 1%, while triple sorts are routinely spanned by conventional factors.",))

=== 作者结论

#evidence("第 VI 节，第 2494–2495 页", ("We propose a novel way to build characteristic-based cross-sections of returns that captures the complex information of a large number of crosssectional stock return predictors. AP Trees deliver a small number of long-only portfolios that (i) reflect information in many stock-specific characteristics allowing for conditional interactions and nonlinearities, (ii) provide test assets for asset pricing models that are closer to spanning the SDF and are considerably harder to price than conventional cross-sections, and (iii) act as building blocks for the SDF that performs well out-of-sample in various empirical applications. Our approach generalizes the idea of characteristic-based sorting to decision trees to better capture complex interactions among many characteristics and selects a sparse set of portfolios with the most relevant and nonredundant information. As a result, it reflects the importance of both the type of characteristics (and their interactions) and the granularity of the underlying splits. We show that conventional cross-sections (including hundreds of portfolios stacked against each other) do not fully reflect the information contained in the characteristics of the underlying stocks and often present a rather crude, if not misguided, description of expected returns. Our approach is flexible and allows for many additional restrictions and modifications to the underlying procedure.",))

