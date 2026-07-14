import { Save, WandSparkles } from "lucide-react";
import { useEffect, useState } from "react";
import {
  generateStagePlanning,
  getStagePlanning,
  saveStagePlanning,
  type Stage,
  type StagePlanning,
  type StagePlanningInput,
} from "../api/stages";

const blank: StagePlanningInput = {
  stageGoal: "",
  startState: "",
  endState: "",
  coreConflict: "",
  mainLine: "",
  mainCharacters: "",
  keyEvents: "",
  worldProgression: "",
  foreshadowingPlan: "",
  emotionCurve: "",
  styleGuide: "",
  endingHook: "",
  chapterCount: 0,
  notes: "",
  userInstruction: "",
  status: "draft",
};

const fields: Array<{ key: keyof StagePlanningInput; label: string; hint: string; wide?: boolean }> = [
  { key: "stageGoal", label: "阶段目标", hint: "这个阶段结束时，故事必须完成什么变化？" },
  { key: "coreConflict", label: "核心冲突", hint: "持续推动这个阶段的主要矛盾。" },
  { key: "startState", label: "起始状态", hint: "人物、局势和信息在阶段开始时的状态。" },
  { key: "endState", label: "结束状态", hint: "阶段完成后发生了哪些不可逆变化。" },
  { key: "mainLine", label: "故事推进与关键转折", hint: "主线如何推进，重要转折按顺序列出。", wide: true },
  { key: "mainCharacters", label: "人物推进", hint: "主要人物在这个阶段的目标、选择与变化。" },
  { key: "worldProgression", label: "世界观推进", hint: "本阶段新增或验证哪些世界信息。" },
  { key: "foreshadowingPlan", label: "伏笔安排", hint: "埋设、强化或回收哪些伏笔。" },
  { key: "emotionCurve", label: "节奏与情绪", hint: "整体节奏、压力变化和情绪曲线。" },
  { key: "styleGuide", label: "风格要求", hint: "叙事视角、语言密度、氛围等。" },
  { key: "endingHook", label: "高潮与结尾钩子", hint: "阶段高潮以及进入下一阶段的动力。" },
  { key: "keyEvents", label: "关键事件清单", hint: "需要发生的关键事件，可后续拆成章节。", wide: true },
  { key: "notes", label: "补充笔记", hint: "暂不属于其他字段但需要保留的约束。", wide: true },
];

export function StagePlanningPage({ stage }: { stage: Stage }) {
  const [draft, setDraft] = useState<StagePlanningInput>(blank);
  const [instruction, setInstruction] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    void getStagePlanning(stage.localId)
      .then((plan) => {
        if (plan) setDraft(strip(plan));
      })
      .catch((reason: unknown) => setError(readError(reason)));
  }, [stage.localId]);

  async function generate() {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const plan = await generateStagePlanning(stage.localId, instruction);
      setDraft(strip(plan));
      setNotice("已根据阶段对话、已确认背景和本次补充生成规划。你可以继续修改。");
    } catch (reason: unknown) {
      setError(readError(reason));
    } finally {
      setBusy(false);
    }
  }

  async function save() {
    setBusy(true);
    setError(null);
    try {
      setDraft(strip(await saveStagePlanning(stage.localId, { ...draft, userInstruction: instruction })));
      setNotice("阶段规划已保存。");
    } catch (reason: unknown) {
      setError(readError(reason));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="stage-planning-page">
      <div className="stage-section-heading">
        <div>
          <h3>阶段规划</h3>
          <p>规划与创作对话分开；生成时会读取当前阶段对话和已确认背景。</p>
        </div>
      </div>
      <div className="stage-form-card stage-planning-actions">
        <label>
          本次额外补充
          <textarea
            className="stage-extra-instruction"
            placeholder="例如：中段增加一次误判，结尾保留开放悬念。"
            rows={3}
            value={instruction}
            onChange={(event) => setInstruction(event.target.value)}
          />
        </label>
        <button className="primary-action" disabled={busy} onClick={() => void generate()} type="button">
          <WandSparkles size={16} /> {draft.stageGoal ? "重新生成" : "生成规划"}
        </button>
      </div>
      {error && (
        <div className="error-banner" role="alert">
          {error}
        </div>
      )}
      {notice && (
        <div className="conversation-extraction-notice" role="status">
          {notice}
        </div>
      )}
      <div className="stage-form-card stage-form-grid">
        {fields.map((field) => (
          <label className={field.wide ? "wide" : ""} key={field.key}>
            {field.label}
            <textarea
              rows={field.wide ? 5 : 3}
              placeholder={field.hint}
              value={String(draft[field.key] ?? "")}
              onChange={(event) => setDraft({ ...draft, [field.key]: event.target.value })}
            />
          </label>
        ))}
        <label>
          预计章节数
          <input
            min={0}
            type="number"
            value={draft.chapterCount}
            onChange={(event) => setDraft({ ...draft, chapterCount: Number(event.target.value) })}
          />
        </label>
        <label>
          状态
          <select
            value={draft.status}
            onChange={(event) => setDraft({ ...draft, status: event.target.value as StagePlanningInput["status"] })}
          >
            <option value="draft">草稿</option>
            <option value="approved">已确认</option>
            <option value="completed">已完成</option>
          </select>
        </label>
        <button className="primary-action" disabled={busy} onClick={() => void save()} type="button">
          <Save size={16} /> 保存规划
        </button>
      </div>
    </div>
  );
}

function strip(plan: StagePlanning): StagePlanningInput {
  return Object.fromEntries(
    Object.keys(blank).map((key) => [key, plan[key as keyof typeof plan] ?? blank[key as keyof StagePlanningInput]]),
  ) as StagePlanningInput;
}
function readError(error: unknown) {
  return error instanceof Error ? error.message : "阶段规划处理失败。";
}
