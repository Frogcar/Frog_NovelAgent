import { ArrowLeft, BookOpenText, LayoutDashboard, MessageSquareText, NotebookPen, ScrollText } from "lucide-react";
import type { ReactNode } from "react";
import type { Stage } from "../../api/stages";
import "./stages.css";

export type StageTab = "dashboard" | "conversation" | "backgrounds" | "planning" | "writing";

type Props = {
  active: StageTab;
  children: ReactNode;
  onBack: () => void;
  onNavigate: (tab: StageTab) => void;
  stage: Stage;
};

const tabs = [
  { key: "dashboard", label: "阶段控制台", icon: LayoutDashboard },
  { key: "conversation", label: "阶段对话", icon: MessageSquareText },
  { key: "backgrounds", label: "背景管理", icon: BookOpenText },
  { key: "planning", label: "阶段规划", icon: ScrollText },
  { key: "writing", label: "写作", icon: NotebookPen },
] as const;

export function StageLayout({ active, children, onBack, onNavigate, stage }: Props) {
  return (
    <section className="stage-workspace">
      <header className="stage-workspace-header">
        <button className="stage-back" onClick={onBack} type="button">
          <ArrowLeft size={16} aria-hidden="true" /> 返回项目
        </button>
        <div>
          <span>阶段 {stage.stageNumber}</span>
          <h2>{stage.name}</h2>
          <p>{stage.summary || "补充这个阶段的范围和主要变化。"}</p>
        </div>
        <span className={`stage-status stage-status-${stage.status}`}>{stageStatus(stage.status)}</span>
      </header>
      <nav className="stage-tabs" aria-label="阶段工作区">
        {tabs.map((tab) => {
          const Icon = tab.icon;
          return (
            <button
              aria-current={active === tab.key ? "page" : undefined}
              className={active === tab.key ? "active" : ""}
              key={tab.key}
              onClick={() => onNavigate(tab.key)}
              type="button"
            >
              <Icon size={16} aria-hidden="true" /> {tab.label}
            </button>
          );
        })}
      </nav>
      <div className="stage-workspace-content">{children}</div>
    </section>
  );
}

function stageStatus(status: Stage["status"]) {
  return { draft: "准备中", active: "进行中", completed: "已完成", archived: "已归档" }[status];
}
