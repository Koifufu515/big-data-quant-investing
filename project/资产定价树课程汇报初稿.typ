// 复用《厦大毕业论文模板.typ》的正文版心、字体、段落及标题样式。
#set document(title: "资产定价树课程汇报初稿")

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
#align(center)[
  #set par(first-line-indent: 0pt)
  #text(font: hei, weight: "bold", size: 18pt)[资产定价树与股票收益横截面]

  《大数据与量化投资》课程汇报初稿

  #text(size: 10.5pt)[Bryzgalova、Pelger 和 Zhu（2025）  _Forest through the Trees: Building Cross-Sections of Stock Returns_  _The Journal of Finance_，80(5)，2447–2506。#link("https://doi.org/10.1111/jofi.13477")[DOI 10.1111/jofi.13477]]
]
#outline(title: [目录], depth: 1)
= 一、研究背景与论文贡献

== 个股定价、检验资产与传统排序

#text("尽管数据和估计技术近年来不断进步，建立能为个股定价的模型仍然困难。实证研究常将这一目标换成一个更易操作的问题，即为基于公司特征构建的组合横截面定价，例如单重排序、双重排序或多空异象组合。研究者希望，对能够张成这些检验资产的模型所得的推断，也能帮助判断模型是否能为个股定价。然而，这依赖一个往往被视为理所当然的假设。在给定公司特征后，选定的管理型投资组合必须与个股张成同一个投资机会集合。本文表明，传统单重和双重排序及其组合，以及根据常用机器学习算法的收益预测构建的组合，均未满足这一要求。")

#text("传统的管理型投资组合采用无条件的单重或双重排序，例如 Fama 和 French（1993）构建的 25 个规模与价值组合。这类横截面面临严重的维度灾难，难以反映多个特征的联合作用与交互效应。叠加多组单重或双重排序也无法解决这一问题。即使有数百个组合，它们仍会遗漏重要的交互效应，同时包含大量重复组合，有些只是以带有噪声的方式重新包装了相同的基础经济风险。本文表明，这类高维组合依然远不能张成 SDF，拿它们来评估或构建资产定价模型容易得出错误结论。AP 树能够同时处理复杂交互、维度灾难、重复包装及组合冗余。")


== 资产定价树与论文主要贡献

#text("我们的解决办法是资产定价树（AP 树）。它提供了一种将个股划分为管理型投资组合的新方式，使组合反映给定特征集合中的信息。该方法产生由少量可解释、充分分散的组合构成的横截面。这些组合共同张成投影到个股收益上的随机贴现因子。该方法以决策树为基础，并沿用流行的标准双重和三重排序的优点。它包含两个要素：（一）构造基于树的候选投资组合，即条件排序；（二）按照张成整体随机贴现因子的要求，对全部候选组合进行剪枝。剪枝确定排序使用哪些特征，以及在何处对公司横截面进行划分，从而获得一小组共同张成随机贴现因子的纯多头组合。")

#text("给定一组公司特征，本文构建资产收益的横截面，即一组既可用作检验资产、又可用于构造可交易风险因子的管理型投资组合。我们采用决策树，选择最优的组合划分，将相似股票内生地归入同一组，以张成投影到个股收益上的随机贴现因子。所得组合具有可解释性且充分分散，能够反映多种特征及其交互效应。与由数十个乃至数百个单重或双重排序组合叠加而成的横截面，以及基于机器学习收益预测构建的投资组合相比，本文构建的横截面维度更低，样本外夏普比率和阿尔法最高可达到对照方法的三倍。")


= 二、资产定价树的构造

== 条件排序与树节点

#text("图1的A面板展示一棵深度为3的条件树。股票先按规模排序，再按价值排序，最后再按规模排序。所有候选组合，包括叶节点和中间节点，最多经过三次连续划分。在时点 t，先按 t−1 时点的规模，把当时规模与价值数据均有效的股票分成第11组和第12组。再将第11组分为111和112，将第12组分为121和122。由于阈值基于第一次规模划分后的条件信息，两组各自的划分阈值未必等于全样本无条件中位数。最后把111、112、121和122各分成两个组合，得到八个第三层组合。每个节点的标签都代表一条唯一的树路径，指定了划分标准及其顺序。条件划分既能捕捉特征之间的条件依赖关系，也能通过控制各节点中的股票数量保证组合的分散程度。")

