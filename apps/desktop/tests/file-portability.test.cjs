const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const test = require("node:test");
const { openBackupWithDialog, saveFileWithDialog, validateSuggestedName } = require("../src/main/file-portability.cjs");

test("save dialog rejects renderer supplied paths and unsupported extensions", () => {
  assert.throws(() => validateSuggestedName("../outside.md"), /不能包含路径/);
  assert.throws(() => validateSuggestedName("secret.exe"), /不受支持/);
  assert.equal(validateSuggestedName("第一章.md"), "第一章.md");
  assert.equal(validateSuggestedName("diagnostic.noveldiagnostic"), "diagnostic.noveldiagnostic");
});

test("save dialog writes only to the path returned by Electron", async () => {
  const directory = fs.mkdtempSync(path.join(os.tmpdir(), "novel-agent-export-"));
  const destination = path.join(directory, "book.md");
  const dialog = {
    showSaveDialog: async () => ({ canceled: false, filePath: destination }),
  };
  try {
    const result = await saveFileWithDialog(dialog, {
      suggestedName: "suggested.md",
      bytes: new TextEncoder().encode("# 正文\n"),
    });
    assert.equal(result.canceled, false);
    assert.equal(result.fileName, "book.md");
    assert.equal(fs.readFileSync(destination, "utf8"), "# 正文\n");
  } finally {
    fs.rmSync(directory, { force: true, recursive: true });
  }
});

test("backup picker returns bounded bytes from the selected backup file", async () => {
  const directory = fs.mkdtempSync(path.join(os.tmpdir(), "novel-agent-restore-"));
  const source = path.join(directory, "safe.novelbackup");
  fs.writeFileSync(source, Buffer.from("backup-data"));
  const dialog = {
    showOpenDialog: async () => ({ canceled: false, filePaths: [source] }),
  };
  try {
    const result = await openBackupWithDialog(dialog);
    assert.equal(result.canceled, false);
    assert.equal(result.fileName, "safe.novelbackup");
    assert.equal(Buffer.from(result.bytes).toString(), "backup-data");
  } finally {
    fs.rmSync(directory, { force: true, recursive: true });
  }
});
