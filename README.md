# ReviewGit

[![Tests](https://github.com/YueQiandesedianzi/-cholar-Lineage-Studio/actions/workflows/tests.yml/badge.svg)](https://github.com/YueQiandesedianzi/-cholar-Lineage-Studio/actions/workflows/tests.yml)
[![Pylint](https://github.com/YueQiandesedianzi/-cholar-Lineage-Studio/actions/workflows/pylint.yml/badge.svg)](https://github.com/YueQiandesedianzi/-cholar-Lineage-Studio/actions/workflows/pylint.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

**ReviewGit 是一款面向科研团队的综述协作写作工具。** 连接本机 Zotero 核验原文，在项目树中分章改稿、比较版本、审核合稿。

点正文中的一句话，就能看到谁改过、改了什么。想换一种写法，可以另开窗口试写，保留原来的阅读位置。

[快速开始](#快速开始) · [用项目树改一句话](#用项目树改一句话) · [功能截图](#功能截图) · [用自己的文献写作](#用自己的文献写作) · [两台电脑协作](docs/team-sync.md) · [升级与备份](docs/data-safety.md)

![项目树与全文。左侧展开结果章节的第二段，右侧选中第三句，显示两位作者的修改](docs/assets/project-tree.png)

图中两篇示例论文分别报告了 82% 和 58% 的强度恢复率。前者测首次修复，后者测第三次修复。两位作者都想改掉「甲组薄膜的修复性能更好」这句结论。点「横向比较」，就能对照他们的写法。

## 快速开始

准备 Python 3.10 或更高版本。[下载源码 ZIP](https://github.com/YueQiandesedianzi/-cholar-Lineage-Studio/archive/refs/heads/main.zip) 并解压，在能同时看到 `scripts` 和 `web` 的目录中打开终端。已有项目请先[备份并在副本上升级](docs/data-safety.md)。

```bash
python -m pip install -r web/requirements.txt
python scripts/launch.py
```

保持终端运行，打开[本机写作台](http://127.0.0.1:5000/)。默认数据库 `web/reviewgit.db` 不存在时，ReviewGit 会用聚酰亚胺文献摘要创建示例项目。试写无需连接 Zotero、模型或团队仓库。

1. 点「设置署名」，在项目树展开「引言」。空白章节点「＋ 在这里起草」，已有正文可以直接选句。
2. 在独立窗口试写一段，点「转到全文写作」。将光标放到句末，点「查看出处」，核对原句后「在光标处插入出处」，再「提交审核」。
3. 在示例项目换一个署名进入「审核」，对照原句和正文，勾选三项审核条件。点「审核通过」，再点「确认合入团队稿」，就能在「协作与版本」导出正文。

## 用项目树改一句话

**从原文出发。** 按章、小节和段落浏览全文。点一句话，或点「选整段」，再点「新窗口修改」。同一处可以开几份独立草稿。浏览器拦截弹窗时会在当前页打开。只想通读时点「专注阅读」。

**手写或请 AI 帮忙。** 左边保留原文和上下文，右边可以按模板生成建议，也可以连续追问。没有配置 [DSH](#在-dsh-中打开) 也能手写、保存想法和比较改稿。下图用合成论文和固定模型回复演示操作。

<details>
<summary>按模板写 · 选两篇论文，对照原文后采纳或撤销</summary>

从「收紧结论、转述研究、比较研究、作者评价、段落衔接」中选一个任务。「比较研究」需勾选至少两篇不同论文的已核验原句。可以补充自己的要求，例如只改最后一句。

![选择比较研究模板、两条已核验原句和写作要求](docs/assets/tree-editor.png)

先看「对照修改」，采纳后只更新个人草稿。仍可撤销，或另存为新方案。

![对照当前草稿和修改建议，决定是否采纳](docs/assets/tree-rewrite.png)

</details>

<details>
<summary>连续对话 · 追问判断依据，从回答中挑一句改稿</summary>

先问「两个恢复率可以直接比较吗？」，再要求「压缩成一句话」。点回答下的「作为修改建议」预览差异。还没准备好发给模型时，可以点「只记想法」。

![右侧连续讨论，左侧保持原句和上下文](docs/assets/tree-chat.png)

</details>

**从树上找回讨论。** 草稿、修改说明、提问和回答随当前修改自动归到原位置。展开作者记录可以查看时间、修改前后和讨论。要接着改，打开原草稿或从某一版另起一份。用「只看改动」快速查找有记录的章节。

<details>
<summary>展开一次修改 · 看原文、改动和对话记录</summary>

![从项目树展开修改，回看模板请求和多轮对话](docs/assets/tree-thread.png)

</details>

**比较后送审。** 同一版本、同一处原文有两份写法时，点「横向比较」。选好后转到「全文写作」检查上下文和出处，明确提交审核。原文更新时，旧草稿会保留，需回到新原文重新核对。两扇窗口改到同一份草稿时，可把冲突的内容另存一份。

![两位作者对同一句话的修改并排展示，顶部保留共同原文](docs/assets/tree-compare.png)

<details>
<summary>窄屏查看 · 选句与查看记录</summary>

![手机宽度下的项目树正文和选句操作](docs/assets/tree-mobile.png)

</details>

## 功能截图

按写作顺序展开各组截图。示例使用合成论文和模拟协作记录。

<details>
<summary>准备材料 · 项目首页、文献库、阅读模板、原文核验</summary>

**项目首页**　查看协作进度和下一步任务。

![项目首页](docs/assets/workspace-home.png)

**文献库**　从本机 Zotero 选论文。

![文献库](docs/assets/imrad-library.png)

**阅读模板**　按文章类型选择阅读问题。

![阅读模板](docs/assets/reading-modes.png)

**原文核验**　将分析和原句并排核对，逐项确认。

![原文核验](docs/assets/imrad-reader.png)

</details>

<details>
<summary>组织正文 · 写作大纲、全文写作、审核</summary>

**写作大纲**　安排章节、论证段和小结。

![写作大纲](docs/assets/imrad-outline.png)

**全文写作**　结合上下文编辑段落、插入出处。

![全文写作](docs/assets/workspace-write.png)

**审核**　对照原句、改稿和引用，评论或批准。

![审核](docs/assets/workspace-review.png)

</details>

<details>
<summary>一起交稿 · 协作与版本、团队同步</summary>

**协作与版本**　查看成员分工和修订记录。

![协作与版本](docs/assets/imrad-versions.png)

**团队同步**　从另一台电脑取回共享的送审稿与审核记录。

![团队同步](docs/assets/team-sync.png)

</details>

## 用自己的文献写作

另选一个新的数据库路径，启动后打开 [5001 端口的写作台](http://127.0.0.1:5001/)。`--empty` 让新项目保留基础目录和模板，跳过示例文献。以后用同一路径打开已有项目，内容会保留。

**macOS / Linux**

```bash
REVIEWGIT_DB=./web/my-review.sqlite3 python scripts/launch.py --empty --port 5001
```

**Windows PowerShell**

```powershell
$env:REVIEWGIT_DB = ".\web\my-review.sqlite3"
python scripts/launch.py --empty --port 5001
```

| 在哪里 | 做什么 |
| --- | --- |
| 文献库 | 打开 Zotero 桌面版，在「设置 → 高级」允许本机应用通信。回到 ReviewGit，选中个人库论文，点「选用并核验」。有 PDF 索引时读取索引文字，缺少索引时尝试摘要。 |
| 原文核验 | 为原始研究、叙述性综述或系统综述选择阅读问题，另查原图与图注。在原句旁写转述或修改 DSH 的建议，勾选后点「确认本项」。 |
| 写作大纲 | 在章和小节下安排开篇、论证段与小结。先写观点，再列出各篇文献的发现，最后写评价和衔接。 |
| 全文写作与审核 | 选段修改，提交给另一位成员。对方可评论、退回或批准。合入后，从「协作与版本」导出带引用的 Markdown。 |

写作时选中一个词，点「查术语」查看本机文献中的用法。点「逐句检查」核对句子作用、句式和上下文，试着略去一句，看看是否丢了条件或出处。两项检查都可离线运行，提示由作者判断。

[查看阅读模板、术语库和逐句检查](docs/reading-and-language.md) · [图解从一篇论文到一个段落](docs/zotero-imrad.md) · [独立的合成 PDF 练习](docs/workbench-reference.md#合成-pdf-示例)

要检验这些提示是否可靠，可以在「维护工具 → 论文盲标与仲裁」独立标注真实论文。[标注手册与 30 篇原文目录](docs/blind-review.md) · [首轮试测结果（盲标完成后再看）](docs/reading-pilot.md)

## 两台电脑如何合稿

负责人在云效 Codeup 或 Gitee 建私有仓库并邀请同伴。在「团队同步」中，一人创建团队，另一人用同一 HTTPS 地址和自己的账号加入。两人用同一版 ReviewGit，各写一章，点「同步更新」取回对方的送审稿，互审后合入。日常操作无需使用 Git 命令。

- **项目树的个人修改和对话**按项目、署名保存在本机 `<主库路径>.tree.sqlite3`，不进入团队仓库或主库下载备份。换电脑前请[另行备份](docs/data-safety.md)。署名仅用于区分记录，不能防止同机其他用户查看。
- **全文写作的草稿**保存在当前浏览器。换设备、端口或清理浏览器前，请先下载草稿。转入全文写作时只带正文和引用，个人说明和对话留在本机。
- **团队共享**包括主动共享的原句、保存的段落计划、送审稿和审核记录。Zotero 原库、PDF 和 SQLite 文件留在本机。请勿用同步盘共同读写数据库。
- **适用范围**为可信团队异步交稿。仓库管理访问权限，ReviewGit 只在本机运行。双人流程已用本机双实例模拟，真实平台的账号与网络仍需联调。

[双人试写、断网重试和冲突处理](docs/team-sync.md) · [查修订时间线](docs/assets/workspace-history.png) · [查改动量](docs/assets/workspace-ranking.png)

## 在 DSH 中打开

可选用 DeepSeek Harness。在插件页启用本仓库的 [dsh-plugin](dsh-plugin/)，启动 ReviewGit 后，在 DSH 会话点「打开 ReviewGit」。两边默认使用 `5000` 端口。改用其他端口时，在启动 DSH 的环境中将 `REVIEWGIT_DSH_PORT` 设为相同端口并重启 DSH。

模型功能默认关闭。[配置 DSH](docs/zotero-imrad.md#配置-dsh) 后，主动请求时才会把内容交给所选模型提供方。请先确认材料允许外发。

- **按模板写**发送当前选区的草稿、勾选的原句和写作要求。
- **连续对话**还可附上当前方案最近的对话，最多 12 条。其他方案的消息和 DSH 主会话不会带入。
- **原文核验**的「请 DSH 分析」发送所选原句、字段、目标和建议。

开发者可安装 Playwright 和 Chromium，运行 `python web/tests/check_tree_ui.py` 复现项目树示例。可用 `REVIEWGIT_CHROMIUM` 指定浏览器路径，`REVIEWGIT_CAPTURE_DIR` 指定截图目录。测试只用临时库和固定模型回复。

## 继续了解

[产品与协作流程](docs/product.md) · [开源参考案例](references/README.md) · [交互对比](references/comparison.md) · [旧项目维护](docs/workbench-reference.md#维护工具) · [接口、测试与打包](docs/workbench-reference.md)

本项目采用 [MIT 许可证](LICENSE)，内置 PDF.js 采用 [Apache-2.0](web/evidence_demo/static/vendor/LICENSE)。感谢玻尔（Bohrium）提供模型 Token 支持。
