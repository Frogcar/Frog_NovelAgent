import { useCallback, useEffect, useMemo, useState } from "react";
import {
  getHealthStatus,
  listModelConfigs,
  listProjects,
  resetRuntimeConfig,
  type HealthStatus,
  type ModelConfig,
  type Project,
} from "./api/client";
import { useHashRoute, type AppRoute } from "./app/routing";
import { AppSidebar, type NavigationKey } from "./components/AppSidebar";
import { BackendRecoveryBanner } from "./components/BackendRecoveryBanner";
import { ConversationPage } from "./pages/ConversationPage";
import { HomePage } from "./pages/HomePage";
import { ProjectDashboardPage } from "./pages/ProjectDashboardPage";
import { ProjectsPage } from "./pages/ProjectsPage";
import { ProjectPlanningPage } from "./pages/ProjectPlanningPage";
import { SettingsPage } from "./pages/SettingsPage";
import { SkillsPage } from "./pages/SkillsPage";
import { DataToolsPage } from "./pages/DataToolsPage";
import { SupportPage } from "./pages/SupportPage";
import { getStage, type Stage } from "./api/stages";
import { StageLayout, type StageTab } from "./features/stages/StageLayout";
import { StageDashboardPage } from "./pages/StageDashboardPage";
import { StageConversationPage } from "./pages/StageConversationPage";
import { StageBackgroundPage } from "./pages/StageBackgroundPage";
import { StagePlanningPage } from "./pages/StagePlanningPage";
import { StageWritingPage } from "./pages/StageWritingPage";

const pageTitles: Record<NavigationKey, string> = {
  home: "首页",
  projects: "项目列表",
  dashboard: "项目控制台",
  conversations: "创作对话",
  planning: "作品企划",
  skills: "Skill 管理",
  data_tools: "备份与导出",
  support: "隐私与诊断",
  settings: "模型设置",
};

