import { Bot, Send, Square } from "lucide-react";
import { FormEvent, KeyboardEvent, useEffect, useRef, useState } from "react";
import type { ConversationMessage } from "../../api/conversations";
import { ConversationMessageItem } from "./ConversationMessageItem";

export type StreamViewState = {
  active: boolean;
  jobId: string | null;
  message: string | null;
  partialText: string;
  status: string;
};

type ConversationThreadProps = {
  canSend: boolean;
  error: string | null;
  loading: boolean;
  messages: ConversationMessage[];
  onCancel: () => Promise<void>;
  onDeleteMessage: (messageId: string) => Promise<void>;
  onEditMessage: (messageId: string, content: string) => Promise<void>;
  onSend: (content: string) => Promise<void>;
  stream: StreamViewState;
  title: string;
};

export function ConversationThread({
  canSend,
  error,
  loading,
  messages,
  onCancel,
  onDeleteMessage,
  onEditMessage,
  onSend,
  stream,
  title,
}: ConversationThreadProps) {
  const [draft, setDraft] = useState("");
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const container = scrollRef.current;
    if (container) container.scrollTop = container.scrollHeight;
  }, [messages, stream.partialText]);

  async function submit(event?: FormEvent<HTMLFormElement>) {
    event?.preventDefault();
    const content = draft.trim();
    if (!content || !canSend || stream.active) return;
    setDraft("");
    await onSend(content);
  }

  function handleComposerKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
      event.preventDefault();
      void submit();
    }
  }

  return (
    <section className="conversation-thread" aria-label={title}>
      <header>
        <div>
          <span>当前会话</span>
          <h2>{title}</h2>
        </div>
        {stream.active && <strong className="streaming-label">{stream.status}</strong>}
      </header>

      <div className="message-scroll" aria-live="polite" ref={scrollRef}>
        {loading ? (
          <div aria-busy="true" className="thread-empty" role="status">
            正在恢复历史消息…
          </div>
        ) : messages.length === 0 && !stream.partialText ? (
          <div className="thread-empty" role="status">
            <Bot aria-hidden="true" size={28} />
            <strong>这段创作讨论还没有消息</strong>
            <span>可以从角色动机、情节冲突或世界规则开始。</span>
          </div>
        ) : (
          messages.map((message) => (
            <ConversationMessageItem
              disabled={stream.active}
              key={message.localId}
              message={message}
              onDelete={onDeleteMessage}
              onEdit={onEditMessage}
            />
          ))
        )}

        {(stream.active || stream.partialText) && (
          <article className={`chat-message assistant provisional ${stream.active ? "" : "incomplete"}`}>
            <div className="message-avatar">
              <Bot aria-hidden="true" size={17} />
            </div>
            <div className="message-content">
              <div className="message-meta">
                <strong>{stream.active ? "创作助手正在回复" : "未保存的中断回复"}</strong>
                <span>{stream.status}</span>
              </div>
              <p>{stream.partialText || "正在连接模型…"}</p>
              {!stream.active && <small>这段内容没有写入历史，可以重新发送上一条创作要求。</small>}
            </div>
          </article>
        )}
      </div>

      {error && (
        <p className="conversation-error" role="alert">
          {error}
        </p>
      )}
      {stream.message && (
        <p className="conversation-outcome" role="status">
          {stream.message}
        </p>
      )}
      <form className="message-composer" onSubmit={(event) => void submit(event)}>
        <label className="sr-only" htmlFor="conversation-message">
          发送给创作助手
        </label>
        <textarea
          disabled={!canSend || stream.active}
          id="conversation-message"
          maxLength={20000}
          onChange={(event) => setDraft(event.target.value)}
          onKeyDown={handleComposerKeyDown}
          placeholder={canSend ? "输入创作问题，Ctrl+Enter 发送" : "请先让项目默认模型通过连接测试"}
          rows={3}
          value={draft}
        />
        {stream.active ? (
          <button className="cancel-generation" disabled={!stream.jobId} onClick={() => void onCancel()} type="button">
            <Square aria-hidden="true" size={15} />
            停止
          </button>
        ) : (
          <button className="send-message" disabled={!canSend || !draft.trim()} type="submit">
            <Send aria-hidden="true" size={16} />
            发送
          </button>
        )}
      </form>
    </section>
  );
}
