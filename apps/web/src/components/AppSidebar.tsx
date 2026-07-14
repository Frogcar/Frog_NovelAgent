import {
  BookOpen,
  FolderKanban,
  Home,
  LayoutDashboard,
  MessageSquareText,
  Settings,
  WandSparkles,
  HardDriveDownload,
  LifeBuoy,
} from "lucide-react";
import type { HealthStatus } from "../api/client";
import "./app-sidebar.css";

export type NavigationKey =
  "home" | "projects" | "dashboard" | "conversations" | "planning" | "skills" | "data_tools" | "support" | "settings";

const navItems: Array<{ key: NavigationKey; label: string; icon: typeof Home }> = [
  { key: "home", label: "首页", icon: Home },
  { key: "projects", label: "项目列表", icon: FolderKanban },
  { key: "dashboard", label: "项目控制台", icon: LayoutDashboard },
  { key: "conversations", label: "创作对话", icon: MessageSquareText },
  { key: "skills", label: "Skill 管理", icon: WandSparkles },
  { key: "data_tools", label: "备份与导出", icon: HardDriveDownload },
  { key: "support", label: "隐私与诊断", icon: LifeBuoy },
  { key: "settings", label: "模型设置", icon: Settings },
];

type AppSidebarProps = {
  activeRoute: NavigationKey;
  health: HealthStatus | null;
  healthError: string | null;
  onNavigate: (key: NavigationKey) => void;
};

export function AppSidebar({ activeRoute, health, healthError, onNavigate }: AppSidebarProps) {
  return (
    <aside className="sidebar" aria-label="主导航">
      <div className="brand">
        <div className="brand-mark">
          <BookOpen aria-hidden="true" size={20} />
        </div>
        <div>
          <strong>AI 小说创作 Agent</strong>
          <span>本地优先创作工作台</span>
        </div>
      </div>

      <nav className="nav-list">
        {navItems.map((item) => {
          const Icon = item.icon;
          return (
            <button
              aria-current={item.key === activeRoute ? "page" : undefined}
              className={item.key === activeRoute ? "nav-item active" : "nav-item"}
              key={item.key}
              onClick={() => onNavigate(item.key)}
              type="button"
            >
              <Icon aria-hidden="true" size={18} />
              {item.label}
            </button>
          );
        })}
      </nav>

      <div className="backend-status" role="status">
        <span className={health ? "status-dot ok" : "status-dot"} />
        <div>
          <strong>{health ? "后端已连接" : "后端未连接"}</strong>
          <span>{health ? `服务：${health.service}` : (healthError ?? "等待健康检查")}</span>
        </div>
      </div>
    </aside>
  );
}
