import {
  ArrowLeft,
  ArrowRight,
  BookOpenText,
  Check,
  MessageSquareText,
  Pencil,
  Plus,
  Sparkles,
  Users,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import type { Project } from "../api/client";
import { getPlanning, listCanon, listCharacters, listThreads } from "../api/memory";
import { listProjectSkills, listSkills, replaceProjectSkills, type Skill } from "../api/skills";
import { createStage, listStages, updateStage, type Stage, type StageInput } from "../api/stages";
import "../features/projects/project-dashboard.css";

type Props = {
  onBackToProjects: () => void;
  onOpenConversation: () => void;
  onOpenProjectPlanning: () => void;
  onOpenStage: (stageId: string) => void;
  project: Project | null;
};

const emptyStage: StageInput = {
  name: "",
  summary: "",
  coreTask: "",
  expectedChapterCount: 0,
  transitionFrom: "",
  transitionTo: "",
  status: "draft",
};

export function ProjectDashboardPage({
  onBackToProjects,
  onOpenConversation,
  onOpenProjectPlanning,
  onOpenStage,
  project,
}: Props) {
  const [stages, setStages] = useState<Stage[]>([]);
  const [skills, setSkills] = useState<Skill[]>([]);
  const [selectedSkillIds, setSelectedSkillIds] = useState<string[]>([]);
  const [counts, setCounts] = useState({ plan: 0, threads: 0, characters: 0, worldview: 0 });
  const [stageDraft, setStageDraft] = useState<StageInput>(emptyStage);
  const [editingStageId, setEditingStageId] = useState<string | null>(null);
  const [showStageForm, setShowStageForm] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!project) return;
    void Promise.all([
      listStages(project.localId),
      listSkills(true),
      listProjectSkills(project.localId),
      getPlanning(project.localId),
      listThreads(project.localId),
      listCharacters(project.localId),
      listCanon(project.localId),
    ])
      .then(([nextStages, allSkills, projectSkills, planning, threads, characters, canon]) => {
        setStages(nextStages);
        setSkills(allSkills);
        setSelectedSkillIds(projectSkills.map((item) => item.localId));
        setCounts({
          plan: planning ? 1 : 0,
          threads: threads.length,
          characters: characters.length,
          worldview: canon.filter((item) => item.category === "worldview").length,
        });
      })
      .catch((reason: unknown) => setError(readError(reason)));
  }, [project]);

  const progress = useMemo(() => {
    const completed = [
      counts.plan > 0,
      counts.threads > 0,
      counts.characters > 0,
      counts.worldview > 0,
      stages.length > 0,
    ].filter(Boolean).length;
    return Math.round((completed / 5) * 100);
  }, [counts, stages.length]);

  if (!project)
    return (
      <section className="empty-state">
        <h2>未选择项目</h2>
        <button className="primary-action" onClick={onBackToProjects} type="button">
          返回项目列表
        </button>
      </section>
    );
  const projectId = project.localId;

  async function toggleSkill(skillId: string) {
    const next = selectedSkillIds.includes(skillId)
      ? selectedSkillIds.filter((id) => id !== skillId)
      : [...selectedSkillIds, skillId];
    setBusy(true);
    try {
      setSelectedSkillIds((await replaceProjectSkills(projectId, next)).map((item) => item.localId));
    } catch (reason: unknown) {
      setError(readError(reason));
    } finally {
      setBusy(false);
    }
  }

  async function saveStage() {
    if (!stageDraft.name.trim()) return;
    setBusy(true);
    try {
      const saved = editingStageId
        ? await updateStage(editingStageId, stageDraft)
        : await createStage(projectId, stageDraft);
      setStages((current) =>
        editingStageId ? current.map((item) => (item.localId === saved.localId ? saved : item)) : [...current, saved],
      );
      setStageDraft(emptyStage);
      setEditingStageId(null);
      setShowStageForm(false);
    } catch (reason: unknown) {
      setError(readError(reason));
    } finally {
      setBusy(false);
    }
  }

  function editStage(stage: Stage) {
    setEditingStageId(stage.localId);
    setStageDraft({
      stageNumber: stage.stageNumber,
      name: stage.name,
      summary: stage.summary,
      coreTask: stage.coreTask,
      expectedChapterCount: stage.expectedChapterCount,
      transitionFrom: stage.transitionFrom,
      transitionTo: stage.transitionTo,
      status: stage.status,
    });
    setShowStageForm(true);
  }

  return (
    <section className="project-console">
      <header className="project-console-hero">
        <div>
          <button className="console-back" onClick={onBackToProjects} type="button">
            <ArrowLeft aria-hidden size={16} />
            返回项目列表
          </button>
          <h2>{project.title}</h2>
          <p>{project.summary || "从项目对话开始，逐步沉淀整本小说的核心内容。"}</p>
        </div>
        <button className="hero-action" onClick={onOpenConversation} type="button">
          <MessageSquareText size={17} /> 进入项目对话
        </button>
      </header>

      {error && (
        <div className="error-banner" role="alert">
          {error}
        </div>
      )}
      <div className="console-progress-row">
        <section className="console-progress-card">
          <div>
            <div>
              <span>项目准备度</span>
              <h3>{progress}%</h3>
            </div>
            <p>{projectState(progress)}</p>
          </div>
          <div className="console-progress-track">
            <i style={{ width: `${progress}%` }} />
          </div>
          <div className="console-milestones">
            <Milestone ready={counts.plan > 0} label="作品企划" />
            <Milestone ready={counts.threads > 0} label="故事主线" />
            <Milestone ready={counts.characters > 0} label="主要人物" />
            <Milestone ready={counts.worldview > 0} label="世界观" />
            <Milestone ready={stages.length > 0} label="阶段" />
          </div>
        </section>
        <section className="project-skill-card">
          <div>
            <span>项目 Skill</span>
            <h3>{selectedSkillIds.length ? `已启用 ${selectedSkillIds.length} 个` : "未启用"}</h3>
            <p>在项目级选择，所有阶段自动继承。</p>
          </div>
          <div className="project-skill-list">
            {skills.length ? (
              skills.map((skill) => (
                <label key={skill.localId}>
                  <input
                    checked={selectedSkillIds.includes(skill.localId)}
                    disabled={busy}
                    onChange={() => void toggleSkill(skill.localId)}
                    type="checkbox"
                  />
                  <span>{skill.name}</span>
                  {selectedSkillIds.includes(skill.localId) && <Check size={14} />}
                </label>
              ))
            ) : (
              <small>请先在 Skill 管理中导入并启用 Skill。</small>
            )}
          </div>
        </section>
      </div>

      <div className="project-content-grid">
        <ContentCard
          icon={<Sparkles size={18} />}
          label="作品企划"
          value={counts.plan ? "已建立" : "待提炼"}
          onClick={onOpenProjectPlanning}
        />
        <ContentCard
          icon={<BookOpenText size={18} />}
          label="故事主线"
          value={`${counts.threads} 条`}
          onClick={onOpenProjectPlanning}
        />
        <ContentCard
          icon={<Users size={18} />}
          label="主要人物"
          value={`${counts.characters} 位`}
          onClick={onOpenProjectPlanning}
        />
        <ContentCard
          icon={<BookOpenText size={18} />}
          label="世界观"
          value={`${counts.worldview} 条`}
          onClick={onOpenProjectPlanning}
        />
      </div>

      <section className="project-stages-section">
        <div className="stage-section-heading">
          <div>
            <span>小说结构</span>
            <h3>阶段管理</h3>
            <p>每个阶段拥有独立对话、背景、规划和写作空间。</p>
          </div>
          <button
            className="secondary-action"
            onClick={() => {
              setEditingStageId(null);
              setStageDraft(emptyStage);
              setShowStageForm(true);
            }}
            type="button"
          >
            <Plus size={16} /> 添加阶段
          </button>
        </div>
        {showStageForm && (
          <StageEditor
            busy={busy}
            draft={stageDraft}
            editing={Boolean(editingStageId)}
            onCancel={() => setShowStageForm(false)}
            onChange={setStageDraft}
            onSave={() => void saveStage()}
          />
        )}
        <div className="project-stage-list">
          {stages.map((stage, index) => (
            <StageCard
              key={stage.localId}
              stage={stage}
              first={index === 0}
              onEdit={() => editStage(stage)}
              onOpen={() => onOpenStage(stage.localId)}
            />
          ))}
          {!stages.length && (
            <div className="project-stage-empty">
              <strong>还没有阶段</strong>
              <p>先在项目对话中提炼整本书内容，也可以手动添加上、中、下等阶段。</p>
            </div>
          )}
        </div>
      </section>
    </section>
  );
}

