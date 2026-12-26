# Changelog

## Unreleased

- Require a trusted workspace before running the analyzer.
- Add build checks, extension host tests and a VSIX comparison tool.

## 0.1.0

- Bundle the Python analyzer with the extension.
- Ignore stale diagnostics when a newer analysis starts for the same file.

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
