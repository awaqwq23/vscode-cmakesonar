# 重建、验证与打包

## 重建基线

原始文件取自 [Marketplace 0.1.0](https://marketplace.visualstudio.com/_apis/public/gallery/publishers/awaqwq233/vsextensions/cmakesonar-vscode/0.1.0/vspackage)，扩展 ID 为 `awaqwq233.cmakesonar-vscode`。比对使用的 VSIX 的 SHA-256 为 `93787e859de00536b0f7b4bc5ec971f94df437bacd136b6663f8ccf29fc1630e`。

原映射的源路径是 `../src/extension.ts`，没有内嵌源文本。根据编译产物、映射中的行列和分析器 JSON 接口恢复了类型、导入和函数。TypeScript 5.9.3 对重建基线的编译结果与原包一致。仓库历史从本次重建开始。

开发工程保留扩展 ID、版本、三个命令和五个设置。仓库链接改为本项目，分析器从仓库内的 `python/` 同步，不再依赖父目录。增加工作区信任限制、测试和调试配置。打包前自动编译，开发文件不随扩展分发。这些差异会改变 VSIX 本身的哈希。

## 验证

```sh
npm ci
npm test
npm run test:host
npm run build:vsix
python test/compare_release.py path/to/original-0.1.0.vsix
```

- `npm test` 检查清单入口、源码映射、正常输入和两类错误，实际执行打包目录中的 Python 代码。
- `npm run test:host` 需要可启动的桌面版 VS Code，使用临时配置、扩展目录和测试工作区。测试覆盖命令注册、打开时分析、手动分析、保存后清除错误、连续两次工作区分析和输出命令。可用 `VSCODE_EXECUTABLE` 指向 VS Code 可执行文件，用 `EXTENSION_PATH` 指向解压后包含 package.json 的 extension 目录。
- 对照脚本只用于验证原版重建基线。后续主动修改扩展逻辑或升级编译器后，字节差异可能符合预期。

原分析器对某些不完整输入（例如单独一行 `if(TRUE)`）可能抛出异常。重建保留了该行为。遇到失败可用以下命令查看原始结果。

```sh
python python/cmakesonar_vscode_analyze.py --file demo.cmake
```

## 发布

`npm run build:vsix` 只在本地打包。0.1.0 已存在于市场。后续发布前请更新版本、锁文件和变更记录，验证新包，并使用拥有发布权限的账号执行 `npm run publish:marketplace`。凭据应由发布工具或安全的环境变量管理。