export function App() {
  const { navigate, route } = useHashRoute();
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [projects, setProjects] = useState<Project[]>([]);
  const [modelConfigs, setModelConfigs] = useState<ModelConfig[]>([]);
  const [dataLoading, setDataLoading] = useState(true);
  const [dataError, setDataError] = useState<string | null>(null);
  const [backendState, setBackendState] = useState<"online" | "offline" | "recovering">("online");
  const [backendMessage, setBackendMessage] = useState("");
  const [selectedStage, setSelectedStage] = useState<Stage | null>(null);

  const refreshData = useCallback(async () => {
    setDataLoading(true);
    try {
      const [nextProjects, nextModelConfigs] = await Promise.all([listProjects(), listModelConfigs()]);
      setProjects(nextProjects);
      setModelConfigs(nextModelConfigs);
      setDataError(null);
    } catch (error: unknown) {
      setDataError(error instanceof Error ? error.message : "读取本地数据失败");
    } finally {
      setDataLoading(false);
    }
  }, []);

  useEffect(() => {
    void refreshHealth();
    void refreshData();
  }, [refreshData]);

  useEffect(() => {
    return window.novelRuntime?.onBackendStatus((status) => {
      setBackendState(status.status);
      setBackendMessage(status.message);
      if (status.status === "offline") {
        setHealth(null);
        setHealthError("本地后端意外退出");
      }
    });
  }, []);

  useEffect(() => {
    if (isStageRoute(route)) {
      void getStage(route.stageId)
        .then(setSelectedStage)
        .catch(() => setSelectedStage(null));
    } else {
      setSelectedStage(null);
    }
  }, [route]);

  const activeRoute: NavigationKey = isStageRoute(route) ? "dashboard" : route.page;
  const routeProjectId =
    route.page === "dashboard" || route.page === "conversations" || route.page === "planning" || isStageRoute(route)
      ? route.projectId
      : null;
  const selectedProject = projects.find((project) => project.localId === routeProjectId) ?? null;
  const pageTitle = useMemo(() => pageTitles[activeRoute], [activeRoute]);

  async function refreshHealth() {
    try {
      setHealth(await getHealthStatus());
      setHealthError(null);
      setBackendState("online");
    } catch (error: unknown) {
      setHealth(null);
      const message = error instanceof Error ? error.message : "无法连接本地后端";
      setHealthError(message);
      setBackendState("offline");
      setBackendMessage(message);
    }
  }

  async function restartBackend() {
    setBackendState("recovering");
    setBackendMessage("正在重新启动本地后端，请稍候。");
    try {
      if (window.novelRuntime) await window.novelRuntime.restartBackend();
      resetRuntimeConfig();
      await Promise.all([refreshHealth(), refreshData()]);
      setBackendState("online");
    } catch (error: unknown) {
      setBackendState("offline");
      setBackendMessage(error instanceof Error ? error.message : "本地服务重启失败，请查看日志后重试。");
    }
  }

  function navigateTo(key: NavigationKey) {
    if (key === "dashboard" || key === "conversations" || key === "planning") {
      const projectId = routeProjectId ?? projects[0]?.localId;
      if (key === "conversations") {
        navigate(projectId ? { page: "conversations", projectId } : { page: "projects" });
        return;
      }
      if (key === "planning") {
        navigate(projectId ? { page: "planning", projectId } : { page: "projects" });
        return;
      }
      navigate(projectId ? { page: "dashboard", projectId } : { page: "projects" });
      return;
    }
    navigate({ page: key });
  }

  return (
    <div className="app-shell">
      <AppSidebar activeRoute={activeRoute} health={health} healthError={healthError} onNavigate={navigateTo} />

      <main className={activeRoute === "conversations" || isStageRoute(route) ? "main-area immersive" : "main-area"}>
        {activeRoute !== "conversations" && !isStageRoute(route) && (
          <header className="topbar">
            <h1>{pageTitle}</h1>
          </header>
        )}

        <div className={activeRoute === "conversations" ? "page-content conversation-mode" : "page-content"}>
          {dataError && (
            <div className="error-banner" role="alert">
              <span>{dataError}</span>
              <button className="link-button" onClick={() => void refreshData()} type="button">
                重试
              </button>
            </div>
          )}
          {backendState !== "online" && (
            <BackendRecoveryBanner
              message={backendMessage}
              onRestart={() => void restartBackend()}
              restarting={backendState === "recovering"}
            />
          )}
          {activeRoute === "home" && (
            <HomePage
              loading={dataLoading}
              modelConfigs={modelConfigs}
              onNavigateProjects={() => navigate({ page: "projects" })}
              onOpenConversation={(projectId) => navigate({ page: "conversations", projectId })}
              onOpenProject={(projectId) => navigate({ page: "dashboard", projectId })}
              onOpenSettings={() => navigate({ page: "settings" })}
              projects={projects}
            />
          )}
          {activeRoute === "projects" && (
            <ProjectsPage
              modelConfigs={modelConfigs}
              onActiveProjectsChanged={refreshData}
              onOpenProject={(projectId) => navigate({ page: "dashboard", projectId })}
            />
          )}
          {route.page === "dashboard" &&
            (dataLoading ? (
              <PageLoading label="正在读取项目控制台" />
            ) : (
              <ProjectDashboardPage
                onBackToProjects={() => navigate({ page: "projects" })}
                onOpenConversation={() =>
                  navigate({ page: "conversations", projectId: selectedProject?.localId ?? "" })
                }
                onOpenProjectPlanning={() => navigate({ page: "planning", projectId: selectedProject?.localId ?? "" })}
                onOpenStage={(stageId) =>
                  navigate({ page: "stage_dashboard", projectId: selectedProject?.localId ?? "", stageId })
                }
                project={selectedProject}
              />
            ))}
          {route.page === "conversations" &&
            (dataLoading ? (
              <PageLoading label="正在恢复创作对话" />
            ) : (
              <ConversationPage
                modelConfigs={modelConfigs}
                onBackToProjects={() => navigate({ page: "projects" })}
                onOpenSettings={() => navigate({ page: "settings" })}
                onProjectChanged={refreshData}
                onSelectConversation={(conversationId) =>
                  navigate({ page: "conversations", projectId: route.projectId, conversationId })
                }
                project={selectedProject}
                selectedConversationId={route.conversationId}
              />
            ))}
          {route.page === "planning" && (
            <ProjectPlanningPage
              onBackToDashboard={() => navigate({ page: "dashboard", projectId: route.projectId })}
              project={selectedProject}
            />
          )}
          {isStageRoute(route) && selectedProject && selectedStage && (
            <StageLayout
              active={stageTab(route.page)}
              onBack={() => navigate({ page: "dashboard", projectId: route.projectId })}
              onNavigate={(tab) => navigate(stageRoute(tab, route.projectId, route.stageId))}
              stage={selectedStage}
            >
              {route.page === "stage_dashboard" && (
                <StageDashboardPage
                  onOpenBackgrounds={() =>
                    navigate({ page: "stage_backgrounds", projectId: route.projectId, stageId: route.stageId })
                  }
                  onOpenConversation={() =>
                    navigate({ page: "stage_conversations", projectId: route.projectId, stageId: route.stageId })
                  }
                  onOpenPlanning={() =>
                    navigate({ page: "stage_planning", projectId: route.projectId, stageId: route.stageId })
                  }
                  stage={selectedStage}
                />
              )}
              {route.page === "stage_conversations" && (
                <StageConversationPage
                  modelConfigs={modelConfigs}
                  onProjectChanged={refreshData}
                  onSelectConversation={(conversationId) =>
                    navigate({
                      page: "stage_conversations",
                      projectId: route.projectId,
                      stageId: route.stageId,
                      conversationId,
                    })
                  }
                  project={selectedProject}
                  selectedConversationId={route.conversationId}
                  stage={selectedStage}
                />
              )}
              {route.page === "stage_backgrounds" && <StageBackgroundPage stage={selectedStage} />}
              {route.page === "stage_planning" && <StagePlanningPage stage={selectedStage} />}
              {route.page === "stage_writing" && (
                <StageWritingPage
                  onOpenPlanning={() =>
                    navigate({ page: "stage_planning", projectId: route.projectId, stageId: route.stageId })
                  }
                  project={selectedProject}
                  stage={selectedStage}
                />
              )}
            </StageLayout>
          )}
          {activeRoute === "settings" && <SettingsPage modelConfigs={modelConfigs} onSaved={refreshData} />}
          {activeRoute === "skills" && <SkillsPage />}
          {activeRoute === "data_tools" && <DataToolsPage onRestored={refreshData} projects={projects} />}
          {activeRoute === "support" && <SupportPage />}
        </div>
      </main>
    </div>
  );
}

