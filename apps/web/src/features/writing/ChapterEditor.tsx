import { Check, LoaderCircle, Sparkles, Square } from "lucide-react";
import { useState } from "react";
import type { Chapter, ChapterRevision } from "../../api/writing";
import { AutoGrowTextarea } from "./AutoGrowTextarea";

type Props = {
  chapter: Chapter | null;
  content: string;
  streamText: string;
  busy: boolean;
  previewRevision: ChapterRevision | null;
  saveState: "saved" | "saving" | "unsaved";
  onChange: (value: string) => void;
  onGenerate: (instruction: string) => void;
  onCancel: () => void;
  onApprove: () => void;
  onReturnToCurrent: () => void;
};

export function ChapterEditor(props: Props) {
  const [instruction, setInstruction] = useState("");
  if (!props.chapter)
    return <main className="writing-panel writing-editor writing-empty">选择一个已批准的章节规划开始写作。</main>;
  const previewing = Boolean(
    props.previewRevision && props.previewRevision.localId !== props.chapter.currentRevisionId,
  );
  const visibleContent = props.busy ? props.streamText : (props.previewRevision?.content ?? props.content);
  return (
    <main className="writing-panel writing-editor">
      <div className="editor-top">
        <header className="editor-heading">
          <div>
            <span>第 {props.chapter.chapterNumber} 章</span>
            <h2>{props.chapter.title}</h2>
          </div>
          <div className={`save-indicator ${props.saveState}`}>
            {props.saveState === "saving" ? <LoaderCircle className="spin" size={15} /> : <Check size={15} />}
            {props.saveState === "saved" ? "已保存" : props.saveState === "saving" ? "保存中" : "待保存"}
          </div>
        </header>
        {previewing && props.previewRevision && (
          <div className="revision-preview-bar" role="status">
            <span>正在查看版本 {props.previewRevision.revisionNumber}，不会覆盖当前正文。</span>
            <button className="secondary-action" onClick={props.onReturnToCurrent} type="button">
              返回当前版本
            </button>
          </div>
        )}
      </div>
      <div className="generation-bar">
        <label>
          <span className="sr-only">本次生成要求</span>
          <AutoGrowTextarea
            aria-label="本次生成要求"
            disabled={props.busy || previewing}
            value={instruction}
            onChange={(event) => setInstruction(event.target.value)}
            placeholder="可选：补充本章语气、节奏或重点"
          />
        </label>
        {props.busy ? (
          <button className="danger-action" onClick={props.onCancel} type="button">
            <Square size={15} />
            停止
          </button>
        ) : (
          <button
            className="secondary-action"
            disabled={previewing}
            onClick={() => props.onGenerate(instruction)}
            type="button"
          >
            <Sparkles size={16} />
            生成新版本
          </button>
        )}
      </div>
      <p className="model-transmission-note">
        生成新版本会向项目默认模型发送本章规划、必要的已确认上下文、近期摘要、所选 Skill 和本次要求。
      </p>
      <textarea
        aria-label="章节正文"
        className="chapter-textarea"
        disabled={props.busy || previewing}
        onChange={(event) => props.onChange(event.target.value)}
        placeholder="在这里写正文，停顿后会自动保存……"
        spellCheck
        value={visibleContent}
      />
      <footer className="editor-footer">
        <span>{countWords(visibleContent)} 字</span>
        <button
          className="primary-action"
          disabled={props.busy || previewing || !props.content.trim()}
          onClick={props.onApprove}
          type="button"
        >
          确认本章
        </button>
      </footer>
    </main>
  );
}

function countWords(content: string) {
  return content.match(/[\u4e00-\u9fff]|[A-Za-z0-9]+/g)?.length ?? 0;
}
