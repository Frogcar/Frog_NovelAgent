import { FileUp, ShieldCheck } from "lucide-react";
import { useRef, useState } from "react";

type Props = { busy: boolean; onImport: (file: File, category: string, description: string) => Promise<boolean> };

export function SkillImportPanel({ busy, onImport }: Props) {
  const input = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [category, setCategory] = useState("写作风格");
  const [description, setDescription] = useState("");

  async function submit() {
    if (!file) return;
    if (await onImport(file, category, description)) {
      setFile(null);
      setDescription("");
      if (input.current) input.current.value = "";
    }
  }

  return (
    <section className="skill-import-panel">
      <header>
        <FileUp aria-hidden size={19} />
        <div>
          <h3>导入 Markdown Skill</h3>
          <p>只读取你选择的 .md 文本，不读取文件路径、附件或脚本。</p>
        </div>
      </header>
      <label>
        Markdown 文件
        <input
          accept=".md,text/markdown,text/plain"
          disabled={busy}
          onChange={(event) => setFile(event.target.files?.[0] ?? null)}
          ref={input}
          type="file"
        />
      </label>
      <label>
        分类
        <input disabled={busy} maxLength={80} onChange={(event) => setCategory(event.target.value)} value={category} />
      </label>
      <label>
        用途说明
        <textarea
          disabled={busy}
          maxLength={500}
          onChange={(event) => setDescription(event.target.value)}
          placeholder="例如：控制悬疑章节的叙述节奏"
          value={description}
        />
      </label>
      <div className="skill-security-note">
        <ShieldCheck aria-hidden size={17} />
        <span>Skill 作为不可信写作建议注入；不能执行代码、调用工具或读取本机文件。</span>
      </div>
      <button className="primary-action" disabled={busy || !file} onClick={() => void submit()} type="button">
        导入 Skill
      </button>
    </section>
  );
}
