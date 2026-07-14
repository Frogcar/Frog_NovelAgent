import { Plus, Trash2 } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import {
  archiveStageBackground,
  createStageBackground,
  listStageBackgrounds,
  type Stage,
  type StageBackground,
  type StageBackgroundCategory,
} from "../api/stages";

const categories: Array<{ key: StageBackgroundCategory | "all"; label: string }> = [
  { key: "all", label: "全部" },
  { key: "worldview", label: "世界观" },
  { key: "rule", label: "规则" },
  { key: "foreshadowing", label: "伏笔" },
  { key: "character", label: "人物" },
  { key: "style", label: "风格" },
  { key: "note", label: "笔记" },
];

export function StageBackgroundPage({ stage }: { stage: Stage }) {
  const [items, setItems] = useState<StageBackground[]>([]);
  const [category, setCategory] = useState<StageBackgroundCategory | "all">("all");
  const [showForm, setShowForm] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [draft, setDraft] = useState({ name: "", category: "note" as StageBackgroundCategory, content: "" });

  useEffect(() => {
    void load();
  }, [stage.localId]);
  const visible = useMemo(
    () => (category === "all" ? items : items.filter((item) => item.category === category)),
    [category, items],
  );

  async function load() {
    try {
      setItems(await listStageBackgrounds(stage.localId));
      setError(null);
    } catch (reason: unknown) {
      setError(readError(reason));
    }
  }

  async function create() {
    if (!draft.name.trim()) return;
    setBusy(true);
    try {
      const created = await createStageBackground(stage.localId, {
        name: draft.name.trim(),
        category: draft.category,
        summary: "",
        content: draft.content.trim(),
        status: "approved",
        importance: 50,
      });
      setItems((current) => [created, ...current]);
      setDraft({ name: "", category: "note", content: "" });
      setShowForm(false);
    } catch (reason: unknown) {
      setError(readError(reason));
    } finally {
      setBusy(false);
    }
  }

  async function archive(id: string) {
    setBusy(true);
    try {
      await archiveStageBackground(id);
      setItems((current) => current.filter((item) => item.localId !== id));
    } catch (reason: unknown) {
      setError(readError(reason));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="stage-background-page">
      <div className="stage-section-heading">
        <div>
          <h3>阶段背景</h3>
          <p>AI 提炼后会进入这里，你也可以手动添加和整理。</p>
        </div>
        <button className="primary-action" onClick={() => setShowForm((value) => !value)} type="button">
          <Plus size={16} /> 手动添加
        </button>
      </div>
      <div className="background-toolbar">
        {categories.map((item) => (
          <button
            className={category === item.key ? "active" : ""}
            key={item.key}
            onClick={() => setCategory(item.key)}
            type="button"
          >
            {item.label}
          </button>
        ))}
      </div>
      {showForm && (
        <div className="stage-form-card stage-form-grid">
          <label>
            标题
            <input value={draft.name} onChange={(event) => setDraft({ ...draft, name: event.target.value })} />
          </label>
          <label>
            类型
            <select
              value={draft.category}
              onChange={(event) => setDraft({ ...draft, category: event.target.value as StageBackgroundCategory })}
            >
              {categories.slice(1).map((item) => (
                <option key={item.key} value={item.key}>
                  {item.label}
                </option>
              ))}
            </select>
          </label>
          <label className="wide">
            内容
            <textarea
              rows={4}
              value={draft.content}
              onChange={(event) => setDraft({ ...draft, content: event.target.value })}
            />
          </label>
          <button
            className="primary-action"
            disabled={busy || !draft.name.trim()}
            onClick={() => void create()}
            type="button"
          >
            保存背景
          </button>
        </div>
      )}
      {error && (
        <p className="error-banner" role="alert">
          {error}
        </p>
      )}
      <div className="background-grid">
        {visible.map((item) => (
          <article className="background-card" key={item.localId}>
            <header>
              <span>{categoryLabel(item.category)}</span>
              <button
                aria-label={`删除${item.name}`}
                className="icon-button"
                disabled={busy}
                onClick={() => void archive(item.localId)}
                type="button"
              >
                <Trash2 size={15} />
              </button>
            </header>
            <h4>{item.name}</h4>
            <p>{item.content || item.summary || "暂无详细内容"}</p>
          </article>
        ))}
      </div>
      {!visible.length && (
        <div className="empty-state">
          <h3>这一类还没有背景</h3>
          <p>可从阶段对话提炼，也可以手动添加。</p>
        </div>
      )}
    </div>
  );
}

function categoryLabel(category: StageBackgroundCategory) {
  return categories.find((item) => item.key === category)?.label ?? category;
}
function readError(error: unknown) {
  return error instanceof Error ? error.message : "读取阶段背景失败。";
}