function Milestone({ label, ready }: { label: string; ready: boolean }) {
  return (
    <span className={ready ? "ready" : ""}>
      {ready && <Check size={12} />}
      {label}
    </span>
  );
}
function ContentCard({
  icon,
  label,
  onClick,
  value,
}: {
  icon: React.ReactNode;
  label: string;
  onClick: () => void;
  value: string;
}) {
  return (
    <button className="project-content-card" onClick={onClick} type="button">
      <span>
        {icon}
        {label}
      </span>
      <strong>{value}</strong>
      <ArrowRight size={17} />
    </button>
  );
}
function StageCard({
  first,
  onEdit,
  onOpen,
  stage,
}: {
  first: boolean;
  onEdit: () => void;
  onOpen: () => void;
  stage: Stage;
}) {
  return (
    <article className="project-stage-card">
      <div className="stage-index">
        <span>{String(stage.stageNumber).padStart(2, "0")}</span>
        {!first && <i />}
      </div>
      <div className="stage-card-main">
        <div>
          <span>{stage.status === "active" ? "进行中" : stage.status === "completed" ? "已完成" : "准备中"}</span>
          <h4>{stage.name}</h4>
          <p>{stage.summary || stage.coreTask || "尚未补充阶段摘要。"}</p>
        </div>
        <div className="stage-card-stats">
          <span>{stage.backgroundCount} 背景</span>
          <span>{stage.conversationCount} 对话</span>
          <span>{stage.planningReady ? "规划已生成" : "规划待生成"}</span>
        </div>
      </div>
      <div className="stage-card-actions">
        <button className="stage-edit-action" onClick={onEdit} type="button">
          <Pencil aria-hidden size={14} />
          编辑
        </button>
        <button className="primary-action" onClick={onOpen} type="button">
          进入阶段 <ArrowRight size={15} />
        </button>
      </div>
    </article>
  );
}
function StageEditor({
  busy,
  draft,
  editing,
  onCancel,
  onChange,
  onSave,
}: {
  busy: boolean;
  draft: StageInput;
  editing: boolean;
  onCancel: () => void;
  onChange: (value: StageInput) => void;
  onSave: () => void;
}) {
  return (
    <div className="stage-editor">
      <label>
        阶段名称
        <input
          placeholder="例如：上部·离开故乡"
          value={draft.name}
          onChange={(event) => onChange({ ...draft, name: event.target.value })}
        />
      </label>
      <label>
        预计章节
        <input
          min={0}
          type="number"
          value={draft.expectedChapterCount}
          onChange={(event) => onChange({ ...draft, expectedChapterCount: Number(event.target.value) })}
        />
      </label>
      <label className="wide">
        阶段摘要
        <textarea
          rows={3}
          value={draft.summary}
          onChange={(event) => onChange({ ...draft, summary: event.target.value })}
        />
      </label>
      <label className="wide">
        核心任务
        <textarea
          rows={2}
          value={draft.coreTask}
          onChange={(event) => onChange({ ...draft, coreTask: event.target.value })}
        />
      </label>
      <div className="stage-editor-actions">
        <button onClick={onCancel} type="button">
          取消
        </button>
        <button className="primary-action" disabled={busy || !draft.name.trim()} onClick={onSave} type="button">
          {editing ? "保存修改" : "创建阶段"}
        </button>
      </div>
    </div>
  );
}
function projectState(progress: number) {
  if (progress === 100) return "项目框架已完整，可以进入阶段创作。";
  if (progress >= 60) return "核心内容正在成形，继续补齐阶段。";
  return "从项目对话开始沉淀整本小说。";
}
function readError(error: unknown) {
  return error instanceof Error ? error.message : "读取项目控制台失败。";
}
