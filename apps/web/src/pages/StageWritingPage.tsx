import { CheckCircle2, ListPlus } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import type { Project } from "../api/client";
import {
  generateChapterPlans,
  listChapterPlans,
  updateChapterPlan,
  type ChapterPlan,
  type ChapterPlanInput,
} from "../api/planning";
import { getStagePlanning, type Stage, type StagePlanning } from "../api/stages";
import { WritingPage } from "./WritingPage";

type Props = { project: Project; stage: Stage; onOpenPlanning: () => void };

export function StageWritingPage({ onOpenPlanning, project, stage }: Props) {
  const [planning, setPlanning] = useState<StagePlanning | null>(null);
  const [chapters, setChapters] = useState<ChapterPlan[]>([]);
  const [allChapters, setAllChapters] = useState<ChapterPlan[]>([]);
  const [instruction, setInstruction] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void Promise.all([getStagePlanning(stage.localId), listChapterPlans(project.localId)])
      .then(([plan, all]) => {
        setPlanning(plan);
        setAllChapters(all);
        setChapters(plan ? all.filter((chapter) => chapter.stagePlanId === plan.localId) : []);
      })
      .catch((reason: unknown) => setError(readError(reason)));
  }, [project.localId, stage.localId]);

  const approved = useMemo(
    () => chapters.length > 0 && chapters.every((chapter) => chapter.status !== "draft"),
    [chapters],
  );

  async function generate() {
    if (!planning) return;
    setBusy(true);
    setError(null);
    try {
      const startChapterNumber = Math.max(0, ...allChapters.map((chapter) => chapter.chapterNumber)) + 1;
      const created = await generateChapterPlans(project.localId, {
        stagePlanId: planning.localId,
        chapterCount: planning.chapterCount || stage.expectedChapterCount || 10,
        startChapterNumber,
        instruction,
      });
      setChapters(created);
      setAllChapters((current) => [...current, ...created]);
    } catch (reason: unknown) {
      setError(readError(reason));
    } finally {
      setBusy(false);
    }
  }

  async function approveAll() {
    setBusy(true);
    setError(null);
    try {
      const updated = await Promise.all(
        chapters.map((chapter) => updateChapterPlan(chapter.localId, { ...stripChapter(chapter), status: "approved" })),
      );
      setChapters(updated);
    } catch (reason: unknown) {
      setError(readError(reason));
    } finally {
      setBusy(false);
    }
  }

  if (!planning) {
    return (
      <div className="empty-state">
        <h2>先完成阶段规划</h2>
        <p>写作会从当前阶段规划拆分章节，不再使用旧的项目级章节入口。</p>
        <button className="primary-action" onClick={onOpenPlanning} type="button">
          打开阶段规划
        </button>
      </div>
    );
  }

  if (planning.status === "draft") {
    return (
      <div className="empty-state">
        <h2>确认阶段规划后再拆章</h2>
        <p>阶段规划仍是草稿。请在规划页面审阅并把状态改为“已确认”。</p>
        <button className="primary-action" onClick={onOpenPlanning} type="button">
          审阅阶段规划
        </button>
      </div>
    );
  }

  return (
    <div className={approved ? "stage-writing-page stage-writing-page-desk" : "stage-writing-page"}>
      {error && (
        <div className="error-banner" role="alert">
          {error}
        </div>
      )}
      {!chapters.length && (
        <section className="stage-form-card stage-writing-setup">
          <div>
            <span>从阶段规划继续</span>
            <h3>生成章节结构</h3>
            <p>
              预计生成 {planning.chapterCount || stage.expectedChapterCount || 10}{" "}
              章。生成后先审阅确认，再进入正文写作。
            </p>
          </div>
          <textarea
            placeholder="本次拆章的额外要求，例如每三章安排一个小高潮。"
            rows={3}
            value={instruction}
            onChange={(event) => setInstruction(event.target.value)}
          />
          <button className="primary-action" disabled={busy} onClick={() => void generate()} type="button">
            <ListPlus size={16} /> 生成章节结构
          </button>
        </section>
      )}
      {chapters.length > 0 && !approved && (
        <section className="stage-chapter-review">
          <div className="stage-section-heading">
            <div>
              <h3>审阅章节结构</h3>
              <p>确认后才会在写作台建立章节；仍可回到规划重新调整。</p>
            </div>
            <button className="primary-action" disabled={busy} onClick={() => void approveAll()} type="button">
              <CheckCircle2 size={16} /> 确认全部章节
            </button>
          </div>
          <div className="stage-chapter-list">
            {chapters.map((chapter) => (
              <article key={chapter.localId}>
                <span>第 {chapter.chapterNumber} 章</span>
                <h4>{chapter.title}</h4>
                <p>{chapter.chapterGoal || chapter.keyEvents}</p>
              </article>
            ))}
          </div>
        </section>
      )}
      {approved && (
        <WritingPage
          embedded
          onBackToProjects={() => undefined}
          onOpenPlanning={onOpenPlanning}
          project={project}
          stageId={stage.localId}
          stagePlanId={planning.localId}
        />
      )}
    </div>
  );
}

function stripChapter(chapter: ChapterPlan): ChapterPlanInput {
  return {
    stagePlanId: chapter.stagePlanId,
    chapterNumber: chapter.chapterNumber,
    title: chapter.title,
    chapterGoal: chapter.chapterGoal,
    conflict: chapter.conflict,
    characters: chapter.characters,
    keyEvents: chapter.keyEvents,
    revealedInfo: chapter.revealedInfo,
    foreshadowingPlan: chapter.foreshadowingPlan,
    endingHook: chapter.endingHook,
    notes: chapter.notes,
    status: chapter.status,
  };
}

function readError(error: unknown) {
  return error instanceof Error ? error.message : "阶段写作准备失败。";
}
