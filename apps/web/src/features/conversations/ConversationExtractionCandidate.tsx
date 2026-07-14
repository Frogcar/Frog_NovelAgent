import { useEffect, useState } from "react";
import type { ExtractedItem } from "../../api/extractions";

type CandidateDraft = Pick<ExtractedItem, "title" | "category" | "summary" | "content">;

type ConversationExtractionCandidateProps = {
  busy: boolean;
  item: ExtractedItem;
  onAccept: (item: ExtractedItem, draft: CandidateDraft) => Promise<void>;
  onReject: (item: ExtractedItem) => Promise<void>;
};

export function ConversationExtractionCandidate({
  busy,
  item,
  onAccept,
  onReject,
}: ConversationExtractionCandidateProps) {
  const [draft, setDraft] = useState<CandidateDraft>(() => toDraft(item));

  useEffect(() => setDraft(toDraft(item)), [item]);

  return (
    <article className="conversation-extraction-candidate">
      <span>{item.targetType === "project_plan" ? "作品企划" : item.category || "背景条目"}</span>
      <label>
        标题
        <input
          disabled={busy}
          onChange={(event) => setDraft({ ...draft, title: event.target.value })}
          value={draft.title}
        />
      </label>
      <label>
        分类
        <input
          disabled={busy}
          onChange={(event) => setDraft({ ...draft, category: event.target.value })}
          value={draft.category}
        />
      </label>
      <label>
        摘要
        <textarea
          disabled={busy}
          onChange={(event) => setDraft({ ...draft, summary: event.target.value })}
          rows={2}
          value={draft.summary}
        />
      </label>
      <label>
        内容
        <textarea
          disabled={busy}
          onChange={(event) => setDraft({ ...draft, content: event.target.value })}
          rows={4}
          value={draft.content}
        />
      </label>
      <div className="conversation-extraction-actions">
        <button
          className="secondary-action"
          disabled={busy || !draft.title.trim()}
          onClick={() => void onAccept(item, draft)}
          type="button"
        >
          写入项目
        </button>
        <button className="ghost-action danger-text" disabled={busy} onClick={() => void onReject(item)} type="button">
          丢弃
        </button>
      </div>
    </article>
  );
}

function toDraft(item: ExtractedItem): CandidateDraft {
  return {
    title: item.title,
    category: item.category,
    summary: item.summary,
    content: item.content,
  };
}
