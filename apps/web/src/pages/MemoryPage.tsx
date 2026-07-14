import { ArrowLeft, Save } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import type { Project } from "../api/client";
import {
  createCanon,
  createCharacter,
  createRelationship,
  createThread,
  deleteCanon,
  deleteCharacter,
  deleteRelationship,
  deleteThread,
  getPlanning,
  listCanon,
  listCharacters,
  listRelationships,
  listThreads,
  savePlanning,
  updateCanon,
  updateCharacter,
  updateRelationship,
  updateThread,
  type CanonEntry,
  type Character,
  type Planning,
  type Relationship,
  type StoryThread,
} from "../api/memory";
import { ConfirmDialog } from "../components/ConfirmDialog";
import {
  MemoryCollectionCard,
  MemoryCollectionView,
  type MemoryDisplayItem,
} from "../features/memory/MemoryCollection";
import { MemoryItemDialog, type MemoryEntity, type MemoryKind } from "../features/memory/MemoryItemDialog";
import "../features/memory/memory.css";

type Props = { project: Project | null; onBackToDashboard: () => void };
type DialogState = { kind: MemoryKind; initial: MemoryEntity | null } | null;
type DeleteTarget = { kind: MemoryKind; id: string; title: string } | null;

const blankPlanning = {
  oneSentenceSummary: "",
  sellingPoints: "",
  mainConflict: "",
  protagonistGoal: "",
  antagonistOrObstacle: "",
  tone: "",
  targetReaders: "",
  narrativePerspective: "",
  paceNotes: "",
  endingDirection: "",
  contentProhibitions: "",
  extraNotes: "",
};

