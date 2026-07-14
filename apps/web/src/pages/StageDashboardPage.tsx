import type { Stage } from "../api/stages";

type Props = {
  stage: Stage;
  onOpenConversation: () => void;
  onOpenBackgrounds: () => void;
  onOpenPlanning: () => void;
};

export function StageDashboardPage({ stage, onOpenConversation, onOpenBackgrounds, onOpenPlanning }: Props) {
  return (
    <div>
      <div className="stage-overview-grid">
        <Metric label="阶段对话" value={stage.conversationCount} helper="用于讨论当前阶段" />
        <Metric label="已确认背景" value={stage.backgroundCount} helper="六类阶段背景" />
        <Metric label="阶段规划" value={stage.planningReady ? "已生成" : "待生成"} helper="基于对话和背景" />
        <Metric
          label="正文进度"
          value={`${stage.draftedChapterCount}/${stage.plannedChapterCount}`}
          helper="已写 / 已规划章节"
        />
      </div>
      <div className="stage-overview-actions">
        <Action title="继续阶段对话" text="讨论当前阶段，并从对话中提炼背景。" onClick={onOpenConversation} />
        <Action title="整理阶段背景" text="查看世界观、规则、伏笔、人物、风格和笔记。" onClick={onOpenBackgrounds} />
        <Action title="生成阶段规划" text="背景稳定后，补充要求并单独生成规划。" onClick={onOpenPlanning} />
      </div>
    </div>
  );
}

function Metric({ helper, label, value }: { helper: string; label: string; value: number | string }) {
  return (
    <article className="stage-overview-card">
      <span>{label}</span>
      <strong>{value}</strong>
      <small>{helper}</small>
    </article>
  );
}
function Action({ onClick, text, title }: { onClick: () => void; text: string; title: string }) {
  return (
    <button onClick={onClick} type="button">
      <strong>{title}</strong>
      <span>{text}</span>
    </button>
  );
}