#text("AP 树投资组合具有递归且相互重叠的结构，这一特点使它特别适合构建检验资产。AP 树的叶节点和中间节点都形成管理型投资组合，各节点在底层公司特征取值空间中对应连续的区域。子节点是在已有信息上做出的更细划分。分别保留两个子节点，相当于决定执行树上的某一次划分。当这样做可以更充分地张成投影到收益上的随机贴现因子时，就有保留的价值。如果划分对整体目标函数没有帮助，可以只选择父节点并移除两个子节点，自然地把两个组合合并。从中间节点和叶节点中选择稀疏的组合集合，就相当于决定在树上保留哪些划分，作者称这一过程为剪枝。划分决策应以整体目标函数为依据。为预测总收益而选出的最优组合及划分，可能与以张成随机贴现因子为目标选出的组合及划分很不相同。第 II 节详述的稀疏筛选程序采用后一个目标。")

#paper-image("汇报初稿素材/原文图1.png", "原刊图 1　规模与价值：相同深度的 AP 树和双重排序，第 2449 页。", 78%)


== 个股收益上的随机贴现因子

#text("我们的目标是找到能为个股定价的随机贴现因子，以下均简称 SDF。给定全部个股超额收益所构成的空间，根据无套利条件，存在唯一一个方差最小的个股 SDF，等价地说，存在一个条件均值—方差有效的切点组合。它由个股超额收益张成，并为个股收益定价。横截面资产定价研究把股票的条件预期收益与一组大量公司特征联系起来。给定一组特征作为可用信息集，作者把条件 SDF 投影到个股超额收益空间，将其构造如下。")

#paper-image("Forest through the Trees（中文译稿）/assets/math-9-1.png", "原刊第 2455 页　条件随机贴现因子在个股超额收益空间上的投影。", 90%)

#paper-image("Forest through the Trees（中文译稿）/assets/math-9-2.png", "原刊式（1），第 2455 页。", 90%)


= 三、AP 剪枝与投资组合筛选

== 整体定价目标与稳健矩估计

#text("AP 剪枝用于选择少量树节点，使它们为张成随机贴现因子提供尽可能多的非冗余定价信息。筛选所依据的是稳健的整体资产定价目标。方法同时考虑所有树的叶节点和中间节点，因此在划分深度和划分类型两方面均可实现稀疏选择。剪枝包括两部分。第一，通过 LASSO 选择能够张成随机贴现因子的稀疏组合集合。第二，通过对一阶矩和二阶矩进一步收缩，得到稳健的矩估计，减少过拟合并提高组合筛选的可靠性。本节概述程序，正式数学表述、详细推导和实施说明见在线附录。")

#text("考察由 AP 树构造的组合的全部超额收益横截面，并以样本均值和样本协方差矩阵分别作为它们的均值和协方差估计。在总体中，给全部 AP 树组合定价的条件 SDF 满足组合超额收益和 SDF 乘积的期望为零。SDF 权重的显式解是协方差矩阵的逆乘均值向量。作者对任意划分组合下 AP 树的全部叶节点和中间节点求解这一矩条件问题。在高维设定下，直接将样本矩代入得到的朴素估计存在严重过拟合。下面定义的 AP 剪枝以稳健矩估计替换样本矩，并寻找能使全部树组合的加权定价误差最小的稀疏 SDF。")


== 从训练到测试的 AP 剪枝

#text("将数据划分为彼此不重叠的训练、验证和测试子样本。用于样本外评价的 AP 剪枝包括以下步骤。")

#text("（1）给定一组调节参数 λ₀、λ₁ 和 λ₂，利用训练数据估计稳健的随机贴现因子权重。")

#text("其中 1 为全一向量，权重的 L1 范数为各分量绝对值之和，N 为资产数。")

#text("（2）在验证数据中选择使稳健随机贴现因子夏普比率最大的调节参数 λ₀、λ₁ 和 λ₂，由此确定稳健的随机贴现因子权重。")

#text("（3）在先前未使用的测试子样本中，评价随机贴现因子的完全样本外表现，以及入选的各基础组合的性质。")

#text("（1）LASSO 型收缩使随机贴现因子的表示稀疏，从而选出少量 AP 树基础资产。")

#text("（2）稳健的均值估计将组合的样本平均收益向横截面平均值收缩。在大的横截面中，最高的样本收益可能被高估，最低的样本收益可能被低估。")

