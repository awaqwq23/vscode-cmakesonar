# Changelog

## 0.1.0 (reconstructed)

- Restore the TypeScript project from the published VSIX.
- Bundle the original Python sources within this repository.
- Add workspace trust protection, build checks and extension host tests.

## 0.0.1

- Initial release of CMakeSonar VS Code extension
- Diagnostics for `CMakeLists.txt` and `*.cmake`
- Commands:
  - `CMakeSonar: Analyze Current File`
  - `CMakeSonar: Analyze Workspace`
  - `CMakeSonar: Show Output`
- Auto analysis on open/save
- Incremental workspace analysis support
- One-click VSIX packaging (`npm run build:vsix`)
