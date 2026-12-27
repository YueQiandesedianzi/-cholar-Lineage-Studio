# Decap CMS｜送审与交稿

[案例目录](../../README.md) · [横向比较](../../comparison.md) · [产品说明](https://decapcms.org/docs/editorial-workflows/) · [上游仓库](https://github.com/decaporg/decap-cms) · [核对版本](https://github.com/decaporg/decap-cms/tree/0951b4e1a4b22d4387baedc84611a377efcfceee)

> 作者想知道刚写的段落交出去了没有。分清编辑、送审、合入，每个状态旁边突出一个下一步。

## 建议怎样读

看未发布条目如何进入工作流，卡片如何根据发布条件切换按钮，再沿着动作读到后端调用。界面先显示送审进度，只有服务返回审稿单编号才显示已送审。

| 先看什么 | 固定版本的源码入口 |
| --- | --- |
| 工作流分列、卡片回调 | [Workflow.js · L123-L151](https://github.com/decaporg/decap-cms/blob/0951b4e1a4b22d4387baedc84611a377efcfceee/packages/decap-cms-core/src/components/Workflow/Workflow.js#L123-L151) |
| 检查能否发布 | [WorkflowCard.js · L156-L193](https://github.com/decaporg/decap-cms/blob/0951b4e1a4b22d4387baedc84611a377efcfceee/packages/decap-cms-core/src/components/Workflow/WorkflowCard.js#L156-L193) |
| 异步发布的成功与异常 | [editorialWorkflow.ts · L519-L554](https://github.com/decaporg/decap-cms/blob/0951b4e1a4b22d4387baedc84611a377efcfceee/packages/decap-cms-core/src/actions/editorialWorkflow.ts#L519-L554) |

## 在 ReviewGit 中的对应实现

nextAction() 生成下一步，submit() 先保存请求，_submit() 在同一事务中记录源提交、审稿单和回执。

[对应模块](../../../web/writing.py) · [界面交互](../../../web/static/workbench.js) · [后端测试](../../../web/tests/test_collaboration.py) · [界面测试](../../../web/tests/workbench.test.cjs)

**试验方法**　服务器已收稿后模拟响应中断，重试同一份内容。预期只有一份审稿单。修改内容后沿用旧请求编号，应收到 409。

**适用边界**　合入只更新本地 SQLite 中的主干。跨机器送审还需要独立的远端权限、上传清单和回执设计。

**下一步可验证的想法**　让作者看见待上传、已上传待建单、已建单三个阶段。先在私有测试项目上验证断网恢复。

## 来源记录

- 本次对照的代码库为 [decaporg/decap-cms](https://github.com/decaporg/decap-cms) ，固定提交为 `0951b4e1a4b22d4387baedc84611a377efcfceee`。
- 上游许可文件见 [MIT](https://github.com/decaporg/decap-cms/blob/0951b4e1a4b22d4387baedc84611a377efcfceee/LICENSE)。此处整理工作流与源码位置，未打包上游代码、图片或文档副本。
