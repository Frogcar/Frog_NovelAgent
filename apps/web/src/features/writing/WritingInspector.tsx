import { useMemo } from "react";
import type { ChapterPlan } from "../../api/planning";
import type { ChapterRevision, MemoryCandidate } from "../../api/writing";
import type { Skill } from "../../api/skills";

type Props = {
  plan: ChapterPlan | null;
  revisions: ChapterRevision[];
  candidates: MemoryCandidate[];
  currentRevisionId: string | null;
  viewedRevisionId: string | null;
  onRestore: (id: string) => void;
  onSelectRevision: (id: string | null) => void;
  onReview: (id: string, accept: boolean) => void;
  skills: Skill[];
  selectedSkillIds?: string[];
  onSkillChange?: (ids: string[]) => void;
};

export function WritingInspector({
  plan,
  revisions,
  candidates,
  currentRevisionId,
  onRestore,
  onSelectRevision,
  viewedRevisionId,
  onReview,
  skills,
}: Props) {
  const current = revisions.find((item) => item.localId === currentRevisionId) ?? null;
  const compared = revisions.find((item) => item.localId === viewedRevisionId) ?? null;
  const changed = useMemo(() => changedLines(current?.content ?? "", compared?.content ?? ""), [current, compared]);
  return (
    <aside className="writing-inspector">
      <section className="writing-panel">
        <div className="writing-panel-title">
          <div>
            <span>项目级继承</span>
            <h3>本次使用的 Skill</h3>
          </div>
        </div>
        {skills.length ? (
          <p>{skills.map((skill) => skill.name).join("、")}</p>
        ) : (
          <p className="writing-empty">项目未启用 Skill。</p>
        )}
      </section>
      <section className="writing-panel context-preview">
        <div className="writing-panel-title">
          <div>
            <span>正式上下文</span>
            <h3>本章规划</h3>
          </div>
        </div>
        {plan ? (
          <dl>
            <PlanItem label="目标" value={plan.chapterGoal} />
            <PlanItem label="冲突" value={plan.conflict} />
            <PlanItem label="人物" value={plan.characters} />
            <PlanItem label="事件" value={plan.keyEvents} />
            <PlanItem label="结尾钩子" value={plan.endingHook} />
          </dl>
        ) : (
          <p className="writing-empty">没有关联章节规划。</p>
        )}
      </section>
      <section className="writing-panel revision-panel">
        <div className="writing-panel-title">
          <div>
            <span>不会覆盖旧稿</span>
            <h3>版本历史</h3>
          </div>
        </div>
        <div className="revision-list">
          {revisions.map((revision) => (
            <button
              aria-pressed={revision.localId === (viewedRevisionId ?? currentRevisionId)}
              className={[
                revision.localId === currentRevisionId ? "current" : "",
                revision.localId === viewedRevisionId ? "viewing" : "",
              ]
                .filter(Boolean)
                .join(" ")}
              key={revision.localId}
              onClick={() => onSelectRevision(revision.localId)}
              type="button"
            >
              <strong>版本 {revision.revisionNumber}</strong>
              <span>
                {originLabel[revision.origin]} · {revision.wordCount} 字
                {revision.usedSkills.length > 0
                  ? ` · ${revision.usedSkills.map((skill) => skill.name).join("、")}`
                  : ""}
              </span>
            </button>
          ))}
        </div>
        {compared && compared.localId !== currentRevisionId && (
          <div className="revision-compare">
            <strong>已切换到版本 {compared.revisionNumber}</strong>
            <p>{changed} 行内容不同</p>
            <button className="secondary-action" onClick={() => onRestore(compared.localId)} type="button">
              复制为新版本
            </button>
          </div>
        )}
      </section>
      {candidates.length > 0 && (
        <section className="writing-panel memory-candidates">
          <div className="writing-panel-title">
            <div>
              <span>确认后再写入</span>
              <h3>记忆候选</h3>
            </div>
          </div>
          {candidates.map((item) => (
            <article key={item.localId}>
              <strong>{item.title}</strong>
              <p>{item.content}</p>
              {item.status === "pending" ? (
                <div>
                  <button onClick={() => onReview(item.localId, false)} type="button">
                    忽略
                  </button>
                  <button onClick={() => onReview(item.localId, true)} type="button">
                    接受
                  </button>
                </div>
              ) : (
                <span>{item.status === "accepted" ? "已接受" : "已忽略"}</span>
              )}
            </article>
          ))}
        </section>
      )}
    </aside>
  );
}

const originLabel = { generated: "AI 生成", manual: "作者编辑", restored: "版本恢复" };
function PlanItem({ label, value }: { label: string; value: string }) {
  return value ? (
    <div>
      <dt>{label}</dt>
      <dd>{value}</dd>
    </div>
  ) : null;
}
function changedLines(left: string, right: string) {
  const a = left.split("\n"),
    b = right.split("\n");
  return Math.max(a.length, b.length) - a.filter((line, index) => line === b[index]).length;
}
