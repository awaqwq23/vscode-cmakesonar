# 测试、打包与发布

## 开发环境

建议使用 Node.js 24、npm、Python 3.14 和桌面版 VS Code。在仓库根目录运行以下命令安装依赖并编译扩展。

```sh
npm ci
npm run compile
```

编译时，`scripts/sync-analyzer.js` 会将 `python/` 下的分析器复制到 `bundled/python/`，然后 TypeScript 编译器将 `src/extension.ts` 编译到 `out/`。在 VS Code 中按 F5 可以启动扩展开发宿主。

## 运行测试

```sh
npm test
npm run test:host
```

- `npm test` 检查清单入口、源码映射、正常输入和两类错误，实际执行打包目录中的 Python 代码。
- `npm run test:host` 需要可启动的桌面版 VS Code，使用临时配置、扩展目录和测试工作区。测试覆盖命令注册、打开时分析、手动分析、保存后清除错误、连续两次工作区分析和输出命令。可用 `VSCODE_EXECUTABLE` 指向 VS Code 可执行文件，用 `EXTENSION_PATH` 指向解压后包含 package.json 的 extension 目录。

分析器遇到不完整的输入（例如只有一行 `if(TRUE)` 的文件）时可能抛出异常。排查时可直接运行分析器，查看 JSON 输出中的错误信息。

```sh
python python/cmakesonar_vscode_analyze.py --file demo.cmake
```

## 本地打包

运行 `npm run build:vsix` 会自动编译扩展，并在仓库根目录生成 `cmakesonar-vscode-<版本号>.vsix`。在 VS Code 的扩展面板中选择「从 VSIX 安装」，打开可信工作区，按 [README 中的示例](README.md#使用) 检查诊断能否正常显示和清除。

如果只修改了文档，可以用下面的命令比较两个 0.1.0 安装包中的 JavaScript、源码映射和 22 个 Python 文件。将第一个路径替换为用于比较的安装包路径。

```sh
python test/compare_release.py path/to/reference.vsix --candidate cmakesonar-vscode-0.1.0.vsix
```

脚本逐字节比较这 24 个文件，忽略文档和扩展清单的内容差异。修改代码或升级编译器后，文件内容可能发生变化。

## 发布到 Visual Studio Marketplace

1. 确认扩展 ID 为 `awaqwq233.cmakesonar-vscode`，并选择高于市场现有版本的新版本号。
2. 更新 `package.json`、`package-lock.json` 和 [CHANGELOG.md](CHANGELOG.md)。
3. 运行测试、打包并安装新版本，验证三个命令和自动诊断功能。
4. 使用有发布权限的账号运行 `npm run publish:marketplace`。通过发布工具或环境变量管理凭据，勿将凭据提交到仓库。
5. 在[扩展市场](https://marketplace.visualstudio.com/items?itemName=awaqwq233.cmakesonar-vscode)核对版本号和介绍。
