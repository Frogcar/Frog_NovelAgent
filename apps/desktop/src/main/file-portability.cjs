const fs = require("node:fs");
const path = require("node:path");

const MAX_TRANSFER_BYTES = 256 * 1024 * 1024;
const ALLOWED_SAVE_EXTENSIONS = new Set([".md", ".txt", ".novelbackup", ".noveldiagnostic"]);

async function saveFileWithDialog(dialog, payload) {
  const fileName = validateSuggestedName(payload?.suggestedName);
  const bytes = normalizeBytes(payload?.bytes);
  const extension = path.extname(fileName).toLowerCase();
  const result = await dialog.showSaveDialog({
    title:
      extension === ".novelbackup"
        ? "保存完整备份"
        : extension === ".noveldiagnostic"
          ? "保存脱敏诊断包"
          : "导出小说内容",
    defaultPath: fileName,
    filters: [filterForExtension(extension)],
    properties: ["showOverwriteConfirmation", "createDirectory"],
  });
  if (result.canceled || !result.filePath) return { canceled: true };
  await fs.promises.writeFile(result.filePath, bytes);
  return { canceled: false, fileName: path.basename(result.filePath) };
}

async function openBackupWithDialog(dialog) {
  const result = await dialog.showOpenDialog({
    title: "选择 Novel Agent 备份",
    filters: [{ name: "Novel Agent 备份", extensions: ["novelbackup"] }],
    properties: ["openFile"],
  });
  if (result.canceled || result.filePaths.length !== 1) return { canceled: true };
  const filePath = result.filePaths[0];
  if (path.extname(filePath).toLowerCase() !== ".novelbackup") {
    throw new Error("只允许选择 .novelbackup 备份文件。");
  }
  const stat = await fs.promises.stat(filePath);
  if (!stat.isFile() || stat.size <= 0 || stat.size > MAX_TRANSFER_BYTES) {
    throw new Error("备份文件为空、不是普通文件或超过 256 MiB。");
  }
  const bytes = await fs.promises.readFile(filePath);
  return { canceled: false, fileName: path.basename(filePath), bytes: new Uint8Array(bytes) };
}

function validateSuggestedName(value) {
  if (typeof value !== "string" || value.length < 1 || value.length > 180) {
    throw new Error("导出文件名无效。");
  }
  const fileName = path.basename(value);
  if (fileName !== value || fileName === "." || fileName === "..") {
    throw new Error("导出文件名不能包含路径。");
  }
  const extension = path.extname(fileName).toLowerCase();
  if (!ALLOWED_SAVE_EXTENSIONS.has(extension)) throw new Error("导出文件类型不受支持。");
  return fileName;
}

function normalizeBytes(value) {
  let bytes;
  if (value instanceof Uint8Array) bytes = Buffer.from(value);
  else if (value instanceof ArrayBuffer) bytes = Buffer.from(value);
  else throw new Error("导出内容格式无效。");
  if (bytes.length <= 0 || bytes.length > MAX_TRANSFER_BYTES) {
    throw new Error("导出内容为空或超过 256 MiB。");
  }
  return bytes;
}

function filterForExtension(extension) {
  if (extension === ".novelbackup") return { name: "Novel Agent 备份", extensions: ["novelbackup"] };
  if (extension === ".noveldiagnostic") return { name: "Novel Agent 诊断包", extensions: ["noveldiagnostic"] };
  if (extension === ".txt") return { name: "纯文本", extensions: ["txt"] };
  return { name: "Markdown", extensions: ["md"] };
}

module.exports = {
  MAX_TRANSFER_BYTES,
  normalizeBytes,
  openBackupWithDialog,
  saveFileWithDialog,
  validateSuggestedName,
};
