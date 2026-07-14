import { Layers3, Play, Square, X } from "lucide-react";
import { useMemo, useState } from "react";
import type { ChapterBatch } from "../../api/chapter-batches";
import type { Chapter } from "../../api/writing";
import { AutoGrowTextarea } from "./AutoGrowTextarea";

type Props = {
  batch: ChapterBatch | null;
  busy: boolean;
  chapters: Chapter[];
  error: string | null;
  message: string;
  onCancel: () => void;
  onRetry: () => void;
  onSkip: () => void;
  onStart: (chapterIds: string[], instruction: string) => void;
};

export function ChapterBatchPanel(props: Props) {
  const candidates = useMemo(() => props.chapters.filter((chapter) => chapter.status !== "approved"), [props.chapters]);
  const [expanded, setExpanded] = useState(false);
  const [selected, setSelected] = useState<string[]>([]);
  const [instruction, setInstruction] = useState("");
  const active = props.batch && ["queued", "running", "paused"].includes(props.batch.status);

  if (active)
    return (
      <section className="chapter-batch-status" aria-live="polite">
        <div>
          <span>连续生成 · {batchStatus[props.batch!.status]}</span>
          <strong>
            {props.batch!.completedCount + props.batch!.skippedCount}/{props.batch!.totalCount} 章已处理
          </strong>
          <progress max={props.batch!.totalCount} value={props.batch!.completedCount + props.batch!.skippedCount} />
        </div>
        {props.error && <p role="alert">{props.error}</p>}
        {props.message && <p>{props.message}</p>}
        <div className="batch-actions">
          {props.batch!.status === "paused" && (
            <>
              <button onClick={props.onRetry} type="button">
                重试失败章节
              </button>
              <button onClick={props.onSkip} type="button">
                跳过并继续
              </button>
            </>
          )}
          <button onClick={props.onCancel} type="button">
            <Square size={14} />
            取消任务
          </button>
        </div>
      </section>
    );

  return (
    <section className="chapter-batch-create">
      <button
        className="secondary-action"
        disabled={candidates.length === 0}
        onClick={() => {
          setExpanded((value) => !value);
          if (selected.length === 0) setSelected(candidates.map((item) => item.localId));
        }}
        type="button"
      >
        <Layers3 size={16} />
        连续生成多章
      </button>
      {expanded && (
        <div className="batch-create-body">
          <p className="model-transmission-note batch-create-note" title={batchTransmissionNote}>
            {batchTransmissionNote}
          </p>
          <fieldset className="batch-chapter-selection">
            <legend>选择按顺序生成的章节</legend>
            {candidates.map((chapter) => (
              <label key={chapter.localId}>
                <input
                  checked={selected.includes(chapter.localId)}
                  onChange={(event) =>
                    setSelected((items) =>
                      event.target.checked ? [...items, chapter.localId] : items.filter((id) => id !== chapter.localId),
                    )
                  }
                  type="checkbox"
                />
                第 {chapter.chapterNumber} 章 · {chapter.title}
              </label>
            ))}
          </fieldset>
          <label className="batch-instruction-field">
            <span>统一补充要求（可选）</span>
            <AutoGrowTextarea
              onChange={(event) => setInstruction(event.target.value)}
              placeholder="例如：保持节奏紧凑；每章仍会使用自己的章节规划和上一章摘要。"
              value={instruction}
            />
          </label>
          <div className="batch-create-actions">
            <button className="secondary-action" onClick={() => setExpanded(false)} type="button">
              <X aria-hidden size={16} />
              取消
            </button>
            <button
              className="primary-action"
              disabled={selected.length === 0}
              onClick={() => {
                props.onStart(selected, instruction);
                setExpanded(false);
              }}
              type="button"
            >
              <Play aria-hidden size={16} />
              开始连续生成
            </button>
          </div>
        </div>
      )}
    </section>
  );
}

const batchTransmissionNote = "连续生成会按章分别发送对应规划、必要的已确认上下文、近期摘要、所选 Skill 和统一要求。";

const batchStatus: Record<ChapterBatch["status"], string> = {
  queued: "等待开始",
  running: "生成中",
  paused: "已暂停",
  completed: "已完成",
  cancelled: "已取消",
};
