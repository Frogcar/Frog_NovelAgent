import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  approveChapter,
  cancelChapterGeneration,
  listChapters,
  listMemoryCandidates,
  listRevisions,
  restoreChapterRevision,
  reviewMemoryCandidate,
  saveChapterDraft,
  streamChapterGeneration,
  type Chapter,
  type ChapterRevision,
  type MemoryCandidate,
} from "../../api/writing";
import { listChapterPlans, type ChapterPlan } from "../../api/planning";
import { listProjectSkills, type Skill } from "../../api/skills";

export function useWritingWorkspace(projectId: string, stageId?: string, stagePlanId?: string) {
  const [chapters, setChapters] = useState<Chapter[]>([]);
  const [plans, setPlans] = useState<ChapterPlan[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [revisions, setRevisions] = useState<ChapterRevision[]>([]);
  const [previewRevisionId, setPreviewRevisionId] = useState<string | null>(null);
  const [candidates, setCandidates] = useState<MemoryCandidate[]>([]);
  const [skills, setSkills] = useState<Skill[]>([]);
  const [selectedSkillIds, setSelectedSkillIds] = useState<string[]>([]);
  const [content, setContent] = useState("");
  const [savedContent, setSavedContent] = useState("");
  const [streamText, setStreamText] = useState("");
  const [jobId, setJobId] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [saveState, setSaveState] = useState<"saved" | "saving" | "unsaved">("saved");
  const [error, setError] = useState<string | null>(null);
  const controller = useRef<AbortController | null>(null);
  const selected = useMemo(() => chapters.find((item) => item.localId === selectedId) ?? null, [chapters, selectedId]);
  const selectedPlan = useMemo(
    () => plans.find((item) => item.localId === selected?.chapterPlanId) ?? null,
    [plans, selected],
  );
  const previewRevision = useMemo(
    () => revisions.find((item) => item.localId === previewRevisionId) ?? null,
    [previewRevisionId, revisions],
  );
  const dirty = content !== savedContent;

  const refresh = useCallback(
    async (preferredId?: string) => {
      try {
        const [next, nextPlans] = await Promise.all([
          listChapters(projectId, stageId),
          listChapterPlans(projectId, stagePlanId),
        ]);
        setChapters(next);
        setPlans(nextPlans);
        setSelectedId((current) => preferredId ?? current ?? next[0]?.localId ?? null);
        setError(null);
      } catch (reason) {
        setError(readError(reason, "读取章节失败"));
      }
    },
    [projectId, stageId, stagePlanId],
  );

  useEffect(() => void refresh(), [refresh]);
  useEffect(() => {
    void listProjectSkills(projectId)
      .then((next) => {
        setSkills(next);
        setSelectedSkillIds(next.map((skill) => skill.localId));
      })
      .catch((reason) => setError(readError(reason, "读取可用 Skill 失败")));
  }, [projectId]);
  useEffect(() => {
    if (!selectedId) return;
    setPreviewRevisionId(null);
    const chapter = chapters.find((item) => item.localId === selectedId);
    const nextContent = chapter?.currentRevision?.content ?? "";
    setContent(nextContent);
    setSavedContent(nextContent);
    setSaveState("saved");
    void Promise.all([listRevisions(selectedId), listMemoryCandidates(selectedId)])
      .then(([history, memory]) => {
        setRevisions(history);
        setCandidates(memory);
      })
      .catch((reason) => setError(readError(reason, "读取章节版本失败")));
  }, [chapters, selectedId]);

  useEffect(() => {
    if (!selected || !dirty || busy) return;
    setSaveState("unsaved");
    const timer = window.setTimeout(() => void save(), 900);
    return () => window.clearTimeout(timer);
  }, [content, selected?.localId, dirty, busy]);

  useEffect(() => {
    const warn = (event: BeforeUnloadEvent) => {
      if (!dirty) return;
      event.preventDefault();
      event.returnValue = "";
    };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);

  useEffect(() => {
    window.novelUnsavedGuard = () => !dirty || window.confirm("正文尚未保存，确定离开写作页面吗？");
    return () => {
      delete window.novelUnsavedGuard;
    };
  }, [dirty]);

  useEffect(() => () => controller.current?.abort(), []);

  async function save() {
    if (!selected || content === savedContent) return true;
    setSaveState("saving");
    try {
      await saveChapterDraft(selected.localId, content);
      setSavedContent(content);
      setSaveState("saved");
      await refresh(selected.localId);
      return true;
    } catch (reason) {
      setSaveState("unsaved");
      setError(readError(reason, "自动保存失败"));
      return false;
    }
  }

  async function selectChapter(chapterId: string) {
    if (chapterId === selectedId) return;
    if (dirty && !(await save())) return;
    setSelectedId(chapterId);
  }

  async function generate(instruction: string) {
    if (!selected || busy) return;
    if (dirty && !(await save())) return;
    const nextController = new AbortController();
    controller.current = nextController;
    setBusy(true);
    setStreamText("");
    setError(null);
    try {
      for await (const event of streamChapterGeneration(
        selected.localId,
        instruction,
        selectedSkillIds,
        nextController.signal,
      )) {
        if (event.type === "job.created") setJobId(event.jobId);
        if (event.type === "generation.delta") setStreamText((value) => value + String(event.payload.text ?? ""));
        if (event.type === "job.failed" || event.type === "job.cancelled") {
          throw new Error(String(event.payload.message ?? "章节生成未完成"));
        }
      }
      await refresh(selected.localId);
      setStreamText("");
    } catch (reason) {
      if (!nextController.signal.aborted) setError(readError(reason, "章节生成失败"));
    } finally {
      setBusy(false);
      setJobId(null);
      if (controller.current === nextController) controller.current = null;
    }
  }

  async function cancel() {
    if (!jobId) return;
    try {
      await cancelChapterGeneration(jobId);
    } catch (reason) {
      setError(readError(reason, "停止章节生成失败"));
    }
  }

  async function restore(revisionId: string) {
    if (!selected) return;
    try {
      if (dirty && !(await save())) return;
      await restoreChapterRevision(selected.localId, revisionId);
      setPreviewRevisionId(null);
      await refresh(selected.localId);
      setError(null);
    } catch (reason) {
      setError(readError(reason, "恢复章节版本失败"));
    }
  }

  async function approve() {
    if (!selected) return;
    try {
      if (dirty && !(await save())) return;
      await approveChapter(selected.localId);
      await refresh(selected.localId);
      setCandidates(await listMemoryCandidates(selected.localId));
      setError(null);
    } catch (reason) {
      setError(readError(reason, "确认章节失败"));
    }
  }

  async function review(candidateId: string, accept: boolean) {
    try {
      const updated = await reviewMemoryCandidate(candidateId, accept);
      setCandidates((items) => items.map((item) => (item.localId === updated.localId ? updated : item)));
      setError(null);
    } catch (reason) {
      setError(readError(reason, "处理记忆候选失败"));
    }
  }

  function selectRevision(revisionId: string | null) {
    setPreviewRevisionId(revisionId);
  }

  return {
    approve,
    busy,
    cancel,
    candidates,
    chapters,
    content,
    error,
    generate,
    previewRevision,
    refresh,
    restore,
    review,
    revisions,
    saveState,
    selected,
    selectedId,
    selectedPlan,
    selectedSkillIds,
    selectChapter,
    selectRevision,
    setContent,
    setSelectedSkillIds,
    skills,
    streamText,
  };
}

function readError(reason: unknown, fallback: string) {
  return reason instanceof Error ? reason.message : fallback;
}
