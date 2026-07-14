import type { ConversationCategory, GenerationJobStatus } from "../../api/conversations";

export const categoryLabels: Record<ConversationCategory, string> = {
  brainstorm: "灵感讨论",
  character: "人物塑造",
  worldbuilding: "世界观",
  plot: "剧情推进",
  general: "综合讨论",
};

export const jobStatusLabels: Record<GenerationJobStatus, string> = {
  queued: "已排队",
  preparing_context: "整理上下文",
  requesting_model: "请求模型",
  streaming: "正在回复",
  validating: "校验回复",
  saving: "保存消息",
  completed: "已完成",
  failed: "失败",
  cancelled: "已取消",
  interrupted: "已中断",
};
