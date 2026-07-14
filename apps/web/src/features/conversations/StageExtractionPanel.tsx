import { Layers3, WandSparkles } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import {
  acceptStageExtractedItems,
  createStageExtraction,
  listStageExtractedItems,
  rejectExtractedItem,
  updateExtractedItem,
  type ExtractedItem,
} from "../../api/extractions";
import type { Stage } from "../../api/stages";
import { ConversationExtractionCandidate } from "./ConversationExtractionCandidate";

type Props = {
  busy: boolean;
  conversationId: string;
  messageCount: number;
  stage: Stage;
};

export function StageExtractionPanel({ busy: parentBusy, conversationId, messageCount, stage }: Props) {
  const [items, setItems] = useState<ExtractedItem[]>([]);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void listStageExtractedItems(stage.localId)
      .then(setItems)
      .catch((reason: unknown) => setError(readError(reason)));
  }, [conversationId, stage.localId]);

  const pending = useMemo(
    () => items.filter((item) => item.status === "pending" && item.sourceConversationIds.includes(conversationId)),
    [conversationId, items],
  );

  async function extract() {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const created = await createStageExtraction(stage.localId, [conversationId]);
      setItems((current) => [...created, ...current]);
      setNotice(`已提炼 ${created.length} 条阶段背景，请确认后写入背景管理。`);
    } catch (reason: unknown) {
      setError(readError(reason));
    } finally {
      setBusy(false);
    }
  }

  async function accept(item: ExtractedItem, draft: CandidateDraft) {
    setBusy(true);
    setError(null);
    try {
      await updateExtractedItem(item.localId, draft);
      const [accepted] = await acceptStageExtractedItems(stage.localId, [item.localId]);
      setItems((current) => replaceItem(current, accepted));
      setNotice("已写入当前阶段的背景管理。");
    } catch (reason: unknown) {
      setError(readError(reason));
    } finally {
      setBusy(false);
    }
  }

  async function reject(item: ExtractedItem) {
    setBusy(true);
    try {
      const rejected = await rejectExtractedItem(item.localId);
      setItems((current) => replaceItem(current, rejected));
    } catch (reason: unknown) {
      setError(readError(reason));
    } finally {
      setBusy(false);
    }
  }

  const disabled = parentBusy || busy || messageCount === 0;
  return (
    <aside className="conversation-inspector stage-conversation-inspector" aria-label="当前阶段信息与背景提炼">
      <section>
        <span className="inspector-eyebrow">阶段 {stage.stageNumber}</span>
        <h2>{stage.name}</h2>
        <p>{stage.summary || "这个阶段还没有摘要。"}</p>
        <div className="stage-inspector-stat">
          <Layers3 size={16} aria-hidden="true" />
          <span>已确认 {stage.backgroundCount} 条背景</span>
        </div>
      </section>
      <section className="conversation-extraction-panel">
        <div className="inspector-section-heading">
          <div>
            <span className="inspector-eyebrow">当前对话</span>
            <h3>提炼阶段背景</h3>
          </div>
        </div>
        <p>只提炼世界观、规则、伏笔、人物、风格和笔记，不在对话中生成规划。</p>
        <button
          className="primary-action extraction-primary"
          disabled={disabled}
          onClick={() => void extract()}
          type="button"
        >
          <WandSparkles size={16} aria-hidden="true" />
          AI 提炼背景
        </button>
        {error && (
          <p className="conversation-extraction-error" role="alert">
            {error}
          </p>
        )}
        {notice && (
          <p className="conversation-extraction-notice" role="status">
            {notice}
          </p>
        )}
        {pending.length > 0 && (
          <div className="conversation-extraction-candidates">
            {pending.map((item) => (
              <ConversationExtractionCandidate
                busy={disabled}
                item={item}
                key={item.localId}
                onAccept={accept}
                onReject={reject}
              />
            ))}
          </div>
        )}
      </section>
    </aside>
  );
}

type CandidateDraft = Pick<ExtractedItem, "title" | "category" | "summary" | "content">;
function replaceItem(items: ExtractedItem[], updated?: ExtractedItem) {
  return updated ? items.map((item) => (item.localId === updated.localId ? updated : item)) : items;
}
function readError(error: unknown) {
  return error instanceof Error ? error.message : "阶段背景提炼失败。";
}
