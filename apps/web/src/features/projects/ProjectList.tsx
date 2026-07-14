import { ArchiveRestore, Pencil, Play, SearchX } from "lucide-react";
import type { Project } from "../../api/client";
import { formatDateTime } from "../../utils/format";

type ProjectListProps = {
  loading: boolean;
  modelNames: Map<string, string>;
  onArchive: (project: Project) => void;
  onEdit: (project: Project) => void;
  onOpen: (projectId: string) => void;
  onRestore: (projectId: string) => Promise<void>;
  projects: Project[];
  status: "active" | "archived";
};

export function ProjectList({
  loading,
  modelNames,
  onArchive,
  onEdit,
  onOpen,
  onRestore,
  projects,
  status,
}: ProjectListProps) {
  if (loading) return <ProjectListSkeleton />;
  if (projects.length === 0) {
    return (
      <div className="project-empty" role="status">
        <SearchX size={24} aria-hidden="true" />
        <strong>{status === "active" ? "没有符合条件的活动项目" : "归档区为空"}</strong>
        <span>
          {status === "active" ? "可以调整搜索条件，或在左侧创建新项目。" : "归档的项目会保留全部内容并显示在这里。"}
        </span>
      </div>
    );
  }

  return (
    <div className="project-card-list">
      {projects.map((project) => (
        <article className="data-card project-card" key={project.localId}>
          <div className="project-card-summary">
            <div>
              <h3>{project.title}</h3>
              <p>{project.summary || "暂无简介"}</p>
            </div>
            <span className="progress-label">
              {project.progress.completedSteps}/{project.progress.totalSteps} 步
            </span>
          </div>
          <dl>
            <div>
              <dt>类型</dt>
              <dd>{project.genre || "未填写"}</dd>
            </div>
            <div>
              <dt>默认模型</dt>
              <dd>
                {project.defaultModelConfigId
                  ? (modelNames.get(project.defaultModelConfigId) ?? "配置不可用")
                  : "稍后配置"}
              </dd>
            </div>
            <div>
              <dt>最近编辑</dt>
              <dd>{formatDateTime(project.updatedAt)}</dd>
            </div>
          </dl>
          <div className="card-actions">
            {status === "active" ? (
              <>
                <button className="secondary-action" onClick={() => onOpen(project.localId)} type="button">
                  <Play size={16} aria-hidden="true" />
                  打开控制台
                </button>
                <button className="ghost-action" onClick={() => onEdit(project)} type="button">
                  <Pencil size={16} aria-hidden="true" />
                  编辑
                </button>
                <button className="ghost-action" onClick={() => onArchive(project)} type="button">
                  归档
                </button>
              </>
            ) : (
              <button className="secondary-action" onClick={() => void onRestore(project.localId)} type="button">
                <ArchiveRestore size={16} aria-hidden="true" />
                恢复项目
              </button>
            )}
          </div>
        </article>
      ))}
    </div>
  );
}

function ProjectListSkeleton() {
  return (
    <div aria-busy="true" aria-label="正在加载项目" className="project-card-list">
      {[0, 1, 2].map((item) => (
        <div className="project-skeleton" key={item}>
          <span />
          <span />
          <span />
        </div>
      ))}
    </div>
  );
}
