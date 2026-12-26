# 溯文 ReviewGit｜从 Zotero 读论文，按段落一起写综述

[![Tests](https://github.com/YueQiandesedianzi/-cholar-Lineage-Studio/actions/workflows/tests.yml/badge.svg)](https://github.com/YueQiandesedianzi/-cholar-Lineage-Studio/actions/workflows/tests.yml)
[![Pylint](https://github.com/YueQiandesedianzi/-cholar-Lineage-Studio/actions/workflows/pylint.yml/badge.svg)](https://github.com/YueQiandesedianzi/-cholar-Lineage-Studio/actions/workflows/pylint.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

**溯文帮助课题组把分头写的章节合成一份可核对的综述。** 在本机 Zotero 选论文，对照原文和图注核验 IMRaD 分析。把不同论文的发现组织成一段观点，在全文旁写作、评论和审核。

[快速开始](#快速开始) · [Zotero、IMRaD 和 DSH 设置](docs/zotero-imrad.md) · [两台电脑协作](docs/team-sync.md) · [项目整体介绍](docs/product.md) · [开源案例库](references/README.md) · [横向比较](references/comparison.md) · [数据保护与升级](docs/data-safety.md) · [接口与开发](docs/workbench-reference.md)

[![选择段落，区分作者观点、两篇研究的转述和评价](docs/assets/imrad-outline.png)](docs/zotero-imrad.md)

*浏览器实拍，使用合成论文和模拟服务。* [从 Zotero 选文](docs/assets/imrad-library.png) · [并排核验](docs/assets/imrad-reader.png) · [查看 PDF 原图](docs/assets/imrad-figure.png) · [按段落查分工](docs/assets/imrad-versions.png)

## 一句话怎样进入团队稿

作者写下“处理组的拉伸强度为 8.4 MPa，对照组为 6.0 MPa”。审核人回查报告，发现这组数字是在 23 °C 下测得的，便留下“请补测试温度”的意见。作者补上条件，再次送审。审核通过并合入后，导出的 Markdown 同时保留这句话、证据编号和摘录。

这组数值仅用于演示。是否缺少实验条件由审核人判断。实际工作台可以在本机打开 Zotero 托管的 PDF。独立的模拟练习不会改变工作项目。

| 我现在要做什么 | 入口 | 完成后得到什么 |
| --- | --- | --- |
| 接着上一次的工作 | 项目首页 | 一项下一步操作、个人草稿和项目进度 |
| 写一句有依据的结论 | 全文写作 | 带证据编号的草稿，送审后生成审稿单 |
| 按固定模板阅读 | 文献库 → IMRaD 模板 → 原文核验 | 高亮原句、可修改的分析、图注、建议和人工确认 |
| 把多篇文章串成段落 | 写作大纲 | 章和小节下的开篇、论证段、小结及对应引用 |
| 核对这一版是否可以采用 | 审核 | 带理由的退回或批准，合入后生成新主干版本 |
| 留意见，暂不做决定 | 审核 → 讨论 | 与这一版送审稿绑定的评论 |
| 查谁在何时改了什么 | 全文写作 → 记录、贡献 | 分章时间线、增删对比和按作者统计的改动量 |
| 取回会上讨论的那一版 | 协作与版本 | 指定版本正文、当前证据表或数据库备份 |
| 两台电脑各写一章 | 团队同步 | 创建或加入私有项目，互审合稿并取回同一版 |

## 两台电脑怎样拿到同一份稿件

1. 负责人在云效 Codeup 或 Gitee 准备私有仓库，邀请同伴并授予读写权限。在溯文打开「团队同步 → 创建团队」。默认创建空白项目，也可以预览并选择本机已核对的内容。
2. 同伴点「加入团队」，粘贴同一 HTTPS 地址。每人用自己的仓库账号、凭据和不同署名。两台电脑各有一份本机资料库，日常操作无需安装或学习 Git。
3. 各写一章，插入出处后提交审核。同伴点「同步更新」取回审稿单，可评论、退回或通过。确认合入后，两边同步并在「协作与版本」下载同一版本。

[查看双人试写、断网重试和冲突处理](docs/team-sync.md) · [团队连接](docs/assets/team-sync.png) · [对照原句审核](docs/assets/workspace-review.png) · [合入两章后的正文](docs/assets/team-version.png)

## 快速开始

使用 Python 3.10 或更新版本。可直接下载并解压源码 ZIP，在该目录打开终端，从第三行开始。**第一次升级已有项目，请先[备份并在副本上验证](docs/data-safety.md)**。新版本会把旧库升级至 v2。

```bash
git clone https://github.com/YueQiandesedianzi/-cholar-Lineage-Studio.git
cd ./-cholar-Lineage-Studio
python -m pip install -r web/requirements.txt
python scripts/launch.py
```

团队请一起升级到同一版本。旧客户端可能无法正确还原小节和段落计划。

保持终端运行，打开[本地写作台](http://127.0.0.1:5000/)。默认路径不存在时会载入聚酰亚胺示例。要写自己的综述，请为它单独选择新路径。以下命令适用于 Bash，已有路径会打开原项目。

```bash
REVIEWGIT_DB=./web/my-review.sqlite3 python scripts/launch.py --empty --port 5001
```

要使用本机文献，打开 Zotero 桌面版，在「设置 → 高级」允许本机应用与 Zotero 通信。在「文献库」选择论文。分析服务可选，详见[只读接入、核验和 DSH 配置](docs/zotero-imrad.md)。

在 [5001 端口](http://127.0.0.1:5001/) 设置项目名称和署名。「--empty」仍保留基础目录和通用模板。演示初始化参数 `--seed` 遇到现有文件会停止。

| 第一次想体验的内容 | 入口与操作 |
| --- | --- |
| 一次真实写作交接 | [项目首页](http://127.0.0.1:5000/) → 署名 → 在示例库打开引言 → 写正文 → 插入出处 → 提交审核。换用另一位署名，在审核页核对原文、退回或批准。 |
| 示例 PDF 中找不到某项条件怎么办 | [试用合成示例](http://127.0.0.1:5000/demo/#overview) → 打开拉伸强度待办，在表格中补上测试温度。 |
| 批量入库、冲突处理和恢复 | [维护工具](http://127.0.0.1:5000/classic) 保留原有五个工具页，顶部可以返回写作台。 |

**运行边界**　每个本机库可连接一个团队。团队模式异步交接，草稿仍在当前浏览器，论文全文保留在本机。仓库控制读写权限，溯文的署名和审批规则适合可信团队，未提供服务端角色授权或实时共编。仅在本机运行，请勿用同步盘同时读写 SQLite。已通过本机双实例与临时 Git 服务模拟，真实 Codeup、Gitee 的账号和网络联调仍待验证。

## 快速查阅开源案例

| 设计问题 | 案例 | 代码阅读方向 |
| --- | --- | --- |
| 写完后交给谁 | [Decap CMS](references/workflow/decap-cms/README.md) | 内容工作流、状态卡片与异步发布 |
| 如何回到原句 | [Zotero Reader](references/evidence/zotero-reader/README.md) | 批注选择及侧栏定位 |
| 怎样减少误核 | [ASReview LAB](references/evidence/asreview/README.md) | 逐条决策及修改判断 |
| 退回后怎样复审 | [Fidus Writer](references/workflow/fidus-writer/README.md) | 接受或拒绝指定修订 |

[浏览完整索引](references/README.md) · [比较四种交互](references/comparison.md) · [离线案例图册](references/index.html) · [来源清单](references/catalog.json)

## 合成 PDF 示例

浏览器和 DSH 从同一个本地服务进入项目。章节成员补齐证据后提交，审核人对照原文逐项核验，负责人合并并生成可回查的版本。下图是 3.2.1 合成演示的三个角色界面，点击可查看原图。

[![ReviewGit 架构与角色界面实拍，展示章节成员补证、审核人逐项核验和负责人确认合并](docs/assets/reviewgit-architecture-roles.svg)](docs/assets/reviewgit-architecture-roles.svg)

![合成示例中的补证任务](docs/assets/evidence-overview.webp)

### 走一遍证据链

3.2.1 示例有三条论断，分别对应拉伸强度、强度保持率和转变温度。以「拉伸强度」为例，在页面右上角选择「章节成员」，然后从「我的工作」打开相应的补证待办。项目总览会展开对应论断，显示证据缺项和下一步操作。

### 提取和绑定

1. 点击「提取合成报告」。合成报告 B 的首次提取会模拟失败，其他报告的结果会保留。到「逐篇提取」点击「仅重试此篇」，确认完成数从 2 篇变为 3 篇。
2. 展开「候选证据」。同一 PDF、同一页、同一张表内重叠的摘录合为一组。展开后可查看每条摘录支持的核验项，再点击「确认绑定」。
3. 在拉伸强度中，先绑定列出处理组 `8.4 MPa` 和对照组 `6.0 MPa` 的摘录。此时还缺测试条件，继续绑定包含 `Test temperature: 23 C` 的摘录。其他两条论断也按数值、比较组和实验条件补证。
4. 点击「打开并高亮原文」，确认示例 PDF 第 2 页的相关表格行被高亮。关闭 PDF 后仍可查看刚才的论断和候选。

<details>
<summary>查看 PDF 原文高亮</summary>

![示例 PDF 第 2 页，处理组和对照组的两行原文以黄色高亮](docs/assets/evidence-pdf.webp)

</details>

### 审核、合并和回查

| 演示角色 | 操作 |
| --- | --- |
| 章节成员 | 点击「提交整批审核」。被退回后，按缺项补证，再点击「补证后重新提交」。 |
| 审核人 | 打开「逐项核验」，看原文后点「核验此项」。缺证时可记录意见并整批退回。全部核验项通过后，点击「通过整批审核」。 |
| 负责人 | 切换为「负责人」，点击「确认合并」，生成可回查的版本。 |

想体验版本差异，可以在合并 v1 后切回章节成员，点击「开始下一轮修订」，给拉伸强度再绑定包含 `Cure duration: 24 h` 的候选。重新提交、审核和合并后，在「查看版本」选择 v2，展开「与 v1 对比」。界面会列出新增或移除的证据绑定，可从变更直接打开 PDF。

## 在 DSH 中打开

1. 打开 DeepSeek Harness，在「插件」页添加并启用此仓库中的 [`dsh-plugin/`](dsh-plugin) 本地包。
2. 在仓库根目录启动 ReviewGit，然后在 DSH 会话点击「打开 ReviewGit」。入口会检查本机服务，打开「项目首页」或复用已经打开的标签。
3. 如果服务已停止，按提示在仓库根目录执行启动命令，再点击「重新检查并打开」。已加载失败的原标签会重新打开。

ReviewGit 与 DSH 入口默认使用 `5000` 端口。如果该端口被占用，可运行 `python scripts/launch.py --port 8000`。浏览器改用 [8000 端口的写作台](http://127.0.0.1:8000/)。使用 DSH 时，请在启动 DSH 的环境里把 `REVIEWGIT_DSH_PORT` 设为相同端口，随后重新启动 DSH 使设置生效。

插件也可在本机提供按原句调用模型的接口。按[配置说明](docs/zotero-imrad.md#四选择是否配置-dsh)设置提供方、模型和本机连接密钥。默认不开启模型请求。

## 维护工具

旧项目的批量导入、自定义模板、冲突处理和恢复保留在[维护工具](http://127.0.0.1:5000/classic)。日常写作使用工作台的「文献库」和「写作大纲」。

| 页面 | 常用操作 |
| --- | --- |
| 文献 | 粘贴 BibTeX、RIS 或逐行输入 DOI，也可以手工录入题录和摘要。DOI 联网补全可选用 Crossref。 |
| 提取模板 | 按综述问题设置字段，例如研究对象、方法、条件和主要发现，再将常用模板设为生效。 |
| 提取与核验 | 选定文献和模板后运行本地规则提取，按章节或状态筛选证据卡片。确认逐字摘录能在来源文本中找到，再通过卡片并挂载到章节。 |
| 综述框架 | 整理章节树、查看相关卡片、导出 Markdown 证据稿、CSV 证据表或 JSON。Markdown 导出前会复查已核验摘录。 |
| 协作与版本 | 从主干创建分支、提交结构化变更并发起合并请求。审核人可加行内评论；冲突解决和审批完成后合并，并可创建标签保存快照。 |

协作向导会标出当前步骤和阻塞原因。例如审核后又产生新提交，新提交需重新审核。详细操作、回滚规则和 REST API 见参考文档。 [工作台参考](docs/workbench-reference.md) · [证据卡片规范](references/evidence-card-spec.md) · [协作流程](references/git-workflow.md)

## 数据与分发

公开演示的稿件、数值和 PDF 均由仓库内的合成示例生成，逐篇提取也在本机完成。写作台可按需开启 DOI 联网补全。演示角色用于流程切换，写作台填写的姓名用于审计记录。服务默认监听本机，适合可信本地环境。

| 需求 | 操作 |
| --- | --- |
| 找到工作数据 | 默认 SQLite 文件为 `web/reviewgit.db`。启动前可用 `REVIEWGIT_DB` 指定其他数据库，例如为试用另建一个文件。 |
| 备份或恢复 | 在「协作与版本 → 维护与诊断」下载数据库备份或选择备份文件恢复。恢复会整体替换当前数据库，可以先下载当前库留档。 |
| 打包源码和文档 | 执行 `python scripts/package.py`，生成 `dist/reviewgit-plugin.zip`。发布只收录清单中的代码和文档，运行数据、稿件和本机配置保存在运行环境中。 |

在 Windows PowerShell 中，可用以下命令打开独立的试用库。

```powershell
$env:REVIEWGIT_DB = ".\web\reviewgit-demo.sqlite3"
python scripts/launch.py
```

[打包说明](docs/workbench-reference.md#打包与分发)

## 常见问题

| 现象 | 检查方式 |
| --- | --- |
| 浏览器无法打开 | 确认启动终端仍在运行，并使用它显示的端口。若终端提示缺少 Flask，先执行 `python -m pip install -r web/requirements.txt`。 |
| DSH 提示服务已停止或端口异常 | 在仓库目录启动服务，确认 DSH 使用同一端口，再点击「重新检查并打开」。 |
| 「通过整批审核」不可用 | 回看三条论断各自的「逐项核验」，补齐所有缺证项，并以审核人身份逐条确认。 |
| 想重新体验一份干净的演示 | 用 `REVIEWGIT_DB` 指向一个新的数据库文件，再启动。现有试用进度可从原数据库继续查看。 |

[数据保护与旧库升级指南](docs/data-safety.md) 给出了工作数据与历史不一致时的比对方法。

需要检查数据库状态时，在「协作与版本 → 维护与诊断」点击「运行自检」。页面会汇报数据库结构版本、数据计数和摘录校验结果。

## 开发验证

```bash
python -m unittest discover -s web/tests -v
python scripts/package.py
```

界面回归测试需要 Node.js 22 或更新版本和 jsdom，仅测试时安装。测试使用临时库和独立端口，覆盖正文插入出处、恢复浏览器草稿、送审响应丢失、重试、退回、复审、合入及导出。

```bash
npm install --no-save --package-lock=false jsdom@26.1.0
node --test web/tests/workbench.test.cjs dsh-plugin/analysis.test.mjs
```

项目采用 MIT 许可证，内置 PDF.js 查看器采用 Apache-2.0。 [MIT](LICENSE) · [PDF.js 许可证](web/evidence_demo/static/vendor/LICENSE)

## 致谢

感谢玻尔（Bohrium）为 ReviewGit 提供模型 Token 支持。
