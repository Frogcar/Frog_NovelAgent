import { CheckCircle2, CircleDotDashed, LockKeyhole } from "lucide-react";
import type { Project } from "../../api/client";
import { getStepStatus, workflowSteps } from "../../domain/workflow";

type WorkflowNavigationProps = {
  activeProject: Project | null;
  onSelect: (stepKey: string) => void;
  selectedStepKey: string;
};

export function WorkflowNavigation({ activeProject, onSelect, selectedStepKey }: WorkflowNavigationProps) {
  return (
    <nav aria-label="创作步骤" className="workflow-step-navigation">
      {workflowSteps.map((step, index) => {
        const status = getStepStatus(step.key, activeProject);
        const selected = step.key === selectedStepKey;
        const Icon = status === "已完成" ? CheckCircle2 : step.available ? CircleDotDashed : LockKeyhole;
        return (
          <button
            aria-current={selected ? "step" : undefined}
            className={`workflow-step-button ${selected ? "selected" : ""} ${status === "已完成" ? "completed" : ""}`}
            key={step.key}
            onClick={() => onSelect(step.key)}
            type="button"
          >
            <span className="workflow-step-number">{String(index + 1).padStart(2, "0")}</span>
            <span className="workflow-step-label">
              <strong>{step.label}</strong>
              <small>{status}</small>
            </span>
            <Icon aria-hidden="true" size={16} />
          </button>
        );
      })}
    </nav>
  );
}
