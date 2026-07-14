import { Bot, Pencil, Trash2, UserRound } from "lucide-react";
import { useState } from "react";
import type { ConversationMessage } from "../../api/conversations";
import { formatDateTime } from "../../utils/format";

type ConversationMessageItemProps = {
  disabled: boolean;
  message: ConversationMessage;
  onDelete: (messageId: string) => Promise<void>;
  onEdit: (messageId: string, content: string) => Promise<void>;
};

export function ConversationMessageItem({ disabled, message, onDelete, onEdit }: ConversationMessageItemProps) {
  const [editing, setEditing] = useState(false);
  const [content, setContent] = useState(message.content);

  async function save() {
    if (!content.trim()) return;
    await onEdit(message.localId, content.trim());
    setEditing(false);
  }

  return (
    <article className={`chat-message ${message.role}`}>
      <div className="message-avatar">
        {message.role === "user" ? <UserRound aria-hidden="true" size={17} /> : <Bot aria-hidden="true" size={17} />}
      </div>
      <div className="message-content">
        <div className="message-meta">
          <strong>{message.role === "user" ? "作者" : "创作助手"}</strong>
          <span>{formatDateTime(message.createdAt)}</span>
        </div>
        {editing ? (
          <div className="message-edit-form">
            <textarea
              aria-label="编辑作者消息"
              onChange={(event) => setContent(event.target.value)}
              rows={3}
              value={content}
            />
            <div>
              <button className="secondary-action" onClick={() => void save()} type="button">
                保存
              </button>
              <button className="ghost-action" onClick={() => setEditing(false)} type="button">
                取消
              </button>
            </div>
          </div>
        ) : (
          <p>{message.content}</p>
        )}
        {!editing && !disabled && (
          <div className="message-actions">
            {message.role === "user" && (
              <button aria-label="编辑消息" onClick={() => setEditing(true)} type="button">
                <Pencil aria-hidden="true" size={14} />
                编辑
              </button>
            )}
            <button aria-label="删除消息" onClick={() => void onDelete(message.localId)} type="button">
              <Trash2 aria-hidden="true" size={14} />
              删除
            </button>
          </div>
        )}
      </div>
    </article>
  );
}