#paper-image("Forest through the Trees（中文译稿）/assets/math-20-1.png", "原刊定义 1 的目标函数及稳健矩估计，第 2466 页。", 92%)


== 稳健切点组合及其等价性

#text("定义2（稳健切点组合）。将数据分为训练、验证和测试三个互不相交的子样本。按以下步骤构建 AP 树的稳健切点组合。（1）给定调节参数 μ₀、λ₁ 和 λ₂，用训练数据求解式（2）。其中 1 表示全一向量，权重的 L2 范数平方为各分量的平方和，L1 范数为各分量的绝对值之和，r_f 为无风险利率。（2）在验证数据上估计式（2）最优组合的夏普比率，将其表示为调节参数的函数。选取夏普比率最大的参数，由此得到稳健切点组合的权重。（3）在先前未使用的测试子样本上，评价稳健切点组合完全样本外的表现及入选基础组合的性质。")

#text("命题2（AP 剪枝与稳健切点组合的等价性）。定义1的 AP 剪枝与定义2的稳健切点组合构造等价。目标收益对应均值收缩，岭惩罚对应方差收缩。")

#paper-image("汇报初稿素材/原文公式2.png", "原刊式（2），第 2468 页。", 78%)


= 四、实证设计与主要研究发现

== 样本、特征和基准组合

#text("作者采用 CRSP/Compustat 的标准数据，利用公司特征构造投资组合。数据从1964年1月持续到2016年12月，以一个月期国库券利率代理无风险利率，共有53年的月度观测。")

#text("为构造决策树与传统组合排序所需的排序变量，作者依据 Kenneth French 数据库，从会计和市场数据中构造了10项公司特征。市场指标按月更新，所有会计变量按照惯例在6月末更新。完整变量说明见附录 A 的表 A.I。")

#text("为了使基准实证结果尽可能接近已有文献，作者首先每次使用三项公司特征，即规模和另外两个变量，从而得到36个三特征横截面。比较对象为深度为4的 AP 树，以及文献中与之最接近的32个和64个三重排序组合。所有基础组合都按市值加权。为避免 AP 树因进入极端尾部而获得可能不公平的优势，作者排除了只使用单个特征得到的第四层节点。基准实证选择40个 AP 树组合，使剪枝后组合数与 Fama–French 的32个和64个三重排序组合可比。下文还进一步讨论这一选择。主要结果基于组合的前向样本外表现，全部数据按图5划分为三个样本。")

#paper-image("Forest through the Trees（中文译稿）/assets/figure-5.png", "原刊图 5　实证研究的时间线，第 2472 页。", 94%)


== 三特征横截面与传统排序的比较

#text("作者先评价由不同三特征基础资产横截面张成的样本外随机贴现因子。图6的 A 面板显示 AP 树、三重排序和特征组专属多空组合 XSF 加市场因子所能实现的月度夏普比率。横轴按40个 AP 树组合可实现的夏普比率排序。完整结果见附录 B 的表 B.II。")

#text("夏普比率的差异是否只是因为对传统风险因子的暴露较高？情况似乎并非如此。图6的B面板表明，在不同基础资产中，由 AP 树构造的稳健 SDF 的定价误差最高。对于不同特征组合，这些定价误差的变化模式与取得的整体夏普比率恰好一致。Fama–French 五因子模型可以张成部分由三重排序构造的横截面，但无法刻画 AP 树组合反映的信息。例如，对规模、价值和盈利能力这一组特征（横截面2），三重排序张成的 SDF 相对 Fama–French 五因子的阿尔法不显著，而 AP 树构建的 SDF 对应的 t 统计量为8。")

#text("按横截面 R² 衡量，传统因子模型也难以解释 AP 树横截面中平均收益的差异，见图6的 C 面板。横截面 R² 超过80%通常被认为是拟合较好，这基本符合 Fama–French 五因子模型对三重排序组合的情况。对 AP 树横截面，该模型的平均拟合水平几乎没有超过50%，部分横截面的 R² 低于25%。")

#paper-image("Forest through the Trees（中文译稿）/assets/figure-6.png", "原刊图 6　基于三个公司特征构建的横截面，第 2474 页。", 66%)


== 规模、经营盈利能力和投资案例

