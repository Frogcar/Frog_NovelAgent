import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import {
  archiveProject,
  createProject,
  listProjects,
  restoreProject,
  updateProject,
  type ModelConfig,
  type Project,
  type ProjectInput,
} from "../api/client";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { ProjectEditor } from "../features/projects/ProjectEditor";
import { ProjectList } from "../features/projects/ProjectList";

type ProjectsPageProps = {
  modelConfigs: ModelConfig[];
  onActiveProjectsChanged: () => Promise<void>;
  onOpenProject: (projectId: string) => void;
};

type SortValue = "updatedAt:desc" | "createdAt:desc" | "title:asc";

export function ProjectsPage({ modelConfigs, onActiveProjectsChanged, onOpenProject }: ProjectsPageProps) {
  const [projects, setProjects] = useState<Project[]>([]);
  const [status, setStatus] = useState<"active" | "archived">("active");
  const [sort, setSort] = useState<SortValue>("updatedAt:desc");
  const [searchInput, setSearchInput] = useState("");
  const [query, setQuery] = useState("");
  const [editingProject, setEditingProject] = useState<Project | null>(null);
  const [archiveTarget, setArchiveTarget] = useState<Project | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadProjects = useCallback(async () => {
    setLoading(true);
    setError(null);
    const [sortBy, sortOrder] = sort.split(":") as ["updatedAt" | "createdAt" | "title", "asc" | "desc"];
    try {
      setProjects(await listProjects({ query, status, sortBy, sortOrder }));
    } catch (loadError: unknown) {
      setError(loadError instanceof Error ? loadError.message : "读取项目列表失败");
    } finally {
      setLoading(false);
    }
  }, [query, sort, status]);

  useEffect(() => {
    void loadProjects();
  }, [loadProjects]);

  const modelNames = useMemo(() => new Map(modelConfigs.map((model) => [model.localId, model.name])), [modelConfigs]);

  async function handleSave(payload: ProjectInput) {
    setSaving(true);
    setError(null);
    try {
      const saved = editingProject
        ? await updateProject(editingProject.localId, payload)
        : await createProject(payload);
      setEditingProject(null);
      await Promise.all([loadProjects(), onActiveProjectsChanged()]);
      if (!editingProject) onOpenProject(saved.localId);
    } catch (saveError: unknown) {
      setError(saveError instanceof Error ? saveError.message : "保存项目失败");
    } finally {
      setSaving(false);
    }
  }

  async function handleArchive() {
    if (!archiveTarget) return;
    setSaving(true);
    setError(null);
    try {
      await archiveProject(archiveTarget.localId);
      setArchiveTarget(null);
      setEditingProject(null);
      await Promise.all([loadProjects(), onActiveProjectsChanged()]);
    } catch (archiveError: unknown) {
      setError(archiveError instanceof Error ? archiveError.message : "归档项目失败");
    } finally {
      setSaving(false);
    }
  }

  async function handleRestore(projectId: string) {
    setSaving(true);
    setError(null);
    try {
      await restoreProject(projectId);
      await Promise.all([loadProjects(), onActiveProjectsChanged()]);
    } catch (restoreError: unknown) {
      setError(restoreError instanceof Error ? restoreError.message : "恢复项目失败");
    } finally {
      setSaving(false);
    }
  }

  function handleSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setQuery(searchInput.trim());
  }

  return (
    <section className="projects-page">
      <ProjectEditor
        error={error}
        modelConfigs={modelConfigs}
        onCancel={() => setEditingProject(null)}
        onSubmit={handleSave}
        project={editingProject}
        saving={saving}
      />

      <div className="list-panel project-list-panel">
        <div className="project-list-heading">
          <div>
            <h2>{status === "active" ? "项目列表" : "归档项目"}</h2>
            <p>项目数据保存在本机，归档不会删除内容。</p>
          </div>
          <div className="segmented-control" aria-label="项目状态">
            <button
              aria-pressed={status === "active"}
              onClick={() => {
                setStatus("active");
                setEditingProject(null);
              }}
              type="button"
            >
              活动
            </button>
            <button
              aria-pressed={status === "archived"}
              onClick={() => {
                setStatus("archived");
                setEditingProject(null);
              }}
              type="button"
            >
              已归档
            </button>
          </div>
        </div>

        <form className="project-list-controls" onSubmit={handleSearch}>
          <label>
            <span>搜索项目</span>
            <input
              onChange={(event) => setSearchInput(event.target.value)}
              placeholder="标题、类型或简介"
              type="search"
              value={searchInput}
            />
          </label>
          <button className="secondary-action" type="submit">
            搜索
          </button>
          <label>
            <span>排序</span>
            <select onChange={(event) => setSort(event.target.value as SortValue)} value={sort}>
              <option value="updatedAt:desc">最近编辑</option>
              <option value="createdAt:desc">最近创建</option>
              <option value="title:asc">标题 A–Z</option>
            </select>
          </label>
        </form>

        {error && (
          <div className="form-error" role="alert">
            {error}
            <button className="link-button" onClick={() => void loadProjects()} type="button">
              重试
            </button>
          </div>
        )}
        <ProjectList
          loading={loading}
          modelNames={modelNames}
          onArchive={setArchiveTarget}
          onEdit={setEditingProject}
          onOpen={onOpenProject}
          onRestore={handleRestore}
          projects={projects}
          status={status}
        />
      </div>

      <ConfirmDialog
        busy={saving}
        confirmLabel="确认归档"
        description={archiveTarget ? `“${archiveTarget.title}”归档后会从活动项目中隐藏，但所有内容都会保留。` : ""}
        onCancel={() => setArchiveTarget(null)}
        onConfirm={() => void handleArchive()}
        open={archiveTarget !== null}
        title="归档这个项目？"
      />
    </section>
  );
}
