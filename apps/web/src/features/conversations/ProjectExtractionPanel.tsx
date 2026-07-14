import { WandSparkles } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import {
  acceptExtractedItems,
  createExtraction,
  listExtractedItems,
  rejectExtractedItem,
  updateExtractedItem,
  type ExtractedItem,
} from "../../api/extractions";
import { ConversationExtractionCandidate } from "./ConversationExtractionCandidate";

type Props = {
  conversationId: string;
  disabled: boolean;
  messageCount: number;
  projectId: string;
};

export function ProjectExtractionPanel({ conversationId, disabled, messageCount, projectId }: Props) {
  const [items, setItems] = useState<ExtractedItem[]>([]);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void listExtractedItems(projectId)
      .then(setItems)
      .catch((reason: unknown) => setError(readError(reason)));
  }, [conversationId, projectId]);

  const pending = useMemo(
    () => items.filter((item) => item.status === "pending" && item.sourceConversationIds.includes(conversationId)),
    [conversationId, items],
  );

  async function extract() {
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      const created = await createExtraction(projectId, "project_workspace", [conversationId]);
      setItems((current) => [...created, ...current]);
      setMessage(`已提炼 ${created.length} 项，请逐项确认后写入项目。`);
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
      const [accepted] = await acceptExtractedItems(projectId, [item.localId]);
      setItems((current) => replaceItem(current, accepted));
      setMessage("已写入项目控制台。生成的阶段可继续手动调整。");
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

  return (
    <section className="conversation-extraction-panel">
      <div className="inspector-section-heading">
        <div>
          <span className="inspector-eyebrow">整本小说</span>
          <h3>提炼项目内容</h3>
        </div>
        {busy && <span className="inspector-eyebrow">处理中</span>}
      </div>
      <p>从当前项目对话提炼作品企划、故事主线、主要人物、世界观和大致阶段。</p>
      <button
        className="primary-action extraction-primary"
        disabled={disabled || busy || messageCount === 0}
        onClick={() => void extract()}
        type="button"
      >
        <WandSparkles aria-hidden="true" size={16} />
        AI 提炼项目内容与阶段
      </button>
      {messageCount === 0 && <small>对话中有内容后才可以提炼。</small>}
      {error && (
        <p className="conversation-extraction-error" role="alert">
          {error}
        </p>
      )}
      {message && (
        <p className="conversation-extraction-notice" role="status">
          {message}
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

function replaceItem(items: ExtractedItem[], updated?: ExtractedItem) {
  if (!updated) return items;
  return items.map((item) => (item.localId === updated.localId ? updated : item));
}

function readError(error: unknown) {
  return error instanceof Error ? error.message : "提炼失败，请稍后重试。";
}