#text("表 I 汇总了 AP 树和三重排序横截面的统计量。与依据无条件分位数构造的传统组合相比，AP 树所张成的随机贴现因子具有更高的夏普比率，定价误差 α 通常也更大，等价地说，横截面 R² 较低。仅用10个投资组合所得的随机贴现因子，表现已十分接近使用40个检验资产的结果。较小的横截面更容易用来解释张成检验、风险溢价来源以及基于这些资产构成的因子。这个选择由验证样本的数据决定。图10的 A 面板表明，少量原始检验资产足以张成随机贴现因子的大部分信息，同时避免引入过拟合风险。")

#paper-image("Forest through the Trees（中文译稿）/assets/table-I.png", "原刊表 I　基于规模、经营盈利能力和投资的收益横截面，第 2482 页。", 88%)


== 删除交互节点的检验

#text("下面考察 AP 树表现的来源。AP 树的一个优点是，可以在剪枝之前移除某些节点，从而自然地对候选基础资产集合施加各种限制。公司特征影响的非线性是近期多篇资产定价论文的研究重点，例如 Freyberger、Neuhierl 和 Weber（2020）。非线性可来自两个主要方面：某个特征对资产收益或波动率的非线性影响，以及公司特征之间复杂的一般交互效应。为了比较这两种机制，作者从树中删除使用不同特征的所有交互节点。所得的 AP 树实质上涵盖单重排序构造的全部基础资产。第 II 节的稳健均值—方差方法仍可以刻画单个特征的非线性影响，但特征之间的交互渠道被关闭。该方法无需给出这些效应的确切参数形式，条件排序与剪枝相结合即可捕捉一般形式的非线性，无需显式建模。")

#text("图8显示，即使每次只考虑三个特征，去掉交互节点后的样本外夏普比率平均也只有保留交互节点时的一半。这进一步说明，在随机贴现因子及由此形成的横截面中，对条件信息间的依赖关系建模具有重要意义。根据图6的 A 面板，基于简单的特征组专属多空因子 XSF 得到的均值—方差有效组合，即使与去掉交互节点的 AP 树相比，夏普比率也更低。这表明，随机贴现因子对单重排序组合两端分位的权重并不对称，而这些极端分位构成了传统因子的多头端和空头端。即使没有特征交互，非线性关系仍然重要。")

#paper-image("Forest through the Trees（中文译稿）/assets/figure-8.png", "原刊图 8　交互节点的影响，第 2478 页。", 91%)


== 收益预测组合和 V 树对照

#text("作者使用 Gu、Kelly 和 Xiu（2020）中表现最好的深度神经网络，根据当期公司特征预测下期收益，再按预测值将股票分成十组。排名最高的十分位组合，是预测收益最高的10%股票的市值加权平均。作者还考察了随机森林预测产生的组合。随机森林利用多棵基于特征的决策树预测收益。深度神经网络和随机森林是 Gu 等（2020）中表现最佳的两种收益预测方法，因此适合作为通用机器学习工具的对照。作者分别使用两种模型的十个预测分组构造稳健均值—方差有效组合，称为 DL-MV 和 RF-MV。此外还考虑市值加权的多空策略 DL-LS 和 RF-LS，买入预测收益最高组并卖出最低组。")

#text("图9比较 AP 树、V 树和基于机器学习收益预测得到的组合所张成的随机贴现因子，报告样本外夏普比率与定价误差。AP 树的夏普比率明显较高，为其余横截面的两至三倍。Fama–French 五因子模型能够张成至少一半基于主要机器学习方法的横截面，却不能张成 AP 树横截面。图中还可看出，在选取基础资产时，均值信息具有重要作用。尽管 V 树与 AP 树采用相同的条件排序，并在剪枝中采用有助于稳定估计的岭惩罚，V 树所构成的横截面提供的信息最少，也最容易定价。作者将其较差表现归因于基础资产选择只考虑方差。表现领先的收益预测组合 DL-MV、DL-LS、RF-MV 和 RF-LS 在本项检验中表现同样较弱。作者认为，灵活的通用机器学习方法能够有效预测收益，但应用于构建资产收益横截面时需要针对经济理论进行调整。资产定价问题中的最优信号提取需要采用相应的资产定价目标。")

#paper-image("Forest through the Trees（中文译稿）/assets/figure-9.png", "原刊图 9　AP 树与基于通用机器学习方法构建的横截面，第 2481 页。", 79%)


== 十项公司特征下的比较

