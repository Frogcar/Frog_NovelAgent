import { AlertTriangle, Power, Trash2 } from "lucide-react";
import type { Skill } from "../../api/skills";

type Props = { busy: boolean; skills: Skill[]; onArchive: (id: string) => void; onToggle: (skill: Skill) => void };

export function SkillList({ busy, skills, onArchive, onToggle }: Props) {
  if (skills.length === 0)
    return (
      <div className="skill-list-empty" role="status">
        <h3>还没有 Skill</h3>
        <p>导入一个 UTF-8 Markdown 文件后，可在章节生成时按需选择。</p>
      </div>
    );
  return (
    <section className="skill-list" aria-label="已导入 Skill">
      {skills.map((skill) => (
        <article className={skill.enabled ? "skill-card" : "skill-card disabled"} key={skill.localId}>
          <header>
            <div>
              <span>{skill.category || "未分类"}</span>
              <h3>{skill.name}</h3>
            </div>
            <strong>{skill.enabled ? "已启用" : "已停用"}</strong>
          </header>
          <p>{skill.description || "未填写用途说明。"}</p>
          <dl>
            <div>
              <dt>文件</dt>
              <dd>{skill.fileName}</dd>
            </div>
            <div>
              <dt>大小</dt>
              <dd>{skill.sizeBytes} B</dd>
            </div>
            <div>
              <dt>预计</dt>
              <dd>{skill.estimatedTokens} Token</dd>
            </div>
          </dl>
          {skill.securityWarnings.length > 0 && (
            <div className="skill-warning" role="note">
              <AlertTriangle aria-hidden size={16} />
              <span>{skill.securityWarnings.join("；")}</span>
            </div>
          )}
          <details>
            <summary>查看原始文本</summary>
            <pre>{skill.content}</pre>
          </details>
          <footer>
            <button disabled={busy} onClick={() => onToggle(skill)} type="button">
              <Power aria-hidden size={15} />
              {skill.enabled ? "停用" : "启用"}
            </button>
            <button className="danger-link" disabled={busy} onClick={() => onArchive(skill.localId)} type="button">
              <Trash2 aria-hidden size={15} />
              删除
            </button>
          </footer>
        </article>
      ))}
    </section>
  );
}
