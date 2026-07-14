import { WandSparkles } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import {
  acceptExtractedItems,
  createExtraction,
  listExtractedItems,
  rejectExtractedItem,
  updateExtractedItem,
  type ExtractedItem,
  type ExtractionType,
} from "../../api/extractions";
import { ConversationExtractionCandidate } from "./ConversationExtractionCandidate";

type ConversationExtractionPanelProps = {
  conversationId: string;
  disabled: boolean;
  messageCount: number;
  projectId: string;
};

export function ConversationExtractionPanel({
  conversationId,
  disabled,
  messageCount,
  projectId,
}: ConversationExtractionPanelProps) {
  const [items, setItems] = useState<ExtractedItem[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setError(null);
    setNotice(null);
    void listExtractedItems(projectId)
      .then((next) => {
        if (active) setItems(next);
      })
      .catch((reason: unknown) => {
        if (active) setError(readError(reason, "读取当前会话的提炼候选失败"));
      });
    return () => {
      active = false;
    };
  }, [conversationId, projectId]);

  const pending = useMemo(
    () => items.filter((item) => item.status === "pending" && item.sourceConversationIds.includes(conversationId)),
    [conversationId, items],
  );

  async function extract(type: ExtractionType, label: string) {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const created = await createExtraction(projectId, type, [conversationId]);
      setItems((current) => [...created, ...current]);
      setNotice(`已生成 ${created.length} 条${label}候选，请确认后再写入项目。`);
    } catch (reason: unknown) {
      setError(readError(reason, `${label}提炼失败`));
    } finally {
      setBusy(false);
    }
  }

  async function accept(item: ExtractedItem, draft: CandidateDraft) {
    setBusy(true);
    setError(null);
    try {
      await updateExtractedItem(item.localId, draft);
      const [accepted] = await acceptExtractedItems(projectId, [item.localId]);
      setItems((current) => replaceItem(current, accepted));
      setNotice("候选已写入项目。");
    } catch (reason: unknown) {
      setError(readError(reason, "写入项目失败"));
    } finally {
      setBusy(false);
    }
  }

  async function reject(item: ExtractedItem) {
    setBusy(true);
    setError(null);
    try {
      const rejected = await rejectExtractedItem(item.localId);
      setItems((current) => replaceItem(current, rejected));
      setNotice("候选已丢弃。");
    } catch (reason: unknown) {
      setError(readError(reason, "丢弃候选失败"));
    } finally {
      setBusy(false);
    }
  }

  const controlsDisabled = disabled || busy || messageCount === 0;

  return (
    <section className="conversation-extraction-panel">
      <div className="inspector-section-heading">
        <div>
          <span className="inspector-eyebrow">当前会话</span>
          <h3>AI 提炼</h3>
        </div>
        {busy && <span className="inspector-eyebrow">处理中…</span>}
      </div>
      <p>只读取当前会话。提炼结果先作为候选展示，确认后才写入项目。</p>
      <div className="conversation-extraction-buttons">
        <button
          className="secondary-action"
          disabled={controlsDisabled}
          onClick={() => void extract("project_planning", "规划建议")}
          type="button"
        >
          <WandSparkles aria-hidden="true" size={15} />
          AI 提炼规划建议
        </button>
        <button
          className="secondary-action"
          disabled={controlsDisabled}
          onClick={() => void extract("settings", "背景条目")}
          type="button"
        >
          <WandSparkles aria-hidden="true" size={15} />
          AI 提炼背景条目
        </button>
      </div>
      {messageCount === 0 && <small>当前会话还没有消息，暂时不能提炼。</small>}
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
              busy={busy || disabled}
              item={item}
              key={item.localId}
              onAccept={accept}
              onReject={reject}
            />
          ))}
        </div>
      )}
    </section>
  );
}

type CandidateDraft = Pick<ExtractedItem, "title" | "category" | "summary" | "content">;

function replaceItem(items: ExtractedItem[], updated?: ExtractedItem): ExtractedItem[] {
  if (!updated) return items;
  return items.map((item) => (item.localId === updated.localId ? updated : item));
}

function readError(error: unknown, fallback: string): string {
  return error instanceof Error ? error.message : fallback;
}
