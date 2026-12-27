# 溯文 ReviewGit｜多人协作写综述

[![Tests](https://github.com/YueQiandesedianzi/-cholar-Lineage-Studio/actions/workflows/tests.yml/badge.svg)](https://github.com/YueQiandesedianzi/-cholar-Lineage-Studio/actions/workflows/tests.yml)
[![Pylint](https://github.com/YueQiandesedianzi/-cholar-Lineage-Studio/actions/workflows/pylint.yml/badge.svg)](https://github.com/YueQiandesedianzi/-cholar-Lineage-Studio/actions/workflows/pylint.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

**溯文是供课题组一起写综述的本地工具。** 从 Zotero 选论文，在全文旁编辑一段话，把几篇研究的发现和自己的判断写在一起。审核人可以对照原句和修改前后的正文，留下意见。合稿后能查到谁改了什么、何时通过、引用了哪篇文献。

[快速开始](#快速开始) · [用自己的文献写作](#用自己的文献写作) · [两台电脑协作](docs/team-sync.md) · [升级与备份](docs/data-safety.md)

[![全文写作界面，左侧阅读上下文和作者署名，右侧编辑选中的段落并插入两篇论文的出处](docs/assets/workspace-write.png)](docs/assets/workspace-write.png)

图中两篇合成论文分别报告了 82% 和 58% 的强度恢复率。把原句放在一起看，才发现后一篇测的是第三次修复。作者在转述两项结果后补上自己的判断，提醒读者循环次数不同，不能据此给材料排序。

[看原文与分析](docs/assets/imrad-reader.png) · [看段落大纲](docs/assets/imrad-outline.png) · [看审核差异](docs/assets/workspace-review.png) · [看版本与分工](docs/assets/imrad-versions.png)

## 快速开始

准备 Python 3.10 或更高版本。[下载源码 ZIP](https://github.com/YueQiandesedianzi/-cholar-Lineage-Studio/archive/refs/heads/main.zip) 并解压，在能同时看到 `scripts` 和 `web` 的目录中打开终端。已有项目请先[备份并在副本上升级](docs/data-safety.md)。

```bash
python -m pip install -r web/requirements.txt
python scripts/launch.py
```

保持终端运行，打开[本机写作台](http://127.0.0.1:5000/)。默认数据库 `web/reviewgit.db` 不存在时，溯文会用聚酰亚胺文献摘要创建示例项目。试写无需连接 Zotero、模型或团队仓库。

1. 填写署名，进入「全文写作」，选中引言，写下一句结论。
2. 把光标放在句末，点「查看出处」，核对原句并点「在光标处插入出处」，然后「提交审核」。
3. 在示例项目换一个署名进入「审核」，对照原句和正文，勾选三项审核条件。点「审核通过」，再点「确认合入团队稿」，就能在「协作与版本」导出正文。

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
| 文献库 | 打开 Zotero 桌面版，在「设置 → 高级」允许本机应用通信。回到溯文，选中个人库论文，点「选用并核验」。有 PDF 索引时读取索引文字，缺少索引时尝试摘要。 |
| 原文核验 | 为原始研究、叙述性综述或系统综述选择阅读问题，另查原图与图注。在原句旁写转述或修改 DSH 的建议，勾选后点「确认本项」。 |
| 写作大纲 | 在章和小节下安排开篇、论证段与小结。先写观点，再列出各篇文献的发现，最后写评价和衔接。 |
| 全文写作与审核 | 选段修改，提交给另一位成员。对方可评论、退回或批准。合入后，从「协作与版本」导出带引用的 Markdown。 |

写作时选中一个词，点「查术语」查看本机文献中的用法。点「逐句检查」核对句子作用、句式和上下文，试着略去一句，看看是否丢了条件或出处。两项检查都可离线运行，提示由作者判断。

[查看阅读模板、术语库和逐句检查](docs/reading-and-language.md) · [图解从一篇论文到一个段落](docs/zotero-imrad.md) · [独立的合成 PDF 练习](docs/workbench-reference.md#合成-pdf-示例)

要检验这些提示是否可靠，可以在「维护工具 → 论文盲标与仲裁」独立标注真实论文。[标注手册与 30 篇原文目录](docs/blind-review.md) · [首轮试测结果（盲标完成后再看）](docs/reading-pilot.md)

## 两台电脑如何合稿

负责人在云效 Codeup 或 Gitee 建私有仓库并邀请同伴。在「团队同步」中，一人创建团队，另一人用同一 HTTPS 地址和自己的账号加入。两人用同一版溯文，各写一章，点「同步更新」取回对方的送审稿，互审后合入。日常操作无需使用 Git 命令。

- **个人草稿**保存在当前浏览器。换设备、端口或清理浏览器前，请先下载草稿。数据库备份不含草稿。
- **团队共享**包括主动共享的原句、保存的段落计划、送审稿和审核记录。Zotero 原库、PDF 和 SQLite 文件留在本机。请勿用同步盘共同读写数据库。
- **适用范围**为可信团队异步交稿。仓库管理访问权限，溯文只在本机运行。双人流程已用本机双实例模拟，真实平台的账号与网络仍需联调。

[双人试写、断网重试和冲突处理](docs/team-sync.md) · [查修订时间线](docs/assets/workspace-history.png) · [查改动量](docs/assets/workspace-ranking.png)

## 在 DSH 中打开

可选用 DeepSeek Harness。在插件页启用本仓库的 [dsh-plugin](dsh-plugin/)，启动溯文后，在 DSH 会话点「打开 ReviewGit」。两边默认使用 `5000` 端口。改用其他端口时，在启动 DSH 的环境中将 `REVIEWGIT_DSH_PORT` 设为相同端口并重启 DSH。

模型分析默认关闭。[配置 DSH](docs/zotero-imrad.md#配置-dsh) 后，点击「请 DSH 分析」会把所选原句、字段、目标和建议发给配置的模型提供方。请先确认这些内容可以发送。

## 继续了解

[产品与协作流程](docs/product.md) · [开源参考案例](references/README.md) · [交互对比](references/comparison.md) · [旧项目维护](docs/workbench-reference.md#维护工具) · [接口、测试与打包](docs/workbench-reference.md)

本项目采用 [MIT 许可证](LICENSE)，内置 PDF.js 采用 [Apache-2.0](web/evidence_demo/static/vendor/LICENSE)。感谢玻尔（Bohrium）提供模型 Token 支持。
