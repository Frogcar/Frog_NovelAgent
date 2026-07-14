import type { CanonEntry, Character, Relationship, StoryThread } from "../../api/memory";

export type MemoryKind = "canon" | "character" | "thread" | "relationship";
export type MemoryEntity = CanonEntry | Character | StoryThread | Relationship;

export const memoryKindLabels: Record<MemoryKind, string> = {
  canon: "世界观",
  character: "人物",
  thread: "故事线",
  relationship: "人物关系",
};
