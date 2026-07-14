import type { RefObject } from "react";
import type { CanonEntry, Character, Relationship, StoryThread } from "../../api/memory";
import type { MemoryEntity, MemoryKind } from "./memory-types";

type Props = {
  characters: Character[];
  initial: MemoryEntity | null;
  inputRef: RefObject<HTMLInputElement | null>;
  kind: MemoryKind;
};

export function MemoryItemFields({ characters, initial, inputRef, kind }: Props) {
  if (kind === "canon") return <CanonFields initial={initial as CanonEntry | null} inputRef={inputRef} />;
  if (kind === "character") return <CharacterFields initial={initial as Character | null} inputRef={inputRef} />;
  if (kind === "thread") return <ThreadFields initial={initial as StoryThread | null} inputRef={inputRef} />;
  return <RelationshipFields characters={characters} initial={initial as Relationship | null} inputRef={inputRef} />;
}

function CanonFields({
  initial,
  inputRef,
}: {
  initial: CanonEntry | null;
  inputRef: RefObject<HTMLInputElement | null>;
}) {
  return (
    <>
      <Field defaultValue={initial?.name} label="名称" name="name" required inputRef={inputRef} />
      <Field defaultValue={initial?.category} label="分类" name="category" required />
      <TextField defaultValue={initial?.summary} label="摘要" name="summary" />
      <TextField defaultValue={initial?.content} label="正式内容" name="content" wide />
    </>
  );
}

function CharacterFields({
  initial,
  inputRef,
}: {
  initial: Character | null;
  inputRef: RefObject<HTMLInputElement | null>;
}) {
  return (
    <>
      <Field defaultValue={initial?.name} label="姓名" name="name" required inputRef={inputRef} />
      <Field defaultValue={initial?.roleType} label="角色类型" name="roleType" />
      <TextField defaultValue={initial?.summary} label="人物摘要" name="summary" wide />
      <TextField defaultValue={initial?.coreGoal} label="核心目标" name="coreGoal" />
      <TextField defaultValue={initial?.conflict} label="主要冲突" name="conflict" />
      <TextField defaultValue={initial?.growthArc} label="成长弧线" name="growthArc" />
      <TextField defaultValue={initial?.secretOrTwist} label="秘密或反转" name="secretOrTwist" />
      <TextField defaultValue={initial?.extraNotes} label="补充说明" name="extraNotes" wide />
    </>
  );
}

function ThreadFields({
  initial,
  inputRef,
}: {
  initial: StoryThread | null;
  inputRef: RefObject<HTMLInputElement | null>;
}) {
  return (
    <>
      <Field defaultValue={initial?.title} label="标题" name="title" required inputRef={inputRef} />
      <SelectField defaultValue={initial?.type ?? "main"} label="类型" name="type" options={threadTypes} />
      <TextField defaultValue={initial?.description} label="故事线说明" name="description" wide />
      <SelectField defaultValue={initial?.status ?? "active"} label="状态" name="status" options={threadStatuses} />
    </>
  );
}

function RelationshipFields({
  characters,
  initial,
  inputRef,
}: {
  characters: Character[];
  initial: Relationship | null;
  inputRef: RefObject<HTMLInputElement | null>;
}) {
  const options = characters.map((item) => [item.localId, item.name]);
  return (
    <>
      <SelectField defaultValue={initial?.fromCharacterId} label="人物一" name="from" options={options} />
      <SelectField defaultValue={initial?.toCharacterId} label="人物二" name="to" options={options} />
      <Field defaultValue={initial?.relationshipType} label="关系类型" name="type" required inputRef={inputRef} />
      <TextField defaultValue={initial?.description} label="关系说明" name="description" wide />
    </>
  );
}

function Field({
  defaultValue = "",
  inputRef,
  label,
  name,
  required = false,
}: {
  defaultValue?: string;
  inputRef?: RefObject<HTMLInputElement | null>;
  label: string;
  name: string;
  required?: boolean;
}) {
  return (
    <label>
      {label}
      <input defaultValue={defaultValue} name={name} ref={inputRef} required={required} />
    </label>
  );
}
function TextField({
  defaultValue = "",
  label,
  name,
  wide = false,
}: {
  defaultValue?: string;
  label: string;
  name: string;
  wide?: boolean;
}) {
  return (
    <label className={wide ? "wide" : ""}>
      {label}
      <textarea defaultValue={defaultValue} name={name} rows={3} />
    </label>
  );
}
function SelectField({
  defaultValue,
  label,
  name,
  options,
}: {
  defaultValue?: string;
  label: string;
  name: string;
  options: string[][];
}) {
  return (
    <label>
      {label}
      <select defaultValue={defaultValue} name={name}>
        {options.map(([value, text]) => (
          <option key={value} value={value}>
            {text}
          </option>
        ))}
      </select>
    </label>
  );
}

const threadTypes = [
  ["main", "主线"],
  ["subplot", "支线"],
  ["foreshadowing", "伏笔"],
  ["promise", "叙事承诺"],
];
const threadStatuses = [
  ["planned", "计划中"],
  ["active", "进行中"],
  ["resolved", "已解决"],
  ["abandoned", "已放弃"],
];
