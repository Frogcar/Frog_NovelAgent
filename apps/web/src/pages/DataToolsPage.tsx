import { useEffect, useState } from "react";
import type { Project } from "../api/client";
import {
  createApplicationBackup,
  exportProjectMarkdown,
  restartAfterRestore,
  restoreApplicationBackup,
  saveWithDesktopDialog,
} from "../api/portability";
import { listChapters, type Chapter } from "../api/writing";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { BackupPanel } from "../features/data-tools/BackupPanel";
import { ExportPanel } from "../features/data-tools/ExportPanel";
import "../features/data-tools/data-tools.css";

type Props = { projects: Project[]; onRestored: () => Promise<void> };
type PendingRestore = { fileName: string; bytes: Uint8Array };

export function DataToolsPage({ projects, onRestored }: Props) {
  const [selectedProjectId, setSelectedProjectId] = useState(projects[0]?.localId ?? "");
  const [chapters, setChapters] = useState<Chapter[]>([]);
  const [selectedChapterId, setSelectedChapterId] = useState("");
  const [includeDrafts, setIncludeDrafts] = useState(false);
  const [paths, setPaths] = useState({ dataDir: "", logDir: "" });
  const [busy, setBusy] = useState(false);
  const [pendingRestore, setPendingRestore] = useState<PendingRestore | null>(null);
  const [notice, setNotice] = useState<{ tone: "success" | "error"; message: string } | null>(null);

  useEffect(() => {
    if (!selectedProjectId) return setChapters([]);
    void listChapters(selectedProjectId)
      .then((items) => {
        setChapters(items);
        setSelectedChapterId(items[0]?.localId ?? "");
      })
      .catch((error) => setNotice({ tone: "error", message: readError(error, "读取章节失败") }));
  }, [selectedProjectId]);

  useEffect(() => {
    void window.novelRuntime?.getStoragePaths().then(setPaths);
  }, []);

  async function exportContent(chapterId?: string) {
    if (!selectedProjectId) return;
    await run(async () => {
      const file = await exportProjectMarkdown(selectedProjectId, { chapterId, includeDrafts });
      const saved = await saveWithDesktopDialog(file);
      return saved.canceled ? "已取消导出。" : `已导出：${saved.fileName}`;
    });
  }

  async function backup() {
    await run(async () => {
      const file = await createApplicationBackup();
      const saved = await saveWithDesktopDialog(file);
      return saved.canceled ? "已取消备份。" : `完整备份已保存：${saved.fileName}`;
    });
  }

  async function chooseRestore() {
    try {
      if (!window.novelRuntime) throw new Error("备份恢复只能在 Windows 桌面应用中执行。");
      const selected = await window.novelRuntime.openBackup();
      if (!selected.canceled && selected.fileName && selected.bytes) {
        setPendingRestore({ fileName: selected.fileName, bytes: selected.bytes });
      }
    } catch (error) {
      setNotice({ tone: "error", message: readError(error, "读取备份失败") });
    }
  }

  async function confirmRestore() {
    if (!pendingRestore) return;
    setBusy(true);
    setNotice(null);
    try {
      const result = await restoreApplicationBackup(pendingRestore.bytes);
      await restartAfterRestore();
      await onRestored();
      setPendingRestore(null);
      setNotice({
        tone: "success",
        message: `恢复完成：${result.projectCount} 个项目、${result.chapterCount} 个章节。恢复前安全备份：${result.safetyBackupName}`,
      });
    } catch (error) {
      setNotice({ tone: "error", message: readError(error, "恢复备份失败") });
    } finally {
      setBusy(false);
    }
  }

  async function run(operation: () => Promise<string>) {
    setBusy(true);
    setNotice(null);
    try {
      setNotice({ tone: "success", message: await operation() });
    } catch (error) {
      setNotice({ tone: "error", message: readError(error, "数据操作失败") });
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="data-tools-page">
      <header className="data-tools-header">
        <div>
          <p>本地数据可带走</p>
          <h2>备份与导出</h2>
          <span>所有保存位置都由 Windows 系统文件选择器决定；应用不会接受网页传入的任意路径。</span>
        </div>
      </header>
      {!window.novelRuntime && (
        <div className="form-error" role="alert">
          此功能只在 Windows Electron 桌面应用中可用。
        </div>
      )}
      {notice && (
        <p className={`data-tools-notice ${notice.tone}`} role={notice.tone === "error" ? "alert" : "status"}>
          {notice.message}
        </p>
      )}
      <div className="data-tools-grid">
        <ExportPanel
          busy={busy || !window.novelRuntime}
          chapters={chapters}
          includeDrafts={includeDrafts}
          onExportBook={() => void exportContent()}
          onExportChapter={() => void exportContent(selectedChapterId)}
          onIncludeDraftsChange={setIncludeDrafts}
          onProjectChange={setSelectedProjectId}
          onSelectedChapterChange={setSelectedChapterId}
          projects={projects}
          selectedChapterId={selectedChapterId}
          selectedProjectId={selectedProjectId}
        />
        <BackupPanel
          busy={busy || !window.novelRuntime}
          dataDir={paths.dataDir}
          logDir={paths.logDir}
          onBackup={() => void backup()}
          onChooseRestore={() => void chooseRestore()}
        />
      </div>
      <ConfirmDialog
        busy={busy}
        confirmLabel="确认恢复并重启"
        description={`将从“${pendingRestore?.fileName ?? ""}”恢复全部本地项目。当前数据库会先创建安全备份；模型 API Key 不在备份内，跨电脑恢复后需要重新配置凭据。`}
        onCancel={() => setPendingRestore(null)}
        onConfirm={() => void confirmRestore()}
        open={Boolean(pendingRestore)}
        title="恢复完整备份？"
      />
    </section>
  );
}

function readError(error: unknown, fallback: string) {
  return error instanceof Error ? error.message : fallback;
}
