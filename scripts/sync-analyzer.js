const fs = require('fs');
const path = require('path');

const extensionRoot = path.resolve(__dirname, '..');
const pythonRoot = path.join(extensionRoot, 'python');
const bundledPythonDir = path.join(extensionRoot, 'bundled', 'python');

const copyTargets = [
  {
    from: path.join(pythonRoot, 'cmakesonar_vscode_analyze.py'),
    to: path.join(bundledPythonDir, 'cmakesonar_vscode_analyze.py')
  },
  {
    from: path.join(pythonRoot, 'cmakesonar'),
    to: path.join(bundledPythonDir, 'cmakesonar')
  }
];

function ensureCleanDir(dirPath) {
  if (fs.existsSync(dirPath)) {
    fs.rmSync(dirPath, { recursive: true, force: true });
  }
  fs.mkdirSync(dirPath, { recursive: true });
}

function copyRecursive(src, dest) {
  const stat = fs.statSync(src);
  if (stat.isDirectory()) {
    fs.mkdirSync(dest, { recursive: true });
    for (const name of fs.readdirSync(src)) {
      if (name === '__pycache__' || name.endsWith('.pyc')) {
        continue;
      }
      copyRecursive(path.join(src, name), path.join(dest, name));
    }
  } else {
    fs.mkdirSync(path.dirname(dest), { recursive: true });
    fs.copyFileSync(src, dest);
  }
}

function assertExists(filePath) {
  if (!fs.existsSync(filePath)) {
    throw new Error(`Missing required source for bundling: ${filePath}`);
  }
}

function main() {
  ensureCleanDir(bundledPythonDir);

  for (const target of copyTargets) {
    assertExists(target.from);
    copyRecursive(target.from, target.to);
  }

  console.log('CMakeSonar analyzer bundled to:', bundledPythonDir);
}

main();
