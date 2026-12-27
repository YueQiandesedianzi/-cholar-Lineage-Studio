# 四种交互分别解决什么问题

[返回案例目录](README.md) · [项目整体介绍](../docs/product.md) · [版本与数据保护](../docs/data-safety.md)

以同一条合成论断为例。某材料处理组的拉伸强度为 8.4 MPa，对照组为 6.0 MPa，两组测试温度都是 23 °C。原句里有数字，正文却漏掉温度。四个上游项目分别帮助设计不同环节。

| 案例 | 用户的决定 | ReviewGit 采用的设计 | 应避免的误判 |
| --- | --- | --- | --- |
| [ASReview LAB](evidence/asreview/README.md) | 这条候选原句要留吗 | 一条候选配一项明确判断，可改判 | 相关文献等于结论成立 |
| [Zotero Reader](evidence/zotero-reader/README.md) | 23 °C 的出处在哪里 | 点击编号回查原句与上下文 | 文本匹配等于条件解释正确 |
| [Decap CMS](workflow/decap-cms/README.md) | 我的修改现在到哪一步 | 区分浏览器草稿、已送审及已合入 | 本机保存等于其他设备已收到 |
| [Fidus Writer](workflow/fidus-writer/README.md) | 作者补温度后谁复核 | 退回带理由，修订对应新版本 | 原先批准对新稿仍然有效 |

## 按投入顺序来试

1. **先看送审和回查。** 新成员必须知道下一步做什么，并能从正文回到原始证据。首页和章节写作分别借鉴 Decap CMS 与 Zotero 的信息组织。
2. **再看核验和退回。** 用一组相似原句测是否会点错文献、混淆组别、丢掉意见。参考 ASReview 的逐条操作和 Fidus Writer 的修订处理。
3. **同步单独验证。** 四个界面案例无法证明两个独立数据库能自动收敛。已用两个隔离实例验证按章节交稿，见[双人试验与真实平台待验项](../docs/team-sync.md)。

## 复用边界

本仓库采用原生 HTML、CSS、JavaScript 与 Flask。案例库提供阅读入口和重新设计的交互，没有增加这些上游运行时依赖。若未来考虑复制源码、嵌入组件或重新分发，需要按具体提交核对其许可、归属和依赖。

| 上游仓库 | 对照提交 | 许可文件 |
| --- | --- | --- |
| [decaporg/decap-cms](https://github.com/decaporg/decap-cms) | [0951b4e1a4](https://github.com/decaporg/decap-cms/tree/0951b4e1a4b22d4387baedc84611a377efcfceee) | [MIT](https://github.com/decaporg/decap-cms/blob/0951b4e1a4b22d4387baedc84611a377efcfceee/LICENSE) |
| [zotero/reader](https://github.com/zotero/reader) | [bd8fdb86dc](https://github.com/zotero/reader/tree/bd8fdb86dc88fbce38fc4496195f0b67a6643470) | [AGPL v3](https://github.com/zotero/reader/blob/bd8fdb86dc88fbce38fc4496195f0b67a6643470/COPYING) |
| [asreview/asreview](https://github.com/asreview/asreview) | [18ccb07f8e](https://github.com/asreview/asreview/tree/18ccb07f8e4e437345d5837eba80cefe21d7fed0) | [Apache 2.0](https://github.com/asreview/asreview/blob/18ccb07f8e4e437345d5837eba80cefe21d7fed0/LICENSE) |
| [fiduswriter/fiduswriter-editor-ts](https://github.com/fiduswriter/fiduswriter-editor-ts) | [f385c2ecaf](https://github.com/fiduswriter/fiduswriter-editor-ts/tree/f385c2ecaf56e90939c6e93e35165dd13e03b5b2) | [AGPL v3](https://github.com/fiduswriter/fiduswriter-editor-ts/blob/f385c2ecaf56e90939c6e93e35165dd13e03b5b2/LICENSE) |
