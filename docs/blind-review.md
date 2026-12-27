# 论文标注操作手册

[回到 ReviewGit](../README.md) · [查看 30 篇的来源和定位](#样本目录)

**任务**　分别读 30 篇论文中的一个片段，标记这几句在原论文中的作用。每篇取 2 至 4 个连续句子。请通读前后文，再对指定句子作答。两位研究者独立完成，第三人负责解释分歧。盲标期间请勿打开试测结果和机器预标注文件。

![合成练习，左侧通读原文、划选术语，右侧标注当前句](assets/benchmark.png)

## 一人怎样完成一份

1. [启动 ReviewGit](../README.md#快速开始)，进入「维护工具 → 论文盲标与仲裁」。默认使用[本机标注页](http://127.0.0.1:5000/static/benchmark/index.html)。先练习选句和划词，练习不计分。
2. 选择「开始或继续盲标」，输入自己的代号。建议两人分别使用独立浏览器配置。关闭页面后用同一浏览器、端口和代号继续。署名没有身份认证功能。
3. ReviewGit 按 DOI 在当前项目已选用的本机论文中定位段落。未匹配时，先用 Zotero 选用对应版本后点「重读本机文献」，也可点「打开出版页」，找到指定段落，将包含原句的片段粘入匹配框。粘贴内容只用于本页核对。去除空白后文字和标点仍须一致，换行断词、脚注和 PDF 乱码都可能阻止匹配。若版本不同，请记录样本编号以便复查，切勿自行补句。
4. 点击句首编号，为每句标注功能、归属和句式。从第二句起再标与上一句的关系。最后选出能直接回答阅读问题的句子，划选 1 至 3 个术语。可跳到下一篇再回来，完整度随填写进度更新。
5. 全部完成后点「导出标注」。导出只有署名、版本、标签、术语位置和可选的仲裁理由。请勿在理由中粘贴原文或个人信息。导出文件由研究者自行交给仲裁人，应用不自动同步。浏览器暂存独立于 SQLite 备份，清理浏览器会丢失未导出的进度。

## 判断方法

| 项目 | 标法 |
| --- | --- |
| 句子功能 | 可多选。背景交代已知情况，定义明确所指，问题指出缺口，目的说明要解决什么，方法交代怎么做，结果报告观察，解释提出原因，比较说明异同，评价判断价值，限定说明边界，总结综合前文，过渡组织行文。只标句中实际承担的功能。无法判断时单选「待核对」。 |
| 表述归属 | 本篇作者报告自己做了什么，选「本文陈述」。有明确的外部出处，选「文献转述」。归纳多篇选「多篇综合」。作者评价或推断选「作者判断」。同句既转述又下判断，选「转述与判断」。指引章节选「行文组织」。缺少依据时选「待核对」。 |
| 句式结构 | 单主干可带多个宾语。含条件、让步、宾语从句或关系从句等从属结构的选主从复句。两个独立主句并列选并列分句，两者兼有选混合复句。断行或省略使结构难辨时选分句待核对。 |
| 相邻关系 | 从前句指向后句，选主要关系。新增同级事实是并列补充，进一步强化为递进，给出依据后的判断为推断。描述原因产生结果才选因果表述。若需要前一段或只看到句内联系，可选待核对。 |
| 阅读问题 | 只标本段能直接回答的项，可多选或留空。提及某个字段名不代表给出了答案。研究、叙述综述、系统综述分别使用相应的四、四、五个问题。 |
| 术语 | 优先选承载研究对象、关键方法、指标的完整名称。遇到多个同样重要的词，优先明确给出定义者，再按首次出现顺序选取。保留原词形，不把缩写和展开式视作同一字符串。每个词形只记第一次完整出现的位置。 |

## 两份怎样仲裁

第三人打开「切换任务」或「开始或继续盲标」，选择「合并两份盲标并仲裁」，用不同的代号，按固定顺序打开两份完整文件。逐句查看两人意见。可以从其中一份开始填写整篇，或自己重标。有分歧或推翻一致意见时，说明依据，再导出第三份文件。若原始文件变化，应重新核对。软件只验证代号、文件及版本，独立性须由组织者保障。

## 样本目录

R、N、S 分别指原始研究、叙述性综述和系统综述。C、E 指中文和英文。点题名查看出版社原文，完整作者、图表转载条件和许可声明以出版页为准。清单仅列第一作者，选用作者撰写的正文，未取第三方图片。下列条目的正文许可均标为 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。项目只保存书目信息、定位线索、去空白文本的摘要值和标注，不附整段原文。

| 编号 | 论文和来源 | 选段位置 |
| --- | --- | --- |
| RC1 | [1956~2013年汉江流域降雨和气温变化特性分析](https://pdf.hanspub.org/jwrr20150400000_78946572.pdf) · 李雨 et al. | p.348，3.1 特性分析，第3段 |
| RC2 | [MFT成核剂对聚氨酯硬泡泡孔结构及物理性能的影响](https://pdf.hanspub.org/ojns20230100000_98068930.pdf) · 李彬 | p.55，1 引言，末段 |
| RC3 | [箍筋约束锈蚀光圆钢筋与混凝土黏结性能试验研究](https://pdf.hanspub.org/hjce20221100000_84154146.pdf) · 郑文奎 et al. | p.1166，3.1 黏结–滑移曲线，图3下第1段前3句 |
| RC4 | [YOLO-GW：更轻量更精确的YOLOv7模型](https://pdf.hanspub.org/csa20241412_61543410.pdf) · 祝发 et al. | p.49，4.2 实验环境，第2段 |
| RC5 | [光伏运维中融合KAN Transformer的TCN深度学习模型及故障检测](https://pdf.hanspub.org/airr2024134_252610497.pdf) · 马寅 et al. | p.949，1 引言，本页第3段 |
| RE1 | [Satellite image fusion to detect changing surface permeability and emerging urban heat islands in a fast-growing city](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0208949) · Rajchandar Padmanaban et al. | 3.5 Accuracy assessment，从 75 Random pixels 开始的4句 |
| RE2 | [Analysing human mobility patterns of hiking activities through complex network theory](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0177712) · Isaac Lera et al. | Conclusions and future work，从 One limitation 开始的前3句 |
| RE3 | [Multivariate wind power curve modeling using multivariate adaptive regression splines and regression trees](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0290316) · Khurram Mushtaq et al. | Data sets and experimental design / Data description，最前4句 |
| RE4 | [The relative age effect is widespread among European adult professional soccer players but does not affect their market value](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0283390) · Eduard Bezuglov et al. | Discussion，首3句 |
| RE5 | [Walk and listen: A multidimensional study on the soundscape of a University District](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0343065) · Ilaria Grecchi et al. | Materials and methods / Acoustic and psychoacoustics data analysis，开头第4、5句 |
| NC1 | [交通流车速分布研究综述](https://pdf.hanspub.org/ojtt20200600000_90279774.pdf) · 张丽岩 et al. | p.457，3.2 车速分布描述方式，开头两句 |
| NC2 | [基于遥感影像的土地利用/覆盖变化分类方法研究综述](https://pdf.hanspub.org/ag20200600000_38868405.pdf) · 谢天 et al. | p.505，4.3 模糊数学法，第 2–3 句 |
| NC3 | [共情与亲社会行为的关系：研究综述](https://pdf.hanspub.org/ap_1136964.pdf) · 张新华 | p.5，4.3 青少年发展中的纵向关联，第 2 段开头两句 |
| NC4 | [水性聚氨酯改性及应用进展](https://pdf.hanspub.org/hjcet2024143_61550856.pdf) · 张建宏 | p.206，3.3 环氧树脂改性，文献 [33] 所在段开头两句 |
| NC5 | [智能响应油水分离材料的研究进展](https://pdf.hanspub.org/japc20230400000_27476232.pdf) · 苏建民 et al. | p.346，4 结论与展望，展望未来段第 3–4 句 |
| NE1 | [A Photovoltaic Technology Review: History, Fundamentals and Applications](https://www.mdpi.com/1996-1073/15/5/1823) · Ricardo A. Marques Lameirinhas et al. | §7 Cell Degradation，讨论 discoloration 一段末两句 |
| NE2 | [A Review of Traffic Flow Prediction Methods in Intelligent Transportation System Construction](https://www.mdpi.com/2076-3417/15/7/3866) · Runpeng Liu et al. | §3.2 Specific Methods，第 (3) 项讨论状态空间模型的第 2–3 句 |
| NE3 | [Properties and Applications of Self-Healing Polymeric Materials: A Review](https://www.mdpi.com/2073-4360/15/22/4408) · Kiwon Choi et al. | §3.1.2 Disulfide Reactions，Tran 等 [48] 所在段末两句 |
| NE4 | [A Review on Active Heat Transfer Enhancement Techniques within Latent Heat Thermal Energy Storage Systems](https://www.mdpi.com/1996-1073/16/10/4165) · Kyle Shank et al. | §2.1 System Rotation，Table 1 前建议段的末两句 |
| NE5 | [Photovoltaic Cell Generations and Current Research Directions for Their Development](https://www.mdpi.com/1996-1944/15/16/5542) · Justyna Pastuszak et al. | §1 Introduction 末两句，紧接 §2 之前 |
| SC1 | [PBL教学法在心理学及相关课程中的应用——基于Meta分析](https://pdf.hanspub.org/ass20160300000_84390140.pdf) · 郑敏晓 et al. | p.483，3.1 文献的基本情况，第1段第1至2句 |
| SC2 | [社会排斥与亲社会行为的关系：来自中国样本的元分析证据](https://pdf.hanspub.org/ass2024139_962397678.pdf) · 陈俊凯 | p.741，2.6 发表偏倚控制与检验，第1段第1至4句 |
| SC3 | [有氧运动对原发性开角型青光眼患者眼内压的短期影响：一项Meta分析](https://pdf.hanspub.org/acm2025154_3718103572.pdf) · 安新哲 et al. | p.3003，2.5 统计分析，第2段第1至2句 |
| SC4 | [体育活动对青少年儿童性别社会化的Meta分析](https://pdf.hanspub.org/AP20230600000_32443166.pdf) · 尤福琳 et al. | p.2437，2.2 纳入与排除标准，第1段第1至4句 |
| SC5 | [情绪教学代理对多媒体学习的影响：一项元分析研究](https://pdf.hanspub.org/ap2025155_111135669.pdf) · 宋迎吉 et al. | p.83，2.4 发表偏倚，第1段第1至4句 |
| SE1 | [Remote sensing of savanna woody species diversity: A systematic review of data types and assessment methods](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0278529) · Emmanuel Fundisi et al. | p.3，2. Literature survey method and structure of the review，第1段末三句 |
| SE2 | [Prioritizing tasks in software development: A systematic literature review](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0283838) · Yegor Bugayenko et al. | p.6，Literature search process，关键词检索命中过多处起四句 |
| SE3 | [Effects of modelling studies on controlled drainage in agricultural land on reduction of outflow and nitrate losses–a meta-analysis](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0267736) · Barbara Kęsicka et al. | p.4，Materials and methods → Data synthesis and analysis，从敏感性分析起四句 |
| SE4 | [School-based high-intensity interval training programs in children and adolescents: A systematic review and meta-analysis](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0266427) · Stephanie L. Duncombe et al. | p.12，Results → Risk of bias and certainty of evidence，开头四句 |
| SE5 | [The use of virtual reality in studying prejudice and its reduction: A systematic review](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0270748) · Matilde Tassinari et al. | pp.6–8，3.2. Inclusion and exclusion criteria，排除定性研究和观点文章起三句（第7页为图） |
