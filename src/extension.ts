import * as vscode from 'vscode';
import { execFile } from 'child_process';
import { promisify } from 'util';
import * as path from 'path';

const execFileAsync = promisify(execFile);

function isCMakeFile(doc: vscode.TextDocument) {
  const name = path.basename(doc.fileName).toLowerCase();
  return name === 'cmakelists.txt' || doc.fileName.toLowerCase().endsWith('.cmake');
}

function getSetting<T>(key: string, defaultValue: T) {
  return vscode.workspace.getConfiguration().get<T>(key, defaultValue);
}

function toSeverity(level: string) {
  return level === 'error' ? vscode.DiagnosticSeverity.Error : vscode.DiagnosticSeverity.Warning;
}

interface AnalyzerDiagnostic {
  file: string;
  startLine: number;
  startCol: number;
  endLine: number;
  endCol: number;
  severity: 'error' | 'warning';
  message: string;
  rule?: string;
}

interface AnalyzerResult {
  diagnostics: AnalyzerDiagnostic[];
  error?: string;
}

interface RuntimeState {
  output: vscode.OutputChannel;
  ownerToPublishedFiles: Map<string, Set<string>>;
  analyzedMtime: Map<string, number>;
  requestSequence: Map<string, number>;
}

function log(state: RuntimeState, message: string) {
  state.output.appendLine(`[${new Date().toLocaleTimeString()}] ${message}`);
}

function normalizeFile(filePath: string) {
  return path.normalize(filePath);
}

async function runAnalyzer(targetFile: string, extensionPath: string) {
  const pythonPath = getSetting<string>('cmakeSonar.pythonPath', 'python');
  const configuredScript = getSetting<string>('cmakeSonar.analyzerScriptPath', '../cmakesonar_vscode_analyze.py');
  const analyzerScript = path.isAbsolute(configuredScript)
    ? configuredScript
    : path.resolve(extensionPath, configuredScript);

  const { stdout, stderr } = await execFileAsync(pythonPath, [analyzerScript, '--file', targetFile], {
    windowsHide: true,
    cwd: vscode.workspace.workspaceFolders?.[0]?.uri.fsPath
  });

  const text = (stdout || '').trim();
  if (!text) {
    throw new Error(stderr || 'Analyzer returned empty output');
  }

  return JSON.parse(text) as AnalyzerResult;
}

function groupByFile(items: AnalyzerDiagnostic[]) {
  const map = new Map<string, AnalyzerDiagnostic[]>();
  for (const item of items) {
    const key = normalizeFile(item.file);
    const bucket = map.get(key) ?? [];
    bucket.push(item);
    map.set(key, bucket);
  }
  return map;
}

async function analyzeAndPublish(
  doc: vscode.TextDocument,
  extensionPath: string,
  collection: vscode.DiagnosticCollection,
  state: RuntimeState,
  reason: 'manual' | 'open' | 'save' | 'workspace'
) {
  if (!isCMakeFile(doc)) {
    return;
  }

  const ownerKey = normalizeFile(doc.fileName);
  const seq = (state.requestSequence.get(ownerKey) ?? 0) + 1;
  state.requestSequence.set(ownerKey, seq);

  const started = Date.now();
  log(state, `Analyze start (${reason}): ${doc.fileName}`);

  try {
    const result = await runAnalyzer(doc.fileName, extensionPath);

    if ((state.requestSequence.get(ownerKey) ?? 0) !== seq) {
      log(state, `Analyze ignored (stale result): ${doc.fileName}`);
      return;
    }

    const grouped = groupByFile(result.diagnostics || []);

    const previouslyPublished = state.ownerToPublishedFiles.get(ownerKey) ?? new Set<string>();
    for (const file of previouslyPublished) {
      collection.delete(vscode.Uri.file(file));
    }

    const currentlyPublished = new Set<string>();

    for (const [file, diagnostics] of grouped) {
      const uri = vscode.Uri.file(file);
      const vscodeDiagnostics = diagnostics.map((d) => {
        const range = new vscode.Range(
          Math.max(0, d.startLine - 1),
          Math.max(0, d.startCol - 1),
          Math.max(0, d.endLine - 1),
          Math.max(0, d.endCol - 1)
        );
        const diagnostic = new vscode.Diagnostic(range, d.message, toSeverity(d.severity));
        diagnostic.source = 'CMakeSonar';
        if (d.rule) {
          diagnostic.code = d.rule;
        }
        return diagnostic;
      });
      collection.set(uri, vscodeDiagnostics);
      currentlyPublished.add(file);
    }

    if (currentlyPublished.size === 0) {
      collection.delete(vscode.Uri.file(ownerKey));
    }

    state.ownerToPublishedFiles.set(ownerKey, currentlyPublished);

    try {
      const stat = await vscode.workspace.fs.stat(vscode.Uri.file(ownerKey));
      state.analyzedMtime.set(ownerKey, stat.mtime);
    } catch {
      // ignore
    }

    if (result.error) {
      log(state, `Analyzer warning: ${result.error}`);
      vscode.window.showWarningMessage(`CMakeSonar: ${result.error}`);
    }

    log(
      state,
      `Analyze done (${reason}): ${doc.fileName} | issues=${result.diagnostics?.length ?? 0} | ${(Date.now() - started)}ms`
    );
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    log(state, `Analyze failed (${reason}): ${doc.fileName} | ${message}`);
    vscode.window.showErrorMessage(`CMakeSonar failed: ${message}`);
  }
}

