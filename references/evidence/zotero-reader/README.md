# Zotero Reader｜回查原句

[案例目录](../../README.md) · [横向比较](../../comparison.md) · [产品说明](https://www.zotero.org/support/pdf_reader) · [上游仓库](https://github.com/zotero/reader) · [核对版本](https://github.com/zotero/reader/tree/bd8fdb86dc88fbce38fc4496195f0b67a6643470)

> 审核人需要从正文回到证据原句。让正文证据编号、侧栏选中项和原文上下文保持对应。

## 建议怎样读

先看阅读器如何按标签、颜色或作者筛选批注，再看指针与键盘如何改变选中项。回查时要保留正文和光标。

| 先看什么 | 固定版本的源码入口 |
| --- | --- |
| 侧栏筛选入口 | [annotations-view.js · L11-L52](https://github.com/zotero/reader/blob/bd8fdb86dc88fbce38fc4496195f0b67a6643470/src/common/components/sidebar/annotations-view.js#L11-L52) |
| 指针选中和键盘导航 | [annotations-view.js · L178-L216](https://github.com/zotero/reader/blob/bd8fdb86dc88fbce38fc4496195f0b67a6643470/src/common/components/sidebar/annotations-view.js#L178-L216) |
| 点击批注后的选择回调 | [annotations-view.js · L302-L325](https://github.com/zotero/reader/blob/bd8fdb86dc88fbce38fc4496195f0b67a6643470/src/common/components/sidebar/annotations-view.js#L302-L325) |

## 在 ReviewGit 中的对应实现

source() 从已导入文本中找到摘录并标注第一处命中。showCitation() 在光标处插入编号，版本记录保存引用指纹。

[对应模块](../../../web/static/workbench.js) · [界面交互](../../../web/static/workbench.js) · [后端测试](../../../web/tests/test_collaboration.py) · [界面测试](../../../web/tests/workbench.test.cjs)

**试验方法**　两篇文献包含相似句子。在第二篇建卡后插入引用，点回查。应显示同一张卡和正确篇名，返回后草稿仍在。

**适用边界**　同一句多次出现时只定位第一处。正式写作台未自动提取真实 PDF 页码和坐标。合成 PDF 示例另行运行。

**下一步可验证的想法**　随引用保存文献版本、原文区间、页码和区域坐标。换版时允许人工重定位并记录新旧范围。

## 来源记录

- 本次对照的代码库为 [zotero/reader](https://github.com/zotero/reader) ，固定提交为 `bd8fdb86dc88fbce38fc4496195f0b67a6643470`。
- 上游许可文件见 [AGPL v3](https://github.com/zotero/reader/blob/bd8fdb86dc88fbce38fc4496195f0b67a6643470/COPYING)。此处整理工作流与源码位置，未打包上游代码、图片或文档副本。
