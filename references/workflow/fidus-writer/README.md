# Fidus Writer｜修订与复审

[案例目录](../../README.md) · [横向比较](../../comparison.md) · [产品说明](https://www.fiduswriter.org/how-it-works/) · [上游仓库](https://github.com/fiduswriter/fiduswriter-editor-ts) · [核对版本](https://github.com/fiduswriter/fiduswriter-editor-ts/tree/f385c2ecaf56e90939c6e93e35165dd13e03b5b2)

> 作者收到修改意见时需要知道退回的是哪一版。把修订意见绑定到文稿位置和具体版本，分别记录采纳与拒绝。

## 建议怎样读

对照接受和拒绝修订的实现。二者都需要定位编辑器中的修改标记，再作为编辑事务应用。分章节写作可以先把意见锚定到提交和段落，再考虑字词级修订。

| 先看什么 | 固定版本的源码入口 |
| --- | --- |
| 接受修订时的标记和位置 | [accept.ts · L1-L34](https://github.com/fiduswriter/fiduswriter-editor-ts/blob/f385c2ecaf56e90939c6e93e35165dd13e03b5b2/src/track/accept.ts#L1-L34) |
| 拒绝修订 | [reject.ts · L1-L36](https://github.com/fiduswriter/fiduswriter-editor-ts/blob/f385c2ecaf56e90939c6e93e35165dd13e03b5b2/src/track/reject.ts#L1-L36) |
| 应用拒绝事务 | [reject.ts · L137-L154](https://github.com/fiduswriter/fiduswriter-editor-ts/blob/f385c2ecaf56e90939c6e93e35165dd13e03b5b2/src/track/reject.ts#L137-L154) |

## 在 ReviewGit 中的对应实现

revisionPanel() 展示送审正文、团队稿与证据。create_review() 将意见锚定到变更单元和来源提交。重新送审，先前批准不再计入。

[对应模块](../../../web/collaboration.py) · [界面交互](../../../web/static/workbench.js) · [后端测试](../../../web/tests/test_collaboration.py) · [界面测试](../../../web/tests/workbench.test.cjs)

**试验方法**　审核人要求补充实验条件。作者修改并重新送审，旧意见应可回看，通过人数应重新计算。用旧预览批准应返回 409。

**适用边界**　工作台编辑正文块，暂未提供富文本字词级接受、拒绝和同段实时共编。

**下一步可验证的想法**　为同段多处修订增加句级差异和批注迁移测试。确认并行修改同一句的频率后，再评估实时编辑器。

## 来源记录

- 本次对照的代码库为 [fiduswriter/fiduswriter-editor-ts](https://github.com/fiduswriter/fiduswriter-editor-ts) ，固定提交为 `f385c2ecaf56e90939c6e93e35165dd13e03b5b2`。
- 上游许可文件见 [AGPL v3](https://github.com/fiduswriter/fiduswriter-editor-ts/blob/f385c2ecaf56e90939c6e93e35165dd13e03b5b2/LICENSE)。此处整理工作流与源码位置，未打包上游代码、图片或文档副本。