export function activate(context: vscode.ExtensionContext) {
  const collection = vscode.languages.createDiagnosticCollection('cmakesonar');
  const output = vscode.window.createOutputChannel('CMakeSonar');

  const state: RuntimeState = {
    output,
    ownerToPublishedFiles: new Map<string, Set<string>>(),
    analyzedMtime: new Map<string, number>(),
    requestSequence: new Map<string, number>()
  };

  context.subscriptions.push(collection);
  context.subscriptions.push(output);

  const runForActiveEditor = async () => {
    const doc = vscode.window.activeTextEditor?.document;
    if (doc) {
      await analyzeAndPublish(doc, context.extensionPath, collection, state, 'manual');
    }
  };

  context.subscriptions.push(
    vscode.commands.registerCommand('cmakeSonar.analyzeCurrentFile', runForActiveEditor)
  );

  context.subscriptions.push(
    vscode.commands.registerCommand('cmakeSonar.showOutput', () => {
      output.show(true);
    })
  );

  context.subscriptions.push(
    vscode.commands.registerCommand('cmakeSonar.analyzeWorkspace', async () => {
      const cmakeLists = await vscode.workspace.findFiles('**/CMakeLists.txt');
      const cmakeScripts = await vscode.workspace.findFiles('**/*.cmake');
      const all = [...cmakeLists, ...cmakeScripts];

      const incremental = getSetting<boolean>('cmakeSonar.incrementalWorkspaceAnalysis', true);
      let analyzed = 0;
      let skipped = 0;

      for (const uri of all) {
        const filePath = normalizeFile(uri.fsPath);

        if (incremental) {
          try {
            const stat = await vscode.workspace.fs.stat(uri);
            const last = state.analyzedMtime.get(filePath);
            if (last !== undefined && stat.mtime <= last) {
              skipped += 1;
              continue;
            }
          } catch {
            // If stat fails, still try to analyze this file.
          }
        }

        const doc = await vscode.workspace.openTextDocument(uri);
        await analyzeAndPublish(doc, context.extensionPath, collection, state, 'workspace');
        analyzed += 1;
      }

      log(state, `Workspace analyze done: total=${all.length}, analyzed=${analyzed}, skipped=${skipped}, incremental=${incremental}`);
      vscode.window.showInformationMessage(
        `CMakeSonar finished: analyzed ${analyzed}, skipped ${skipped} (total ${all.length}).`
      );
    })
  );

  void (async () => {
    for (const editor of vscode.window.visibleTextEditors) {
      if (isCMakeFile(editor.document)) {
        await analyzeAndPublish(editor.document, context.extensionPath, collection, state, 'open');
      }
    }
  })();

  context.subscriptions.push(
    vscode.workspace.onDidOpenTextDocument(async (doc: vscode.TextDocument) => {
      if (getSetting('cmakeSonar.runOnOpen', true)) {
        await analyzeAndPublish(doc, context.extensionPath, collection, state, 'open');
      }
    })
  );

  context.subscriptions.push(
    vscode.workspace.onDidSaveTextDocument(async (doc: vscode.TextDocument) => {
      if (getSetting('cmakeSonar.runOnSave', true)) {
        await analyzeAndPublish(doc, context.extensionPath, collection, state, 'save');
      }
    })
  );
}

export function deactivate(): void {}
