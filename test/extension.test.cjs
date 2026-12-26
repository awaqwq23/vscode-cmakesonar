const { test } = require('node:test');
const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const manifest = require('../package.json');
const root = path.resolve(__dirname, '..');
const script = path.resolve(root, manifest.contributes.configuration.properties['cmakeSonar.analyzerScriptPath'].default);

function analyze(t, name, source) {
  const cwd = fs.mkdtempSync(path.join(os.tmpdir(), 'cmakesonar test '));
  t.after(() => fs.rmSync(cwd, { recursive: true, force: true }));
  const file = path.join(cwd, name);
  fs.writeFileSync(file, source);
  const result = JSON.parse(execFileSync(process.env.PYTHON || 'python',
    ['-B', '-S', '-X', 'utf8', script, '--file', file], { cwd, encoding: 'utf8', timeout: 15000 }));
  assert.equal(result.error, undefined);
  return { diagnostics: result.diagnostics, file };
}

test('manifest entry points and source maps resolve', () => {
  const entry = path.resolve(root, manifest.main);
  assert.ok(fs.statSync(entry).size > 0);
  const map = JSON.parse(fs.readFileSync(entry + '.map', 'utf8'));
  assert.deepEqual(map.sources, ['../src/extension.ts']);
  assert.ok(fs.existsSync(script));
});

test('valid CMakeLists.txt has no issues', t => {
  assert.deepEqual(analyze(t, 'CMakeLists.txt', 'message(STATUS "ok")\n').diagnostics, []);
});

test('a script with missing arguments returns file, rule and coordinates', t => {
  const { diagnostics, file } = analyze(t, 'bad.cmake', 'add_executable()\n');
  assert.equal(diagnostics.length, 1);
  const [issue] = diagnostics;
  assert.equal(issue.file, file);
  assert.equal(issue.rule, 'Argument Error');
  assert.equal(issue.severity, 'error');
  assert.deepEqual([issue.startLine, issue.startCol, issue.endLine, issue.endCol], [1, 1, 1, 17]);
});

test('parser reports an unclosed call', t => {
  const { diagnostics } = analyze(t, 'broken.cmake', 'set(\n');
  assert.ok(diagnostics.some(d => d.rule === 'Syntax Error' && d.severity === 'error'));
});
