import { useEffect, useRef, type FormEvent } from "react";
import type { Character } from "../../api/memory";
import { MemoryItemFields } from "./MemoryItemFields";
import { memoryKindLabels, type MemoryEntity, type MemoryKind } from "./memory-types";

type Props = {
  busy: boolean;
  characters: Character[];
  error: string | null;
  initial: MemoryEntity | null;
  kind: MemoryKind;
  onCancel: () => void;
  onSubmit: (form: FormData) => void;
};

export function MemoryItemDialog({ busy, characters, error, initial, kind, onCancel, onSubmit }: Props) {
  const firstInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => firstInputRef.current?.focus(), []);
  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape" && !busy) onCancel();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [busy, onCancel]);

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    onSubmit(new FormData(event.currentTarget));
  }

  return (
    <div className="memory-dialog-backdrop" role="presentation">
      <div
        aria-label={`${initial ? "编辑" : "新增"}${memoryKindLabels[kind]}`}
        aria-modal="true"
        className="memory-item-dialog"
        role="dialog"
      >
        <header>
          <div>
            <span>{initial ? "修改已有条目" : "添加新的正式条目"}</span>
            <h2>
              {initial ? "编辑" : "新增"}
              {memoryKindLabels[kind]}
            </h2>
          </div>
          <button aria-label="关闭弹窗" disabled={busy} onClick={onCancel} type="button">
            ×
          </button>
        </header>
        <form className="memory-dialog-form" onSubmit={submit}>
          {error && (
            <div className="form-error memory-dialog-error" role="alert">
              {error}
            </div>
          )}
          <MemoryItemFields characters={characters} initial={initial} inputRef={firstInputRef} kind={kind} />
          <footer>
            <button className="secondary-action" disabled={busy} onClick={onCancel} type="button">
              取消
            </button>
            <button className="primary-action" disabled={busy} type="submit">
              {busy ? "保存中…" : "确认保存"}
            </button>
          </footer>
        </form>
      </div>
    </div>
  );
}

export type { MemoryEntity, MemoryKind } from "./memory-types";
