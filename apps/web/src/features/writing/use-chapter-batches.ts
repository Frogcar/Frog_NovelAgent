import { useCallback, useEffect, useRef, useState } from "react";
import {
  cancelChapterBatch,
  createChapterBatch,
  getChapterBatch,
  listChapterBatches,
  streamChapterBatch,
  type ChapterBatch,
} from "../../api/chapter-batches";

export function useChapterBatches(projectId: string, onChaptersChanged: () => Promise<void>) {
  const [batch, setBatch] = useState<ChapterBatch | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState<string | null>(null);
  const controller = useRef<AbortController | null>(null);

  const refresh = useCallback(
    async (batchId?: string) => {
      try {
        const value = batchId
          ? await getChapterBatch(batchId)
          : ((await listChapterBatches(projectId)).find((item) => item.status !== "completed") ?? null);
        setBatch(value);
        setError(null);
      } catch (reason) {
        setError(readError(reason, "读取连续生成任务失败"));
      }
    },
    [projectId],
  );

  useEffect(() => void refresh(), [refresh]);
  useEffect(() => () => controller.current?.abort(), []);

  async function start(chapterIds: string[], instruction: string, selectedSkillIds: string[]) {
    if (busy) return;
    try {
      const created = await createChapterBatch(projectId, { chapterIds, instruction, selectedSkillIds });
      setBatch(created);
      await run(created.localId, "run");
    } catch (reason) {
      setError(readError(reason, "创建连续生成任务失败"));
    }
  }

  async function run(batchId: string, action: "run" | "retry" | "skip") {
    const nextController = new AbortController();
    controller.current = nextController;
    setBusy(true);
    setError(null);
    try {
      for await (const event of streamChapterBatch(batchId, action, nextController.signal)) {
        if (event.type === "batch.chapter_started") setMessage("正在生成下一章…");
        if (event.type === "batch.chapter_completed") setMessage("本章已保存并生成摘要，正在继续…");
        if (event.type === "batch.paused") setError(String(event.payload.message ?? "连续生成已暂停"));
        if (event.type === "batch.completed") setMessage("连续生成已完成，所有章节均已独立保存。 ");
        if (event.type === "batch.cancelled") setMessage("连续生成已取消，不会启动新章节。 ");
      }
    } catch (reason) {
      if (!nextController.signal.aborted) setError(readError(reason, "连续生成事件流中断"));
    } finally {
      await Promise.all([refresh(batchId), onChaptersChanged()]);
      setBusy(false);
      if (controller.current === nextController) controller.current = null;
    }
  }

  async function cancel() {
    if (!batch) return;
    try {
      setBatch(await cancelChapterBatch(batch.localId));
      setMessage("正在停止当前章节，之后不会启动新章节…");
    } catch (reason) {
      setError(readError(reason, "取消连续生成失败"));
    }
  }

  return {
    batch,
    busy,
    cancel,
    error,
    message,
    retry: () => batch && run(batch.localId, "retry"),
    skip: () => batch && run(batch.localId, "skip"),
    start,
  };
}

function readError(reason: unknown, fallback: string) {
  return reason instanceof Error ? reason.message : fallback;
}
