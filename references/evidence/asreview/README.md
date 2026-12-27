# ASReview LAB｜逐条核验

[案例目录](../../README.md) · [横向比较](../../comparison.md) · [产品说明](https://asreview.readthedocs.io/en/latest/lab/screening.html) · [上游仓库](https://github.com/asreview/asreview) · [核对版本](https://github.com/asreview/asreview/tree/18ccb07f8e4e437345d5837eba80cefe21d7fed0)

> 成员需要从大量候选句中判断哪几条可用。一次只核对当前记录，把批量筛选与单条判断分开。

## 建议怎样读

从筛选页观察标题、摘要与按钮的位置，再读决定函数、两个按钮的互斥状态和修改决定的入口。ReviewGit 保留驳回、重核和修改论断的路径。

| 先看什么 | 固定版本的源码入口 |
| --- | --- |
| 一次判定的提交路径 | [RecordCardLabeler.jsx · L333-L358](https://github.com/asreview/asreview/blob/18ccb07f8e4e437345d5837eba80cefe21d7fed0/asreview/webapp/src/ProjectComponents/ReviewComponents/RecordCardLabeler.jsx#L333-L358) |
| 相关与不相关按钮 | [RecordCardLabeler.jsx · L501-L545](https://github.com/asreview/asreview/blob/18ccb07f8e4e437345d5837eba80cefe21d7fed0/asreview/webapp/src/ProjectComponents/ReviewComponents/RecordCardLabeler.jsx#L501-L545) |
| 修改已有判定 | [RecordCardLabeler.jsx · L620-L648](https://github.com/asreview/asreview/blob/18ccb07f8e4e437345d5837eba80cefe21d7fed0/asreview/webapp/src/ProjectComponents/ReviewComponents/RecordCardLabeler.jsx#L620-L648) |

## 在 ReviewGit 中的对应实现

library() 呈现候选清单和一张选中卡。verify_card() 校验原文、核验动作和版本，旧页面的过期决定会被拒绝。

[对应模块](../../../web/app.py) · [界面交互](../../../web/static/workbench.js) · [后端测试](../../../web/tests/test_collaboration.py) · [界面测试](../../../web/tests/workbench.test.cjs)

**试验方法**　打开两份同一卡片。甲驳回后乙基于旧版本点击通过，系统应拒绝旧判断并保留甲的结果。

**适用边界**　论文筛选的相关性和单句证据强度是两个问题。找到原句也不能证明比较组、数值或条件相符。

**下一步可验证的想法**　把“下一条”限定为同一筛选集合，记录处理前后的漏核率、撤销率与耗时，再考虑主动学习排序。

## 来源记录

- 本次对照的代码库为 [asreview/asreview](https://github.com/asreview/asreview) ，固定提交为 `18ccb07f8e4e437345d5837eba80cefe21d7fed0`。
- 上游许可文件见 [Apache 2.0](https://github.com/asreview/asreview/blob/18ccb07f8e4e437345d5837eba80cefe21d7fed0/LICENSE)。此处整理工作流与源码位置，未打包上游代码、图片或文档副本。