#text("对25×9个双重排序组合做最优的稀疏稳健配置，可能已接近传统框架可以达到的最好结果。根据组合数量不同，月度样本外夏普比率约为0.40至0.45。相对于这一基准，AP 树平均将该指标提高约0.10，约高20%，相对基于异象的十分位组合则高约80%至100%。大约20至30个组合已能实现随机贴现因子的大部分实证表现，表明按10项特征排序形成的横截面存在大量重复和对同类信息的反复包装。")

#paper-image("Forest through the Trees（中文译稿）/assets/figure-14.png", "原刊图 14　AP 树和传统排序所张成的 SDF 的夏普比率，第 2493 页。", 87%)


= 五、量化投资组合的原文设计

== 估计基础组合并固定配置权重

#text("训练样本。前20年的数据用于估计组合特征，并针对不同调节参数确定选择。作者构造深度为4的 AP 树，估计叶节点和中间节点的平均收益及协方差，以带弹性网正则化的方式构建有效前沿。对不同程度的收缩，包括 LASSO、岭惩罚及目标预期收益，选择最优检验资产并构造由这些资产张成的随机贴现因子。三重排序与其他基准检验资产也采用相同程序，以便集中考察基础资产选择的影响。")

#text("验证样本。用10年的收益选择调节参数。利用验证数据评估训练样本中形成的组合前沿，选择使夏普比率最大的收缩程度。LASSO 惩罚将非零权重数量控制为目标组合数量 K，从而完成组合选择。随后固定入选组合及其在随机贴现因子中的权重。")

#text("测试样本。用最后23年的数据，对不同基础资产展开完全样本外的表现比较。")


== 固定选中节点并重新估计权重

#text("此前结果均假定随机贴现因子在基础资产集合上的投影固定。为研究权重的时间变化，作者固定依据训练和验证样本选出的组合，并用20年滚动窗口估计这些基础资产的最优稳健配置。")

#text("图13汇总了结果。首先，随机贴现因子权重的时间变化在三重排序和 AP 树两种方法中都具有实证意义。允许权重变化提高了稳健随机贴现因子的样本外表现，几乎所有横截面都能达到更高的夏普比率，差距具有统计和经济意义。其次，采用灵活权重的 AP 树在全部特征组合上均优于三重排序，包括固定权重时较难处理的短期反转横截面，即第30、4和11组。")

#paper-image("Forest through the Trees（中文译稿）/assets/figure-13.png", "原刊图 13　使用滚动窗口估计的 SDF 夏普比率，第 2489 页。", 84%)


= 六、稳健性与作者结论

== 限制小盘股暴露后的结果

#text("最后，作者利用 AP 树的灵活性直接研究小盘股的作用。表 III 的 A 面板去掉所有平均规模分位低于全市场40%分位的节点，限制形成含过多小盘股的组合。移除小盘股组合后，AP 树仍更难定价，也仍提供更多随机贴现因子信息。B 面板沿用 Kozak、Nagel 和 Santosh（2020）的做法，从市值超过市场总市值0.01%的流动性股票出发，在原文所述时点约对应美国最大的600只股票。这既剔除了微型股，也剔除了不少中小盘股。相对全样本，夏普比率和定价误差明显下降，但 AP 树与传统排序的定性差异仍在。例如，10个 AP 树组合所张成的随机贴现因子的样本外夏普比率几乎是三重排序的两倍。AP 树随机贴现因子的阿尔法在1%水平上仍显著，传统因子则往往能张成三重排序组合。")

#paper-image("Forest through the Trees（中文译稿）/assets/table-III.png", "原刊表 III　限制小盘股后的三特征横截面，第 2490 页。", 95%)


== 作者结论

#text("本文提出一种利用公司特征构建收益横截面的新方法，用于提取大量个股收益预测变量中的复杂信息。资产定价树给出少量纯多头组合。第一，这些组合反映多种个股特征，允许条件交互和非线性。第二，用作资产定价模型的检验资产时，它们更接近张成 SDF，也明显比传统横截面更难定价。第三，它们可用于构造在多项实证应用中样本外表现良好的 SDF。我们将基于特征的排序推广为决策树，以捕捉多种特征间复杂的交互，并选出一组携带最相关、非冗余信息的组合。所得结果既体现特征及其交互的重要性，也体现底层划分粒度的重要性。本文表明，传统横截面即使叠加数百个组合，也未能充分反映成分股票特征所含的信息，对预期收益的刻画往往较为粗略，甚至可能误导。本文方法具有灵活性，允许对构建过程施加额外限制或进行修改。")

