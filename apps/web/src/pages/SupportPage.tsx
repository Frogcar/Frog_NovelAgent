import { Clipboard, FileWarning, LockKeyhole, PackageCheck } from "lucide-react";
import { useState } from "react";
import { createDiagnosticBundle, saveWithDesktopDialog } from "../api/portability";
import "../features/support/support.css";

const FEEDBACK_TEMPLATE = `问题类型：启动 / 数据 / 模型 / 界面 / 其他
发生时间：
操作步骤：
预期结果：
实际结果：
是否可以稳定复现：
应用版本：0.1.0
已附加脱敏诊断包：是 / 否`;

export function SupportPage() {
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<{ tone: "success" | "error"; text: string } | null>(null);

  async function exportDiagnostics() {
    setBusy(true);
    setNotice(null);
    try {
      if (!window.novelRuntime) throw new Error("诊断包只能在 Windows 桌面应用中导出");
      const bundle = await createDiagnosticBundle();
      const result = await saveWithDesktopDialog(bundle);
      setNotice(
        result.canceled
          ? { tone: "success", text: "已取消保存，未写入任何诊断文件。" }
          : { tone: "success", text: `诊断包已保存为 ${result.fileName ?? bundle.fileName}` },
      );
    } catch (error: unknown) {
      setNotice({ tone: "error", text: error instanceof Error ? error.message : "导出诊断包失败" });
    } finally {
      setBusy(false);
    }
  }

  async function copyTemplate() {
    try {
      if (!navigator.clipboard) throw new Error("当前环境不支持自动复制");
      await navigator.clipboard.writeText(FEEDBACK_TEMPLATE);
      setNotice({ tone: "success", text: "反馈模板已复制。" });
    } catch (error: unknown) {
      setNotice({ tone: "error", text: `${error instanceof Error ? error.message : "复制失败"}，请手动选择模板。` });
    }
  }

  return (
    <section className="support-page">
      <header className="support-header">
        <p>发布支持 · 信息边界透明可查</p>
        <h2>隐私与诊断</h2>
        <span>所有诊断都在本机生成，由你决定是否保存和提供给维护者。</span>
      </header>

      {notice && (
        <p className={`support-notice ${notice.tone}`} role={notice.tone === "error" ? "alert" : "status"}>
          {notice.text}
        </p>
      )}

      <div className="support-grid">
        <article className="support-card privacy-card">
          <header>
            <LockKeyhole aria-hidden="true" size={20} />
            <div>
              <h3>哪些数据留在本机</h3>
              <p>项目数据库、草稿、修订、备份和 API Key 默认只保存在你的 Windows 账户中。</p>
            </div>
          </header>
          <ul>
            <li>API Key 保存在 Windows Credential Manager，不写入数据库、导出或诊断包。</li>
            <li>应用没有 Novel Agent 云端账户，也不会后台上传项目。</li>
            <li>只有你主动执行模型操作时，必要上下文才会发送给所选模型服务。</li>
          </ul>
        </article>

        <article className="support-card transmission-card">
          <header>
            <FileWarning aria-hidden="true" size={20} />
            <div>
              <h3>模型操作会发送什么</h3>
              <p>实际范围取决于当前操作，并会发送到你配置的第三方模型服务。</p>
            </div>
          </header>
          <dl>
            <div>
              <dt>创作对话</dt>
              <dd>当前会话历史和本次输入。</dd>
            </div>
            <div>
              <dt>规划生成</dt>
              <dd>已确认的作品企划、相关正式设定和生成要求。</dd>
            </div>
            <div>
              <dt>章节写作</dt>
              <dd>章节规划、必要的已确认上下文、近期摘要、所选 Skill 和本次要求。</dd>
            </div>
          </dl>
        </article>

        <article className="support-card diagnostic-card">
          <header>
            <PackageCheck aria-hidden="true" size={20} />
            <div>
              <h3>导出脱敏诊断包</h3>
              <p>包含版本、运行环境、数据库完整性、记录数量和日志级别统计。</p>
            </div>
          </header>
          <p className="diagnostic-exclusion">
            不包含正文、标题、对话、Prompt、Skill 内容、原始日志、凭据、令牌或本机绝对路径。
          </p>
          <button className="primary-action" disabled={busy} onClick={() => void exportDiagnostics()} type="button">
            {busy ? "正在生成…" : "导出诊断包"}
          </button>
        </article>

        <article className="support-card feedback-card">
          <header>
            <Clipboard aria-hidden="true" size={20} />
            <div>
              <h3>准备反馈信息</h3>
              <p>当前尚未配置对外反馈地址；先复制模板并保存诊断包，内容不会自动发送。</p>
            </div>
          </header>
          <textarea aria-label="反馈模板" readOnly rows={8} value={FEEDBACK_TEMPLATE} />
          <button className="secondary-action" onClick={() => void copyTemplate()} type="button">
            复制反馈模板
          </button>
        </article>
      </div>
    </section>
  );
}