export function MemoryPage({ project, onBackToDashboard }: Props) {
  const [planning, setPlanning] = useState<Record<string, string>>(blankPlanning);
  const [canon, setCanon] = useState<CanonEntry[]>([]);
  const [characters, setCharacters] = useState<Character[]>([]);
  const [relationships, setRelationships] = useState<Relationship[]>([]);
  const [threads, setThreads] = useState<StoryThread[]>([]);
  const [activeCollection, setActiveCollection] = useState<MemoryKind | null>(null);
  const [dialog, setDialog] = useState<DialogState>(null);
  const [deleteTarget, setDeleteTarget] = useState<DeleteTarget>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    if (!project) return;
    const [nextPlanning, nextCanon, nextCharacters, nextRelationships, nextThreads] = await Promise.all([
      getPlanning(project.localId),
      listCanon(project.localId),
      listCharacters(project.localId),
      listRelationships(project.localId),
      listThreads(project.localId),
    ]);
    setPlanning({ ...blankPlanning, ...((nextPlanning as Planning | null) ?? {}) } as Record<string, string>);
    setCanon(nextCanon);
    setCharacters(nextCharacters);
    setRelationships(nextRelationships);
    setThreads(nextThreads);
  }

  useEffect(() => {
    void load().catch((reason) => setError(readError(reason, "读取作品企划失败")));
  }, [project?.localId]);

  const displays = useMemo(
    () => ({
      canon: canon.map((item) => displayCanon(item)),
      character: characters.map((item) => displayCharacter(item)),
      thread: threads.map((item) => displayThread(item)),
      relationship: relationships.map((item) => displayRelationship(item, characters)),
    }),
    [canon, characters, relationships, threads],
  );

  if (!project)
    return (
      <section className="empty-state">
        <h2>未选择项目</h2>
        <button className="primary-action" onClick={onBackToDashboard} type="button">
          返回项目控制台
        </button>
      </section>
    );

  const projectId = project.localId;

  async function saveProjectPlanning() {
    await runMutation(async () => {
      setPlanning((await savePlanning(projectId, planning)) as Record<string, string>);
    });
  }

  function openCreate(kind: MemoryKind) {
    if (kind === "relationship" && characters.length < 2) {
      setError("至少需要两个人物，才能新增人物关系。");
      return;
    }
    setDialog({ kind, initial: null });
  }

  function openEdit(kind: MemoryKind, id: string) {
    const initial = entities(kind).find((item) => item.localId === id) ?? null;
    if (initial) setDialog({ kind, initial });
  }

  async function saveItem(form: FormData) {
    if (!dialog) return;
    await runMutation(async () => {
      const initial = dialog.initial;
      if (dialog.kind === "canon") {
        const previous = initial as CanonEntry | null;
        const payload = {
          name: formText(form, "name"),
          category: formText(form, "category"),
          summary: formText(form, "summary"),
          content: formText(form, "content"),
          status: previous?.status ?? "approved",
          importance: previous?.importance ?? 50,
        } satisfies Omit<CanonEntry, "localId">;
        await (previous ? updateCanon(previous.localId, payload) : createCanon(projectId, payload));
      } else if (dialog.kind === "character") {
        const previous = initial as Character | null;
        const payload = {
          name: formText(form, "name"),
          aliases: previous?.aliases ?? [],
          roleType: formText(form, "roleType"),
          summary: formText(form, "summary"),
          coreGoal: formText(form, "coreGoal"),
          conflict: formText(form, "conflict"),
          growthArc: formText(form, "growthArc"),
          secretOrTwist: formText(form, "secretOrTwist"),
          extraNotes: formText(form, "extraNotes"),
          status: previous?.status ?? "approved",
          importance: previous?.importance ?? 50,
        } satisfies Omit<Character, "localId">;
        await (previous ? updateCharacter(previous.localId, payload) : createCharacter(projectId, payload));
      } else if (dialog.kind === "thread") {
        const previous = initial as StoryThread | null;
        const payload = {
          type: formText(form, "type") as StoryThread["type"],
          title: formText(form, "title"),
          description: formText(form, "description"),
          status: formText(form, "status") as StoryThread["status"],
          importance: previous?.importance ?? 50,
        } satisfies Omit<StoryThread, "localId">;
        await (previous ? updateThread(previous.localId, payload) : createThread(projectId, payload));
      } else {
        const previous = initial as Relationship | null;
        const payload = {
          fromCharacterId: formText(form, "from"),
          toCharacterId: formText(form, "to"),
          relationshipType: formText(form, "type"),
          description: formText(form, "description"),
          status: previous?.status ?? "approved",
        } satisfies Omit<Relationship, "localId">;
        await (previous ? updateRelationship(previous.localId, payload) : createRelationship(projectId, payload));
      }
      await load();
      setDialog(null);
    });
  }

  async function confirmDelete() {
    if (!deleteTarget) return;
    await runMutation(async () => {
      if (deleteTarget.kind === "canon") await deleteCanon(deleteTarget.id);
      if (deleteTarget.kind === "character") await deleteCharacter(deleteTarget.id);
      if (deleteTarget.kind === "thread") await deleteThread(deleteTarget.id);
      if (deleteTarget.kind === "relationship") await deleteRelationship(deleteTarget.id);
      await load();
      setDeleteTarget(null);
    });
  }

  async function runMutation(action: () => Promise<void>) {
    setBusy(true);
    setError(null);
    try {
      await action();
    } catch (reason) {
      setError(readError(reason, "操作失败"));
    } finally {
      setBusy(false);
    }
  }

  function entities(kind: MemoryKind): MemoryEntity[] {
    return { canon, character: characters, thread: threads, relationship: relationships }[kind];
  }

  function askDelete(kind: MemoryKind, id: string) {
    const item = displays[kind].find((candidate) => candidate.id === id);
    if (item) setDeleteTarget({ kind, id, title: item.title });
  }

  if (activeCollection) {
    return (
      <section className="memory-page">
        {error && (
          <div className="form-error" role="alert">
            {error}
          </div>
        )}
        <MemoryCollectionView
          items={displays[activeCollection]}
          onAdd={() => openCreate(activeCollection)}
          onBack={() => setActiveCollection(null)}
          onDelete={(id) => askDelete(activeCollection, id)}
          onEdit={(id) => openEdit(activeCollection, id)}
          title={collectionLabels[activeCollection]}
        />
        {renderOverlays()}
      </section>
    );
  }

  function renderOverlays() {
    return (
      <>
        {dialog && (
          <MemoryItemDialog
            busy={busy}
            characters={characters}
            error={error}
            initial={dialog.initial}
            kind={dialog.kind}
            onCancel={() => setDialog(null)}
            onSubmit={(form) => void saveItem(form)}
          />
        )}
        <ConfirmDialog
          busy={busy}
          confirmLabel="直接删除"
          description={`“${deleteTarget?.title ?? ""}”删除后无法恢复。`}
          onCancel={() => setDeleteTarget(null)}
          onConfirm={() => void confirmDelete()}
          open={Boolean(deleteTarget)}
          title="确认直接删除？"
        />
      </>
    );
  }

  return (
    <section className="memory-page">
      <button className="memory-back-button" onClick={onBackToDashboard} type="button">
        <ArrowLeft aria-hidden size={16} /> 返回项目控制台
      </button>
      <header className="memory-header">
        <div>
          <p>整本小说</p>
          <h2>作品企划</h2>
          <span>集中维护作品企划、故事主线、主要人物、世界观和人物关系。</span>
        </div>
      </header>
      {error && (
        <div className="form-error" role="alert">
          {error}
        </div>
      )}
      <section className="memory-card memory-plan-card">
        <div className="section-heading">
          <div>
            <span>项目核心</span>
            <h3>作品企划</h3>
          </div>
          <button className="primary-action" disabled={busy} onClick={() => void saveProjectPlanning()} type="button">
            <Save aria-hidden size={15} /> 保存企划
          </button>
        </div>
        <div className="planning-grid">
          {Object.entries(planning)
            .filter(([key]) => key in blankPlanning)
            .map(([key, value]) => (
              <label key={key}>
                {planningLabel(key)}
                <textarea
                  value={value ?? ""}
                  onChange={(event) => setPlanning({ ...planning, [key]: event.target.value })}
                />
              </label>
            ))}
        </div>
      </section>
      <div className="memory-columns">
        {(Object.keys(collectionLabels) as MemoryKind[]).map((kind) => (
          <MemoryCollectionCard
            key={kind}
            items={displays[kind]}
            onAdd={() => openCreate(kind)}
            onDelete={(id) => askDelete(kind, id)}
            onEdit={(id) => openEdit(kind, id)}
            onViewAll={() => setActiveCollection(kind)}
            title={collectionLabels[kind]}
          />
        ))}
      </div>
      {renderOverlays()}
    </section>
  );
}

