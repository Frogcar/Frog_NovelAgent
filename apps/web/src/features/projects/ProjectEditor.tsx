import { FormEvent, useEffect, useState } from "react";
import type { ModelConfig, Project, ProjectInput } from "../../api/client";

type ProjectFormState = Omit<ProjectInput, "tags"> & { tags: string };

const emptyForm: ProjectFormState = {
  title: "",
  genre: "",
  tags: "",
  narrativePerspective: "",
  pace: "",
  targetLength: "",
  summary: "",
  defaultModelConfigId: null,
};

type ProjectEditorProps = {
  error: string | null;
  modelConfigs: ModelConfig[];
  onCancel: () => void;
  onSubmit: (payload: ProjectInput) => Promise<void>;
  project: Project | null;
  saving: boolean;
};

export function ProjectEditor({ error, modelConfigs, onCancel, onSubmit, project, saving }: ProjectEditorProps) {
  const [form, setForm] = useState<ProjectFormState>(emptyForm);
  const selectedModel = modelConfigs.find((model) => model.localId === form.defaultModelConfigId);
  const selectedModelMissing = Boolean(form.defaultModelConfigId && !selectedModel);

  useEffect(() => {
    setForm(
      project
        ? {
            title: project.title,
            genre: project.genre,
            tags: project.tags.join(", "),
            narrativePerspective: project.narrativePerspective,
            pace: project.pace,
            targetLength: project.targetLength,
            summary: project.summary,
            defaultModelConfigId: project.defaultModelConfigId,
          }
        : emptyForm,
    );
  }, [project]);

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void onSubmit({
      ...form,
      title: form.title.trim(),
      tags: form.tags
        .split(/[，,]/)
        .map((tag) => tag.trim())
        .filter(Boolean),
    });
  }

  return (
    <form className="settings-form project-editor" onSubmit={handleSubmit}>
      <div className="form-heading">
        <div>
          <h2>{project ? "编辑项目" : "创建小说项目"}</h2>
          <p>{project ? "修改项目基础信息和默认模型。" : "先填写必要信息，其余内容可以稍后完善。"}</p>
        </div>
        {project && (
          <button className="link-button" onClick={onCancel} type="button">
            取消编辑
          </button>
        )}
      </div>
      <label htmlFor="project-title">
        作品标题
        <input
          id="project-title"
          onChange={(event) => setForm({ ...form, title: event.target.value })}
          placeholder="例如：长夜邮差"
          required
          value={form.title}
        />
      </label>
      <div className="form-row">
        <label htmlFor="project-genre">
          作品类型
          <input
            id="project-genre"
            onChange={(event) => setForm({ ...form, genre: event.target.value })}
            placeholder="都市 / 玄幻"
            value={form.genre}
          />
        </label>
        <label htmlFor="project-length">
          目标篇幅
          <input
            id="project-length"
            onChange={(event) => setForm({ ...form, targetLength: event.target.value })}
            placeholder="30 万字"
            value={form.targetLength}
          />
        </label>
      </div>
      <label htmlFor="project-tags">
        题材标签
        <input
          id="project-tags"
          onChange={(event) => setForm({ ...form, tags: event.target.value })}
          placeholder="悬疑, 群像, 成长"
          value={form.tags}
        />
      </label>
      <div className="form-row">
        <label htmlFor="project-perspective">
          叙事视角
          <input
            id="project-perspective"
            onChange={(event) => setForm({ ...form, narrativePerspective: event.target.value })}
            placeholder="第三人称有限视角"
            value={form.narrativePerspective}
          />
        </label>
        <label htmlFor="project-pace">
          故事节奏
          <input
            id="project-pace"
            onChange={(event) => setForm({ ...form, pace: event.target.value })}
            placeholder="快节奏 / 慢热"
            value={form.pace}
          />
        </label>
      </div>
      <label htmlFor="project-model">
        默认模型
        <select
          id="project-model"
          onChange={(event) => setForm({ ...form, defaultModelConfigId: event.target.value || null })}
          value={form.defaultModelConfigId ?? ""}
        >
          <option value="">稍后配置</option>
          {selectedModelMissing && (
            <option disabled value={form.defaultModelConfigId ?? ""}>
              原模型配置已归档，请重新选择
            </option>
          )}
          {modelConfigs.map((model) => (
            <option key={model.localId} value={model.localId}>
              {model.name} · {model.model} ·{" "}
              {model.lastTestStatus === "success"
                ? "已就绪"
                : model.lastTestStatus === "failed"
                  ? "测试失败"
                  : "未测试"}
            </option>
          ))}
        </select>
      </label>
      {form.defaultModelConfigId && (
        <p className={selectedModel?.lastTestStatus === "success" ? "model-choice-hint ready" : "model-choice-hint"}>
          {selectedModelMissing
            ? "原默认模型不可用，保存前请选择其他模型或“稍后配置”。"
            : selectedModel?.lastTestStatus === "success"
              ? "该模型最近一次连接测试成功。"
              : "该模型尚未就绪，请保存项目后到模型设置运行连接测试。"}
        </p>
      )}
      <label htmlFor="project-summary">
        简短简介
        <textarea
          id="project-summary"
          onChange={(event) => setForm({ ...form, summary: event.target.value })}
          rows={4}
          value={form.summary}
        />
      </label>
      {error && (
        <p className="sr-only" role="status">
          当前表单提示：{error}
        </p>
      )}
      <button className="primary-action" disabled={saving} type="submit">
        {saving ? "保存中..." : project ? "保存修改" : "创建项目"}
      </button>
    </form>
  );
}
