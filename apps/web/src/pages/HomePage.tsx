import { useEffect, useMemo, useState } from "react";
import { Sparkles } from "lucide-react";
import type { ModelConfig, Project } from "../api/client";
import {
  getCompletedSteps,
  getOverallProgress,
  getStepStatus,
  workflowSteps,
  type WorkflowRoute,
} from "../domain/workflow";
import { WorkflowDetail } from "../features/home/WorkflowDetail";
import { WorkflowNavigation } from "../features/home/WorkflowNavigation";
import "../features/home/home.css";

type HomePageProps = {
  loading: boolean;
  modelConfigs: ModelConfig[];
  onNavigateProjects: () => void;
  onOpenConversation: (projectId: string) => void;
  onOpenProject: (projectId: string) => void;
  onOpenSettings: () => void;
  projects: Project[];
};

export function HomePage({
  loading,
  modelConfigs,
  onNavigateProjects,
  onOpenConversation,
  onOpenProject,
  onOpenSettings,
  projects,
}: HomePageProps) {
  const activeProject = projects[0] ?? null;
  const initialStep = useMemo(
    () => workflowSteps.find((step) => getStepStatus(step.key, activeProject) !== "已完成") ?? workflowSteps[0],
    [activeProject],
  );
  const [selectedStepKey, setSelectedStepKey] = useState(initialStep.key);
  const selectedStep = workflowSteps.find((step) => step.key === selectedStepKey) ?? initialStep;
  const selectedStatus = getStepStatus(selectedStep.key, activeProject);

  useEffect(() => {
    setSelectedStepKey(initialStep.key);
  }, [initialStep.key]);

  function navigateToStep(route: WorkflowRoute) {
    if (route === "projects") return onNavigateProjects();
    if (route === "settings") return onOpenSettings();
    if (!activeProject) return onNavigateProjects();
    if (route === "conversations") return onOpenConversation(activeProject.localId);
    return onOpenProject(activeProject.localId);
  }

  return (
    <section className="guided-workflow-page" aria-label="推荐创作流程">
      <header className="guided-workflow-header">
        <div>
          <div className="section-title">
            <Sparkles aria-hidden="true" size={18} />
            <p>从灵感对话到章节正文</p>
          </div>
          <h2>推荐创作流程</h2>
          <span>按步骤推进；只有作者确认过的内容才会进入作品企划和后续创作。</span>
        </div>
        <button className="secondary-action" onClick={onNavigateProjects} type="button">
          创建或选择项目
        </button>
      </header>

      <div className="guided-workflow-summary">
        <div className="workflow-progress-card" aria-live="polite">
          <span>当前进度</span>
          <strong>{getOverallProgress(activeProject)}%</strong>
          <progress
            aria-label={`已完成 ${getCompletedSteps(activeProject)} / ${workflowSteps.length} 个步骤`}
            className="workflow-progress-track"
            max={100}
            value={getOverallProgress(activeProject)}
          />
          <small>
            {activeProject
              ? `${getCompletedSteps(activeProject)}/${workflowSteps.length} 个步骤已完成`
              : "创建项目后开始记录进度"}
          </small>
        </div>

        <div className="workflow-principle-card">
          <span>创作原则</span>
          <h3>先聊清楚，再确认写入</h3>
          <p>创作对话不会自动变成作品企划。你确认提炼结果后，内容才会影响后续计划和正文。</p>
        </div>
      </div>

      {loading ? (
        <div aria-busy="true" className="loading-state" role="status">
          <strong>正在恢复本地创作进度</strong>
          <span>读取完成后会显示可继续的步骤。</span>
        </div>
      ) : (
        <div className="guided-workflow-content">
          <WorkflowNavigation
            activeProject={activeProject}
            onSelect={setSelectedStepKey}
            selectedStepKey={selectedStep.key}
          />
          <WorkflowDetail
            activeProject={activeProject}
            modelCount={modelConfigs.length}
            onAction={() => navigateToStep(selectedStep.routeHint)}
            status={selectedStatus}
            step={selectedStep}
          />
        </div>
      )}
    </section>
  );
}
