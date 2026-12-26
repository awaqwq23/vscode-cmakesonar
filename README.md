# CMakeSonar for VS Code

在 VS Code 的「问题」面板中查看 `CMakeLists.txt` 和 `*.cmake` 的分析结果。扩展会在打开、保存文件时调用随包附带的 Python 分析器，也可以扫描整个工作区。

[扩展市场](https://marketplace.visualstudio.com/items?itemName=awaqwq233.cmakesonar-vscode) · [CMakeSonar 分析器](https://github.com/hhtdgit/CMakeSonar) · [测试、打包与发布](PUBLISHING.md)

## 使用

在扩展市场搜索 `@id:awaqwq233.cmakesonar-vscode`，或在扩展面板的「从 VSIX 安装」中选择本地构建的文件。需要 VS Code 1.90 或更新版本和 Python。请在可信工作区使用。

在命令面板运行以下命令。

| 命令 | 用途 |
| --- | --- |
| CMakeSonar: Analyze Current File | 分析当前文件的磁盘内容，请先保存修改 |
| CMakeSonar: Analyze Workspace | 查找两类 CMake 文件，默认按修改时间跳过已分析的文件 |
| CMakeSonar: Show Output | 查看分析耗时、问题数量和错误日志 |

可新建 `demo.cmake`，输入 `add_executable()` 并保存。「问题」面板会报告参数不足。将该行改成 `message(STATUS "ok")` 并保存，诊断应消失。

## 本地开发

建议使用 Node.js 24、npm 和 Python 3.14。打包工具需要 Node.js 22 或更新版本。扩展的默认分析路径只用 Python 标准库。独立的 `python/cmakesonar/z3/` 实验代码不在默认调用路径中。

```sh
git clone https://github.com/awaqwq23/vscode-cmakesonar.git
cd vscode-cmakesonar
npm ci
npm test
npm run build:vsix
```

用 VS Code 打开仓库根目录，按 F5 启动扩展开发宿主。产物为根目录下的 `cmakesonar-vscode-0.1.0.vsix`。修改 TypeScript 时可运行 `npm run watch`。修改 Python 后运行 `npm run sync:analyzer` 或重新编译。

| 路径 | 作用 |
| --- | --- |
| `src/extension.ts` | 命令注册、事件监听、过期结果过滤、诊断发布与增量扫描 |
| `python/cmakesonar_vscode_analyze.py` | 接收文件路径，输出包含诊断的 JSON |
| `python/cmakesonar/` | 解析 CMake 代码、构建控制流图并分析类型约束 |
| `scripts/sync-analyzer.js` | 将 Python 源码复制到打包目录 |
| `test/` | 命令行测试、扩展宿主测试和 VSIX 文件比对 |
| `out/`、`bundled/python/` | 编译和同步生成的文件，修改请回到源目录 |

## 配置

| 设置 | 默认值 |
| --- | --- |
| `cmakeSonar.pythonPath` | `python` |
| `cmakeSonar.analyzerScriptPath` | `./bundled/python/cmakesonar_vscode_analyze.py` |
| `cmakeSonar.runOnOpen` | `true` |
| `cmakeSonar.runOnSave` | `true` |
| `cmakeSonar.incrementalWorkspaceAnalysis` | `true` |

如果系统只提供 `python3`，可以把 `cmakeSonar.pythonPath` 设为 `python3` 或解释器的绝对路径。命令行测试可用环境变量 `PYTHON` 指定解释器。分析器脚本的相对路径以扩展安装目录为起点。请核实工作区中指定的解释器和脚本来源。

## 开源许可证

本项目采用 [MIT 许可证](LICENSE.txt) 开源。你可以免费使用、复制、修改、合并、发布、分发、再许可或销售本软件，也可以将其用于商业项目。

所有软件副本或包含本软件实质性部分的副本都必须保留原版权声明和许可声明。

本软件按现状提供，不附带任何明示或默示的担保。完整条款及免责声明见 [LICENSE.txt](LICENSE.txt)。
