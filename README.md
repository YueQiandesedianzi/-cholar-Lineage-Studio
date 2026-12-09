# ReviewGit（溯文） · 协作综述工作台

[![Tests](https://github.com/YueQiandesedianzi/-cholar-Lineage-Studio/actions/workflows/tests.yml/badge.svg)](https://github.com/YueQiandesedianzi/-cholar-Lineage-Studio/actions/workflows/tests.yml)
[![Pylint](https://github.com/YueQiandesedianzi/-cholar-Lineage-Studio/actions/workflows/pylint.yml/badge.svg)](https://github.com/YueQiandesedianzi/-cholar-Lineage-Studio/actions/workflows/pylint.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

**把综述里的论断连回 PDF 原句，并记录谁核验、何时合并、哪个版本采用了这条证据。**

[快速开始](#快速开始) · [架构与角色界面](#架构与角色界面) · [走一遍证据链](#走一遍证据链) · [完整工作台](#完整工作台) · [在 DSH 中打开](#在-dsh-中打开) · [数据与分发](#数据与分发) · [常见问题](#常见问题)

![合成演示的项目总览，选中拉伸强度后显示缺少的实验条件和已绑定原文](docs/assets/evidence-overview.webp)

## 快速开始

安装 Python 3.10 或更新版本。从源码开始时，克隆仓库并进入项目目录。已有仓库副本可以直接从安装依赖开始。

```bash
git clone https://github.com/YueQiandesedianzi/-cholar-Lineage-Studio.git
cd ./-cholar-Lineage-Studio
python -m pip install -r web/requirements.txt
python scripts/launch.py
```

终端显示 ReviewGit 已启动后，保持终端运行，再选择一个入口。首次启动会初始化本地 SQLite 并载入工作台的演示数据。

| 入口 | 用来做什么 |
| --- | --- |
| [证据链演示](http://127.0.0.1:5000/demo/#overview) | 用三篇合成报告体验逐项补证、审核合并和原文回查。 |
| [完整工作台](http://127.0.0.1:5000/) | 导入题录、管理证据卡片与综述章节、做分支审核并导出。 |

两个入口可在页面顶部切换。演示使用内置的合成 PDF，完整工作台通过题录和文本摘录管理文献。

## 架构与角色界面

浏览器和 DSH 从同一个本地服务进入项目。章节成员补齐证据后提交，审核人对照原文逐项核验，负责人合并并生成可回查的版本。下图是 3.2.1 合成演示的三个角色界面，点击可查看原图。

[![ReviewGit 架构与角色界面实拍，展示章节成员补证、审核人逐项核验和负责人确认合并](docs/assets/reviewgit-architecture-roles.svg)](docs/assets/reviewgit-architecture-roles.svg)

## 走一遍证据链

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
2. 在仓库根目录启动 ReviewGit，然后在 DSH 会话点击「打开 ReviewGit」。入口会检查本机服务，打开项目总览或复用已经打开的标签。
3. 如果服务已停止，按提示在仓库根目录执行启动命令，再点击「重新检查并打开」。已加载失败的原标签会重新打开。

ReviewGit 与 DSH 入口默认使用 `5000` 端口。如果该端口被占用，可运行 `python scripts/launch.py --port 8000`。浏览器改用 [8000 端口的演示入口](http://127.0.0.1:8000/demo/#overview)。使用 DSH 时，请在启动 DSH 的环境里把 `REVIEWGIT_DSH_PORT` 设为相同端口，随后重新启动 DSH 使设置生效。

## 完整工作台

从「文献」开始准备资料，做完「提取与核验」后把证据卡片挂到「综述框架」。需要多人分工或保留修订过程时，使用「协作与版本」。

| 页面 | 常用操作 |
| --- | --- |
| 文献 | 粘贴 BibTeX、RIS 或逐行输入 DOI，也可以手工录入题录和摘要。DOI 联网补全可选用 Crossref。 |
| 提取模板 | 按综述问题设置字段，例如研究对象、方法、条件和主要发现，再将常用模板设为生效。 |
| 提取与核验 | 选定文献和模板后运行本地规则提取，按章节或状态筛选证据卡片。确认逐字摘录能在来源文本中找到，再通过卡片并挂载到章节。 |
| 综述框架 | 整理章节树、查看相关卡片、导出 Markdown 证据稿、CSV 证据表或 JSON。Markdown 导出前会复查已核验摘录。 |
| 协作与版本 | 从主干创建分支、提交结构化变更并发起合并请求。审核人可加行内评论；冲突解决和审批完成后合并，并可创建标签保存快照。 |

协作向导会标出当前步骤和阻塞原因。例如审核后又产生新提交，新提交需重新审核。详细操作、回滚规则和 REST API 见参考文档。 [工作台参考](docs/workbench-reference.md) · [证据卡片规范](references/evidence-card-spec.md) · [协作流程](references/git-workflow.md)

## 数据与分发

公开演示的稿件、数值和 PDF 均由仓库内的合成示例生成，逐篇提取也在本机完成。完整工作台可按需开启 DOI 联网补全。演示角色用于流程切换，完整工作台填写的姓名用于审计记录。服务默认监听本机，适合可信本地环境。

| 需求 | 操作 |
| --- | --- |
| 找到工作数据 | 默认 SQLite 文件为 `web/reviewgit.db`。启动前可用 `REVIEWGIT_DB` 指定其他数据库，例如为试用另建一个文件。 |
| 备份或恢复 | 在「协作与版本 → 维护与诊断」下载数据库备份或选择备份文件恢复。恢复会整体替换当前数据库，可以先下载当前库留档。 |
| 打包源码和文档 | 执行 `python scripts/package.py`，生成 `dist/reviewgit-plugin.zip`。发布只收录清单中的代码和文档，运行数据、稿件和本机配置保存在运行环境中。 |

在 Windows PowerShell 中，可用以下命令打开独立的试用库。

```powershell
$env:REVIEWGIT_DB = ".\reviewgit-demo.sqlite3"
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

需要检查数据库状态时，在「协作与版本 → 维护与诊断」点击「运行自检」。页面会汇报数据库结构版本、数据计数和摘录校验结果。

## 开发验证

```bash
python -m unittest discover -s web/tests -v
```

测试覆盖逐项补证、单篇重试、审批和版本回查、核心协作 API 与真实 HTTP 启动。测试使用临时 SQLite，以便隔离已有项目数据。

项目采用 MIT 许可证，内置 PDF.js 查看器采用 Apache-2.0。 [MIT](LICENSE) · [PDF.js 许可证](web/evidence_demo/static/vendor/LICENSE)

## 致谢

感谢玻尔（Bohrium）为 ReviewGit 提供模型 Token 支持。
