import { CheckCircle2, Circle, FileText } from "lucide-react";
import type { Chapter } from "../../api/writing";

type Props = { chapters: Chapter[]; selectedId: string | null; onSelect: (id: string) => void };

export function ChapterNavigator({ chapters, selectedId, onSelect }: Props) {
  return (
    <aside className="writing-panel chapter-navigator" aria-label="章节列表">
      <div className="writing-panel-title">
        <div>
          <span>写作进度</span>
          <h3>章节</h3>
        </div>
        <strong>
          {chapters.filter((item) => item.status === "approved").length}/{chapters.length}
        </strong>
      </div>
      {chapters.length === 0 ? (
        <p className="writing-empty">请先在“章节规划”中批准至少一个章节规划。</p>
      ) : (
        <ol className="chapter-nav-list">
          {chapters.map((chapter) => (
            <li key={chapter.localId}>
              <button
                className={chapter.localId === selectedId ? "selected" : ""}
                onClick={() => onSelect(chapter.localId)}
                type="button"
              >
                {chapter.status === "approved" ? (
                  <CheckCircle2 aria-hidden size={17} />
                ) : chapter.currentRevision ? (
                  <FileText aria-hidden size={17} />
                ) : (
                  <Circle aria-hidden size={17} />
                )}
                <span>
                  <small>第 {chapter.chapterNumber} 章</small>
                  <strong>{chapter.title}</strong>
                </span>
              </button>
            </li>
          ))}
        </ol>
      )}
    </aside>
  );
}
