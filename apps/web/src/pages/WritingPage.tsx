import type { Project } from "../api/client";
import { ChapterEditor } from "../features/writing/ChapterEditor";
import { ChapterBatchPanel } from "../features/writing/ChapterBatchPanel";
import { ChapterNavigator } from "../features/writing/ChapterNavigator";
import { WritingInspector } from "../features/writing/WritingInspector";
import { useWritingWorkspace } from "../features/writing/use-writing-workspace";
import { useChapterBatches } from "../features/writing/use-chapter-batches";
import "../features/writing/writing.css";

type Props = {
  project: Project | null;
  onBackToProjects: () => void;
  onOpenPlanning: () => void;
  embedded?: boolean;
  stageId?: string;
  stagePlanId?: string;
};

export function WritingPage({ project, onBackToProjects, onOpenPlanning, embedded, stageId, stagePlanId }: Props) {
  if (!project)
    return (
      <section className="empty-state">
        <h2>未选择项目</h2>
        <button className="primary-action" onClick={onBackToProjects} type="button">
          返回项目列表
        </button>
      </section>
    );
  return (
    <WritingWorkspace
      embedded={embedded}
      project={project}
      stageId={stageId}
      stagePlanId={stagePlanId}
      onBackToProjects={onBackToProjects}
      onOpenPlanning={onOpenPlanning}
    />
  );
}

function WritingWorkspace({
  project,
  onBackToProjects,
  onOpenPlanning,
  embedded,
  stageId,
  stagePlanId,
}: {
  project: Project;
  onBackToProjects: () => void;
  onOpenPlanning: () => void;
  embedded?: boolean;
  stageId?: string;
  stagePlanId?: string;
}) {
  const workspace = useWritingWorkspace(project.localId, stageId, stagePlanId);
  const batches = useChapterBatches(project.localId, () => workspace.refresh());
  return (
    <section className={embedded ? "writing-page writing-page-embedded" : "writing-page"}>
      {!embedded && (
        <header className="writing-page-header">
          <div>
            <p>正文生产 · 自动保存与版本保护</p>
            <h2>{project.title} / 章节写作</h2>
            <span>自动保存，AI 每次生成独立新版本，作者确认后才更新长期记忆。</span>
          </div>
          <button className="ghost-action" onClick={onBackToProjects} type="button">
            返回项目列表
          </button>
        </header>
      )}
      {workspace.error && (
        <div className="form-error" role="alert">
          {workspace.error}
        </div>
      )}
      {workspace.chapters.length === 0 && (
        <div className="writing-prerequisite" role="status">
          <div>
            <strong>还没有可写章节</strong>
            <span>先批准一个章节规划，写作台会自动创建对应章节。</span>
          </div>
          <button className="secondary-action" onClick={onOpenPlanning} type="button">
            打开章节规划
          </button>
        </div>
      )}
      {workspace.chapters.length > 0 && (
        <ChapterBatchPanel
          batch={batches.batch}
          busy={batches.busy}
          chapters={workspace.chapters}
          error={batches.error}
          message={batches.message}
          onCancel={() => void batches.cancel()}
          onRetry={() => void batches.retry()}
          onSkip={() => void batches.skip()}
          onStart={(chapterIds, instruction) => void batches.start(chapterIds, instruction, workspace.selectedSkillIds)}
        />
      )}
      <div className="writing-layout">
        <ChapterNavigator
          chapters={workspace.chapters}
          selectedId={workspace.selectedId}
          onSelect={(id) => void workspace.selectChapter(id)}
        />
        <ChapterEditor
          chapter={workspace.selected}
          content={workspace.content}
          streamText={workspace.streamText}
          busy={workspace.busy}
          previewRevision={workspace.previewRevision}
          saveState={workspace.saveState}
          onChange={workspace.setContent}
          onGenerate={(value) => void workspace.generate(value)}
          onCancel={() => void workspace.cancel()}
          onApprove={() => void workspace.approve()}
          onReturnToCurrent={() => workspace.selectRevision(null)}
        />
        <WritingInspector
          plan={workspace.selectedPlan}
          revisions={workspace.revisions}
          candidates={workspace.candidates}
          currentRevisionId={workspace.selected?.currentRevisionId ?? null}
          viewedRevisionId={workspace.previewRevision?.localId ?? null}
          onRestore={(id) => void workspace.restore(id)}
          onSelectRevision={workspace.selectRevision}
          onReview={(id, accept) => void workspace.review(id, accept)}
          skills={workspace.skills}
        />
      </div>
    </section>
  );
}
