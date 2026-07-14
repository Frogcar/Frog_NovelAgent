import { getRuntimeConfig, readErrorMessage, resetRuntimeConfig } from "./client";

export type RestoreResult = {
  schemaVersion: number;
  projectCount: number;
  chapterCount: number;
  skillCount: number;
  safetyBackupName: string;
  restartRequired: boolean;
};

export async function exportProjectMarkdown(
  projectId: string,
  options: { chapterId?: string; includeDrafts: boolean },
) {
  const search = new URLSearchParams({ includeDrafts: String(options.includeDrafts) });
  if (options.chapterId) search.set("chapterId", options.chapterId);
  return download(`/api/v1/projects/${projectId}/export/markdown?${search}`);
}

export async function createApplicationBackup() {
  return download("/api/v1/maintenance/backup");
}

export async function createDiagnosticBundle() {
  return download("/api/v1/maintenance/diagnostics", "novel-agent-diagnostic.noveldiagnostic");
}

export async function restoreApplicationBackup(bytes: Uint8Array): Promise<RestoreResult> {
  const runtime = await getRuntimeConfig();
  const body = new ArrayBuffer(bytes.byteLength);
  new Uint8Array(body).set(bytes);
  const response = await fetch(`${runtime.apiBaseUrl}/api/v1/maintenance/restore`, {
    method: "POST",
    body,
    headers: {
      "Content-Type": "application/octet-stream",
      Authorization: `Bearer ${runtime.authToken}`,
    },
  });
  if (!response.ok) throw new Error(await readErrorMessage(response));
  return response.json() as Promise<RestoreResult>;
}

export async function restartAfterRestore() {
  if (!window.novelRuntime) throw new Error("数据恢复只能在 Windows 桌面应用中执行。");
  await window.novelRuntime.restartBackend();
  resetRuntimeConfig();
}

export async function saveWithDesktopDialog(file: { fileName: string; bytes: Uint8Array }) {
  if (!window.novelRuntime) throw new Error("文件导出只能在 Windows 桌面应用中执行。");
  return window.novelRuntime.saveFile({ suggestedName: file.fileName, bytes: file.bytes });
}

async function download(path: string, fallbackName = "novel-agent-export.md") {
  const runtime = await getRuntimeConfig();
  const response = await fetch(`${runtime.apiBaseUrl}${path}`, {
    headers: { Authorization: `Bearer ${runtime.authToken}` },
  });
  if (!response.ok) throw new Error(await readErrorMessage(response));
  const encodedName = response.headers.get("X-Export-Filename") ?? fallbackName;
  return {
    fileName: decodeURIComponent(encodedName),
    bytes: new Uint8Array(await response.arrayBuffer()),
  };
}
