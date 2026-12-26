const assert = require('node:assert/strict');
const vscode = require('vscode');
const { setTimeout: delay } = require('node:timers/promises');
const { randomUUID } = require('node:crypto');

async function waitFor(predicate, message) {
  for (let i = 0; i < 150; i++) {
    if (predicate()) return;
    await delay(100);
  }
  assert.fail(message);
}

exports.run = async function () {
  const folder = vscode.workspace.workspaceFolders?.[0];
  assert.ok(folder && folder.name.startsWith('cmakesonar-test-'), 'Use an isolated test workspace');
  const ext = vscode.extensions.getExtension('awaqwq233.cmakesonar-vscode');
  assert.ok(ext);
  await ext.activate();
  const commands = await vscode.commands.getCommands();
  for (const { command } of ext.packageJSON.contributes.commands) assert.ok(commands.includes(command));
  const uri = vscode.Uri.joinPath(folder.uri, randomUUID() + '.cmake');
  const issues = () => vscode.languages.getDiagnostics(uri).filter(d => d.source === 'CMakeSonar');
  await vscode.workspace.fs.writeFile(uri, Buffer.from('add_executable()\n'));
  try {
    const doc = await vscode.workspace.openTextDocument(uri);
    const editor = await vscode.window.showTextDocument(doc);
    await waitFor(() => issues().length === 1, 'no automatic diagnostic on open');
    await vscode.commands.executeCommand('cmakeSonar.analyzeCurrentFile');
    const [issue] = issues();
    assert.equal(issue.code, 'Argument Error');
    assert.equal(issue.severity, vscode.DiagnosticSeverity.Error);
    assert.deepEqual([issue.range.start.line, issue.range.start.character, issue.range.end.character], [0, 0, 16]);
    assert.ok(await editor.edit(edit => edit.replace(doc.lineAt(0).range, 'message(STATUS "ok")')));
    assert.ok(await doc.save());
    await waitFor(() => issues().length === 0, 'diagnostic was not cleared after save');
    const other = vscode.Uri.joinPath(folder.uri, randomUUID() + '.cmake');
    await vscode.workspace.fs.writeFile(other, Buffer.from('add_executable()\n'));
    try {
      await vscode.commands.executeCommand('cmakeSonar.analyzeWorkspace');
      await waitFor(() => vscode.languages.getDiagnostics(other).some(d => d.source === 'CMakeSonar'),
        'workspace analysis missed the second script');
      await vscode.commands.executeCommand('cmakeSonar.analyzeWorkspace');
      await vscode.commands.executeCommand('cmakeSonar.showOutput');
    } finally {
      await vscode.workspace.fs.delete(other);
    }
    await vscode.workspace.fs.writeFile(vscode.Uri.joinPath(folder.uri, 'passed'), Buffer.from('ok'));
  } finally {
    await vscode.workspace.fs.delete(uri);
  }
};
