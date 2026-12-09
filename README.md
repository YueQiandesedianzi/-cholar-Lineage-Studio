# ReviewGit（溯文） · 协作综述工作台

[![Tests](https://github.com/YueQiandesedianzi/-cholar-Lineage-Studio/actions/workflows/tests.yml/badge.svg)](https://github.com/YueQiandesedianzi/-cholar-Lineage-Studio/actions/workflows/tests.yml)
[![Pylint](https://github.com/YueQiandesedianzi/-cholar-Lineage-Studio/actions/workflows/pylint.yml/badge.svg)](https://github.com/YueQiandesedianzi/-cholar-Lineage-Studio/actions/workflows/pylint.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

**把综述里的论断连回 PDF 原句，并记录谁核验、何时合并、哪个版本采用了这条证据。**

[快速开始](#快速开始) · [走一遍证据链](#走一遍证据链) · [在 DSH 中打开](#在-dsh-中打开) · [工作台参考](docs/workbench-reference.md)

![合成演示的项目总览，选中拉伸强度后显示缺少的实验条件和已绑定原文](docs/assets/evidence-overview.webp)

## 快速开始

安装 Python 3.10 或更新版本，在仓库根目录运行。

```bash
python -m pip install -r web/requirements.txt
python scripts/launch.py
```

| 入口 | 用来做什么 |
| --- | --- |
| [证据链演示](http://127.0.0.1:5000/demo/#overview) | 用三篇合成报告体验逐项补证、审核合并和原文回查。 |
| [完整工作台](http://127.0.0.1:5000/) | 导入题录、管理证据卡片与综述章节、做分支审核并导出。 |

## 走一遍证据链

以「拉伸强度」为例，先从「我的工作」打开待办，进入对应论断。

1. **提取并补证。** 点击「提取合成报告」。演示会让一篇报告首次提取失败，点击「仅重试此篇」即可补回结果。展开按 PDF、页码和表格归并的候选，绑定支撑数值、比较组和实验条件的摘录。
2. **定位原文。** 点击「打开并高亮原文」跳到示例 PDF 第 2 页，返回时继续查看刚才的论断和候选。
3. **审核和合并。** 点「提交整批审核」，切换到审核人逐项核验。缺少任一必需项的提交可整批退回。核验通过后切换到负责人合并。
4. **回看版本。** 切换回章节成员开始下一轮修订。再次合并后，从版本菜单查看前一版、新增或移除的绑定，并打开对应 PDF。

<details>
<summary>查看 PDF 原文高亮</summary>

![示例 PDF 第 2 页，处理组和对照组的两行原文以黄色高亮](docs/assets/evidence-pdf.webp)

</details>

## 在 DSH 中打开

在 DeepSeek Harness 的插件页添加并启用本仓库的 `dsh-plugin/` 本地包，再在 DSH 会话点击「打开 ReviewGit」。入口先检查服务，再打开项目总览或复用已有标签。停机后按提示启动服务，点「重新检查并打开」即可回到原标签。

默认端口为 `5000`。如果用 `python scripts/launch.py --port 8000` 启动，请在启动 DSH 的环境里将 `REVIEWGIT_DSH_PORT` 设为 `8000`。

## 完整工作台

- **文献和证据卡片**支持 BibTeX、RIS 和 DOI 题录，按模板提取、逐字校验、人工核验并挂载到章节。
- **分支和版本**记录结构化变更、审核意见、三方合并、标签快照及回滚。
- **结果交付**支持 Markdown、CSV、JSON 和 SQLite 备份。工作台默认用本地规则提取，DOI 补全可选择调用 Crossref。

详细操作和 REST API 见 [工作台参考](docs/workbench-reference.md)。证据结构和审核规则见 [证据卡片规范](references/evidence-card-spec.md) 与 [协作流程](references/git-workflow.md)。

## 数据与分发

公开演示的稿件、数值、PDF 均由仓库内的合成示例生成。演示角色用于展示流程，状态保存在本机 SQLite。完整工作台面向可信本地环境，用户填写的姓名是审计标签。

发布 ZIP 只收录代码和文档清单中的文件。运行时数据库、稿件、用户导入的资料和本机配置保存在运行环境中。[打包说明](docs/workbench-reference.md#打包与分发)

## 开发验证

```bash
python -m unittest discover -s web/tests -v
```

测试覆盖逐项补证、单篇重试、审批和版本回查、核心协作 API 与真实 HTTP 启动。项目采用 [MIT](LICENSE)，内置 PDF.js 查看器采用 [Apache-2.0](web/evidence_demo/static/vendor/LICENSE)。

## 致谢

感谢玻尔（Bohrium）为 ReviewGit 提供模型 Token 支持。