type StageAppRoute = Extract<
  AppRoute,
  { page: "stage_dashboard" | "stage_conversations" | "stage_backgrounds" | "stage_planning" | "stage_writing" }
>;

function isStageRoute(route: AppRoute): route is StageAppRoute {
  return (
    route.page === "stage_dashboard" ||
    route.page === "stage_conversations" ||
    route.page === "stage_backgrounds" ||
    route.page === "stage_planning" ||
    route.page === "stage_writing"
  );
}

function stageTab(
  page: "stage_dashboard" | "stage_conversations" | "stage_backgrounds" | "stage_planning" | "stage_writing",
): StageTab {
  return {
    stage_dashboard: "dashboard",
    stage_conversations: "conversation",
    stage_backgrounds: "backgrounds",
    stage_planning: "planning",
    stage_writing: "writing",
  }[page] as StageTab;
}

function stageRoute(tab: StageTab, projectId: string, stageId: string) {
  if (tab === "conversation") return { page: "stage_conversations" as const, projectId, stageId };
  if (tab === "backgrounds") return { page: "stage_backgrounds" as const, projectId, stageId };
  if (tab === "planning") return { page: "stage_planning" as const, projectId, stageId };
  if (tab === "writing") return { page: "stage_writing" as const, projectId, stageId };
  return { page: "stage_dashboard" as const, projectId, stageId };
}

function PageLoading({ label }: { label: string }) {
  return (
    <div aria-busy="true" className="loading-state" role="status">
      <strong>{label}</strong>
      <span>本地数据加载完成后会自动显示。</span>
    </div>
  );
}