#pagebreak()

= 附录　英文原文摘录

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

== 五、量化投资组合的原文设计

=== 估计基础组合并固定配置权重

#evidence("第 III.B 节，第 2472–2473 页；基准组合市值加权见同节第 2472 页", ("Training sample. We use the first 20 years of data to estimate portfolio characteristics and fix their selection for a range of tuning parameters values. We form AP-Trees of depth four and estimate average returns and covariances for both final and intermediate nodes that are then used to construct an efficient portfolio frontier with elastic net regularization. For different levels of shrinkage (lasso, ridge, and target expected return), we select optimal test assets and form the corresponding SDF spanned by them. The same procedure is applied to triple sorts and other benchmark test assets, allowing us to focus on the effect of using different basis assets.", "Validation sample. Ten years of returns are used to select tuning parameters. We track the performance of the portfolio frontier (formed in the training sample) based on validation data, and select optimal shrinkage to maximize its Sharpe ratio. A LASSO penalty is used to set the number of non-zero weights to the target number of portfolios, K, delivering portfolio selection. We then fix the chosen portfolios and their weights in the SDF.", "Testing sample. The last 23 years of data are used to compare the performance of different basis assets, achieved fully out-of-sample.",))

=== 固定选中节点并重新估计权重

#evidence("第 IV.F 节，第 2489–2491 页", ("All of our results thus far assume a constant projection of the SDF on the set of basis assets. To study time variation in these weights, we fix the portfolio selection based on the training and validating samples and estimate the optimal robust combination of the basis assets on a rolling window of 20 years.", "Figure 13 summarizes our findings. First, time variation in the SDF weights seems to be important empirically for both triple sorts and AP Trees. It definitely improves the out-of-sample performance of the robust SDF, as it allows us to achieve a higher SR with almost all of the cross-sections. The difference is large, both statistically and economically. Second, using AP Trees with flexible weights uniformly dominates triple sorts across the whole set of characteristics, including short-term reversal, which presented a challenge earlier (cross-sections 30, 4, and 11).",))

== 六、稳健性与作者结论

=== 限制小盘股暴露后的结果

#evidence("第 IV.E 节，第 2489–2490 页", ("Finally, the flexible nature of AP Trees allows us to directly investigate the role of small caps in the SDFs spanned by different test assets. Table III, Panel A, presents results after removing all nodes with an average size quantile below 40% of the market-wide distribution, thus implicitly not allowing for splits that lead to portfolios with too many small-cap stocks. We find that AP Tree portfolios are still harder to price and remain more informative about the SDF, even after removing portfolios consisting of small-cap stocks. Following Kozak, Nagel, and Santosh (2020), we also start with the universe of liquid stocks that have capitalization above 0.01% of the total market, which currently corresponds to roughly the 600 largest stocks in the United States (Panel B). This removes not only micro- but also many small- to medium-cap stocks. As expected, SRs and pricing errors become significantly lower than when using the whole data set, but the qualitative difference between AP Trees and conventional sorting remains. For example, the out-of-sample SR of the SDF spanned by 10 AP-Tree portfolios is almost double that of triple sorts. Furthermore, all AP Tree SDFs alphas remain significant even at the level of 1%, while triple sorts are routinely spanned by conventional factors.",))

=== 作者结论

#evidence("第 VI 节，第 2494–2495 页", ("We propose a novel way to build characteristic-based cross-sections of returns that captures the complex information of a large number of crosssectional stock return predictors. AP Trees deliver a small number of long-only portfolios that (i) reflect information in many stock-specific characteristics allowing for conditional interactions and nonlinearities, (ii) provide test assets for asset pricing models that are closer to spanning the SDF and are considerably harder to price than conventional cross-sections, and (iii) act as building blocks for the SDF that performs well out-of-sample in various empirical applications. Our approach generalizes the idea of characteristic-based sorting to decision trees to better capture complex interactions among many characteristics and selects a sparse set of portfolios with the most relevant and nonredundant information. As a result, it reflects the importance of both the type of characteristics (and their interactions) and the granularity of the underlying splits. We show that conventional cross-sections (including hundreds of portfolios stacked against each other) do not fully reflect the information contained in the characteristics of the underlying stocks and often present a rather crude, if not misguided, description of expected returns. Our approach is flexible and allows for many additional restrictions and modifications to the underlying procedure.",))

