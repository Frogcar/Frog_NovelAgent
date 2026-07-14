import { Check, Circle, LockKeyhole } from "lucide-react";
import type { Project } from "../../api/client";
import type { WorkflowStep } from "../../domain/workflow";

type WorkflowDetailProps = {
  activeProject: Project | null;
  modelCount: number;
  onAction: () => void;
  status: string;
  step: WorkflowStep;
};

export function WorkflowDetail({ activeProject, modelCount, onAction, status, step }: WorkflowDetailProps) {
  const canOpen = step.available && (step.key === "project" || Boolean(activeProject));
  const helper = getAvailabilityMessage(step.key, activeProject, modelCount, step.available);

  return (
    <article className="workflow-step-detail">
      <header>
        <span>
          第 {workflowStepNumber(step.key)} 步 · {status}
        </span>
        <h3>{step.label}</h3>
        <p>{step.description}</p>
      </header>

      <div className="workflow-detail-grid">
        <section>
          <h4>示例提示词</h4>
          <p>{step.example}</p>
        </section>
        <section>
          <h4>本步产物</h4>
          <ul>
            {step.outputs.map((output) => (
              <li key={output}>{output}</li>
            ))}
          </ul>
        </section>
      </div>

      <section className="workflow-checklist">
        <h4>完成前检查</h4>
        <ul>
          {step.checks.map((check) => (
            <li key={check}>
              {status === "已完成" ? <Check aria-hidden="true" size={16} /> : <Circle aria-hidden="true" size={16} />}
              {check}
            </li>
          ))}
        </ul>
      </section>

      <footer>
        <span>{helper}</span>
        <button className="primary-action" disabled={!canOpen} onClick={onAction} type="button">
          {!step.available && <LockKeyhole aria-hidden="true" size={16} />}
          {step.actionLabel}
        </button>
      </footer>
    </article>
  );
}

function getAvailabilityMessage(stepKey: string, project: Project | null, modelCount: number, available: boolean) {
  if (!available) return "该能力尚未开发，不会提前写入或伪造项目数据。";
  if (stepKey !== "project" && !project) return "请先创建或选择一个项目。";
  if (stepKey === "model" && modelCount === 0) return "还没有模型配置，可以先添加一个兼容 OpenAI 接口的模型。";
  return "点击按钮可进入当前可执行的创作入口。";
}

function workflowStepNumber(stepKey: string) {
  return ["project", "model", "conversation", "project_plan", "chapter_plan", "draft", "approved"].indexOf(stepKey) + 1;
}
