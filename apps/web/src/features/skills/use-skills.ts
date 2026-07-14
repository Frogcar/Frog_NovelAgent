import { useCallback, useEffect, useState } from "react";
import { archiveSkill, importSkill, listSkills, updateSkill, type Skill } from "../../api/skills";

export function useSkills() {
  const [skills, setSkills] = useState<Skill[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    setLoading(true);
    try {
      setSkills(await listSkills());
      setError(null);
    } catch (reason) {
      setError(readError(reason, "读取 Skill 失败"));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => void refresh(), [refresh]);

  async function importMarkdown(file: File, category: string, description: string) {
    setBusy(true);
    try {
      if (!file.name.toLowerCase().endsWith(".md")) throw new Error("只允许导入 .md 文件");
      if (file.size > 64 * 1024) throw new Error("Skill markdown 不能超过 64 KiB");
      const content = await file.text();
      const created = await importSkill({ fileName: file.name, content, category, description });
      setSkills((items) => [...items, created].sort((left, right) => left.name.localeCompare(right.name, "zh-CN")));
      setError(null);
      return true;
    } catch (reason) {
      setError(readError(reason, "导入 Skill 失败"));
      return false;
    } finally {
      setBusy(false);
    }
  }

  async function toggle(skill: Skill) {
    setBusy(true);
    try {
      const updated = await updateSkill(skill.localId, { enabled: !skill.enabled });
      setSkills((items) => items.map((item) => (item.localId === updated.localId ? updated : item)));
      setError(null);
    } catch (reason) {
      setError(readError(reason, "更新 Skill 状态失败"));
    } finally {
      setBusy(false);
    }
  }

  async function archive(skillId: string) {
    setBusy(true);
    try {
      await archiveSkill(skillId);
      setSkills((items) => items.filter((item) => item.localId !== skillId));
      setError(null);
    } catch (reason) {
      setError(readError(reason, "删除 Skill 失败"));
    } finally {
      setBusy(false);
    }
  }

  return { archive, busy, error, importMarkdown, loading, refresh, skills, toggle };
}

function readError(reason: unknown, fallback: string) {
  return reason instanceof Error ? reason.message : fallback;
}
