import { Archive, MessageSquareText, Plus } from "lucide-react";
import { FormEvent, useState } from "react";
import type { Conversation, ConversationCategory, ConversationInput } from "../../api/conversations";
import { categoryLabels } from "./conversation-labels";

type ConversationSidebarProps = {
  busy: boolean;
  conversations: Conversation[];
  loading: boolean;
  onArchive: (conversation: Conversation) => void;
  onCreate: (input: ConversationInput) => Promise<void>;
  onSelect: (conversationId: string) => void;
  selectedId?: string;
};

export function ConversationSidebar({
  busy,
  conversations,
  loading,
  onArchive,
  onCreate,
  onSelect,
  selectedId,
}: ConversationSidebarProps) {
  const [creating, setCreating] = useState(false);
  const [title, setTitle] = useState("");
  const [category, setCategory] = useState<ConversationCategory>("brainstorm");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    await onCreate({ title: title.trim(), category });
    setTitle("");
    setCreating(false);
  }

  return (
    <aside className="conversation-sidebar" aria-label="创作会话列表">
      <div className="conversation-column-heading">
        <div>
          <h2>创作会话</h2>
          <span>{conversations.length} 个分类会话</span>
        </div>
        <button
          aria-label="创建会话"
          className="icon-action"
          disabled={busy}
          onClick={() => setCreating((value) => !value)}
          type="button"
        >
          <Plus aria-hidden="true" size={18} />
        </button>
      </div>

      {creating && (
        <form className="conversation-create-form" onSubmit={(event) => void submit(event)}>
          <label htmlFor="conversation-title">
            会话标题
            <input
              autoFocus
              id="conversation-title"
              maxLength={200}
              onChange={(event) => setTitle(event.target.value)}
              placeholder="例如：讨论开篇冲突"
              required
              value={title}
            />
          </label>
          <label htmlFor="conversation-category">
            分类
            <select
              id="conversation-category"
              onChange={(event) => setCategory(event.target.value as ConversationCategory)}
              value={category}
            >
              {Object.entries(categoryLabels).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </label>
          <button className="secondary-action" type="submit">
            创建
          </button>
        </form>
      )}

      {loading ? (
        <div aria-busy="true" className="conversation-list-state" role="status">
          正在读取会话…
        </div>
      ) : conversations.length === 0 ? (
        <div className="conversation-list-state" role="status">
          <MessageSquareText aria-hidden="true" size={24} />
          <strong>从一个问题开始</strong>
          <span>创建会话后，消息会按项目隔离并保存在本机。</span>
        </div>
      ) : (
        <div className="conversation-list" role="list">
          {conversations.map((conversation) => (
            <div
              className={conversation.localId === selectedId ? "conversation-item active" : "conversation-item"}
              key={conversation.localId}
              role="listitem"
            >
              <button disabled={busy} onClick={() => onSelect(conversation.localId)} type="button">
                <strong>{conversation.title}</strong>
                <span>
                  {categoryLabels[conversation.category]} · {conversation.messageCount} 条消息
                </span>
              </button>
              <button
                aria-label={`归档会话 ${conversation.title}`}
                className="archive-conversation"
                disabled={busy}
                onClick={() => onArchive(conversation)}
                type="button"
              >
                <Archive aria-hidden="true" size={15} />
              </button>
            </div>
          ))}
        </div>
      )}
    </aside>
  );
}
