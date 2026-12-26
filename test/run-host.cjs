const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawnSync } = require('node:child_process');

const root = path.resolve(__dirname, '..');
const extension = process.env.EXTENSION_PATH || root;
const executable = process.env.VSCODE_EXECUTABLE || (process.platform === 'win32'
  ? path.join(process.env.LOCALAPPDATA, 'Programs', 'Microsoft VS Code', 'Code.exe')
  : process.platform === 'darwin'
    ? '/Applications/Visual Studio Code.app/Contents/MacOS/Electron'
    : 'code');
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'cmakesonar-host-'));
const folder = path.join(tmp, 'cmakesonar-test-workspace');
fs.mkdirSync(folder);
const env = { ...process.env };
delete env.ELECTRON_RUN_AS_NODE;
const result = spawnSync(executable, [
  '--new-window', '--disable-extensions', '--disable-workspace-trust',
  '--skip-welcome', '--skip-release-notes',
  '--user-data-dir=' + path.join(tmp, 'profile'),
  '--extensions-dir=' + path.join(tmp, 'extensions'),
  '--extensionDevelopmentPath=' + path.resolve(extension),
  '--extensionTestsPath=' + path.join(__dirname, 'host.cjs'),
  folder
], { env, windowsHide: true, stdio: 'inherit', timeout: 90000 });
if (result.error) throw result.error;
if (result.status !== 0 || !fs.existsSync(path.join(folder, 'passed'))) {
  console.error('Host tests failed. Logs:', tmp);
  process.exitCode = result.status || 1;
} else {
  console.log('CMakeSonar extension host PASS');
  fs.rmSync(tmp, { recursive: true, force: true, maxRetries: 5, retryDelay: 250 });
}