const collectionLabels = { canon: "世界观", character: "人物", thread: "故事线", relationship: "人物关系" };
const threadTypeLabels: Record<StoryThread["type"], string> = {
  main: "主线",
  subplot: "支线",
  foreshadowing: "伏笔",
  promise: "叙事承诺",
};
function displayCanon(item: CanonEntry): MemoryDisplayItem {
  return { id: item.localId, title: item.name, meta: item.category, description: item.summary || item.content };
}
function displayCharacter(item: Character): MemoryDisplayItem {
  return { id: item.localId, title: item.name, meta: item.roleType || "人物", description: item.summary };
}
function displayThread(item: StoryThread): MemoryDisplayItem {
  return {
    id: item.localId,
    title: item.title,
    meta: `${threadTypeLabels[item.type]} · ${item.status}`,
    description: item.description,
  };
}
function displayRelationship(item: Relationship, characters: Character[]): MemoryDisplayItem {
  const from = characters.find((entry) => entry.localId === item.fromCharacterId)?.name ?? "未知人物";
  const to = characters.find((entry) => entry.localId === item.toCharacterId)?.name ?? "未知人物";
  return {
    id: item.localId,
    title: `${from} · ${item.relationshipType} · ${to}`,
    meta: "人物关系",
    description: item.description,
  };
}
function formText(form: FormData, key: string) {
  return String(form.get(key) ?? "").trim();
}
function readError(reason: unknown, fallback: string) {
  return reason instanceof Error ? reason.message : fallback;
}
function planningLabel(key: string) {
  return (
    (
      {
        oneSentenceSummary: "一句话简介",
        sellingPoints: "核心卖点",
        mainConflict: "主线冲突",
        protagonistGoal: "主角目标",
        antagonistOrObstacle: "主要阻力",
        tone: "故事基调",
        targetReaders: "目标读者",
        narrativePerspective: "叙事约束",
        paceNotes: "节奏说明",
        endingDirection: "结局方向",
        contentProhibitions: "内容禁止事项",
        extraNotes: "额外说明",
      } as Record<string, string>
    )[key] ?? key
  );
}
