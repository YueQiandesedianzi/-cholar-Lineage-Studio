# ReviewGit｜开源案例与工作规范

[项目首页](../README.md) · [横向比较](comparison.md) · [离线图册](index.html) · [机器可读目录](catalog.json)

从当前要解决的问题进入。每个案例列出上游交互、源码位置、ReviewGit 对应模块、最小复现实验以及适用边界。

| 我在处理什么 | 先看哪个项目 | 先学哪一件事 |
| --- | --- | --- |
| 作者想知道刚写的段落交出去了没有 | [Decap CMS](workflow/decap-cms/README.md) | 分清编辑、送审、合入，每个状态旁边突出一个下一步。 |
| 审核人需要从正文回到证据原句 | [Zotero Reader](evidence/zotero-reader/README.md) | 让正文证据编号、侧栏选中项和原文上下文保持对应。 |
| 成员需要从大量候选句中判断哪几条可用 | [ASReview LAB](evidence/asreview/README.md) | 一次只核对当前记录，把批量筛选与单条判断分开。 |
| 作者收到修改意见时需要知道退回的是哪一版 | [Fidus Writer](workflow/fidus-writer/README.md) | 把修订意见绑定到文稿位置和具体版本，分别记录采纳与拒绝。 |

在 GitHub 直接读本页和各案例。克隆后用浏览器打开 `references/index.html` 可以离线按任务切换案例。上游文档和源码链接需要联网。

## 项目工作规范

- [证据卡应该记什么](evidence-card-spec.md)
- [按什么字段提取](extraction-template.md)
- [角色与交接](roles.md)
- [本地分支、审核与合并](git-workflow.md)
- [数据库升级、差异与备份恢复](../docs/data-safety.md)

## 更新案例时

记录核对日期、具体仓库、提交 SHA 和许可文件。把观察到的上游行为、当前 ReviewGit 实现和未来建议分开写。同步更新 `catalog.json`、比较表和离线图册。请勿提交真实稿件、未授权文献、凭据或个人数据库。
