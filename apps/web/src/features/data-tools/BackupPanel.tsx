import { ArchiveRestore, DatabaseBackup, FolderOpen } from "lucide-react";

type Props = {
  busy: boolean;
  dataDir: string;
  logDir: string;
  onBackup: () => void;
  onChooseRestore: () => void;
};

export function BackupPanel({ busy, dataDir, logDir, onBackup, onChooseRestore }: Props) {
  return (
    <section className="data-tool-card backup-card">
      <header>
        <DatabaseBackup aria-hidden size={20} />
        <div>
          <h3>完整备份与恢复</h3>
          <p>备份包含本地数据库中的项目、章节、版本和 Skill，不包含 Windows 凭据管理器中的 API Key。</p>
        </div>
      </header>
      <dl>
        <div>
          <dt>生产数据目录</dt>
          <dd>{dataDir || "正在读取…"}</dd>
        </div>
        <div>
          <dt>日志目录</dt>
          <dd>{logDir || "正在读取…"}</dd>
        </div>
      </dl>
      <div className="restore-warning" role="note">
        <ArchiveRestore aria-hidden size={18} />
        <span>恢复前会自动保存当前数据库；备份通过校验后才会替换，并重启本地服务。</span>
      </div>
      <div className="data-tool-actions">
        <button className="secondary-action" disabled={busy} onClick={onChooseRestore} type="button">
          <FolderOpen size={16} />
          选择备份恢复
        </button>
        <button className="primary-action" disabled={busy} onClick={onBackup} type="button">
          <DatabaseBackup size={16} />
          创建完整备份
        </button>
      </div>
    </section>
  );
}
