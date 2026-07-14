import { SkillImportPanel } from "../features/skills/SkillImportPanel";
import { SkillList } from "../features/skills/SkillList";
import { useSkills } from "../features/skills/use-skills";
import "../features/skills/skills.css";

export function SkillsPage() {
  const workspace = useSkills();
  return (
    <section className="skills-page">
      <header className="skills-page-header">
        <div>
          <p>安全写作扩展</p>
          <h2>Skill 管理</h2>
          <span>Skill 只影响你明确选择的生成任务；导入后可随时停用。</span>
        </div>
      </header>
      {workspace.error && (
        <div className="form-error" role="alert">
          {workspace.error}
        </div>
      )}
      <div className="skills-layout">
        <SkillImportPanel busy={workspace.busy} onImport={workspace.importMarkdown} />
        <div>
          {workspace.loading ? (
            <div className="loading-state" role="status">
              正在读取 Skill…
            </div>
          ) : (
            <SkillList
              busy={workspace.busy}
              skills={workspace.skills}
              onToggle={(skill) => void workspace.toggle(skill)}
              onArchive={(id) => {
                if (window.confirm("删除后不能再用于新任务，确定删除这个 Skill 吗？")) void workspace.archive(id);
              }}
            />
          )}
        </div>
      </div>
    </section>
  );
}
