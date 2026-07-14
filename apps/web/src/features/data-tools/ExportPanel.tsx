import { BookOpen, FileText } from "lucide-react";
import type { Project } from "../../api/client";
import type { Chapter } from "../../api/writing";

type Props = {
  busy: boolean;
  chapters: Chapter[];
  includeDrafts: boolean;
  onExportBook: () => void;
  onExportChapter: () => void;
  onIncludeDraftsChange: (value: boolean) => void;
  onProjectChange: (projectId: string) => void;
  onSelectedChapterChange: (chapterId: string) => void;
  projects: Project[];
  selectedChapterId: string;
  selectedProjectId: string;
};

export function ExportPanel(props: Props) {
  return (
    <section className="data-tool-card">
      <header>
        <BookOpen aria-hidden size={20} />
        <div>
          <h3>Markdown 导出</h3>
          <p>按章节顺序导出作者正文，不包含模型配置、内部任务或密钥引用。</p>
        </div>
      </header>
      <label>
        项目
        <select
          disabled={props.busy}
          onChange={(event) => props.onProjectChange(event.target.value)}
          value={props.selectedProjectId}
        >
          <option value="">选择项目</option>
          {props.projects.map((project) => (
            <option key={project.localId} value={project.localId}>
              {project.title}
            </option>
          ))}
        </select>
      </label>
      <label>
        单章
        <select
          disabled={props.busy || !props.selectedProjectId}
          onChange={(event) => props.onSelectedChapterChange(event.target.value)}
          value={props.selectedChapterId}
        >
          <option value="">选择章节</option>
          {props.chapters.map((chapter) => (
            <option key={chapter.localId} value={chapter.localId}>
              第 {chapter.chapterNumber} 章 · {chapter.title}
            </option>
          ))}
        </select>
      </label>
      <label className="data-tool-check">
        <input
          checked={props.includeDrafts}
          onChange={(event) => props.onIncludeDraftsChange(event.target.checked)}
          type="checkbox"
        />
        未确认章节使用当前草稿版本
      </label>
      <div className="data-tool-actions">
        <button
          className="secondary-action"
          disabled={props.busy || !props.selectedChapterId}
          onClick={props.onExportChapter}
          type="button"
        >
          <FileText size={16} />
          导出单章
        </button>
        <button
          className="primary-action"
          disabled={props.busy || !props.selectedProjectId}
          onClick={props.onExportBook}
          type="button"
        >
          <BookOpen size={16} />
          导出全书
        </button>
      </div>
    </section>
  );
}
