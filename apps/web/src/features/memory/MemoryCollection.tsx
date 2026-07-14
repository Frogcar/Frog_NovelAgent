import { ArrowLeft, Pencil, Plus, Trash2 } from "lucide-react";

export type MemoryDisplayItem = {
  id: string;
  title: string;
  meta: string;
  description: string;
};

type Actions = {
  onAdd: () => void;
  onDelete: (id: string) => void;
  onEdit: (id: string) => void;
};

type CardProps = Actions & {
  items: MemoryDisplayItem[];
  onViewAll: () => void;
  title: string;
};

export function MemoryCollectionCard({ items, onAdd, onDelete, onEdit, onViewAll, title }: CardProps) {
  const visibleItems = items.slice(0, 3);
  return (
    <section className="memory-card memory-collection-card">
      <header className="memory-collection-heading">
        <div>
          <h3>{title}</h3>
          <span>{items.length} 条</span>
        </div>
        <button className="memory-add-action" onClick={onAdd} type="button">
          <Plus aria-hidden size={15} /> 新增
        </button>
      </header>
      {visibleItems.length ? (
        <MemoryItems items={visibleItems} onDelete={onDelete} onEdit={onEdit} />
      ) : (
        <p className="memory-collection-empty">还没有内容，点击“新增”补充。</p>
      )}
      {items.length > 3 && (
        <button className="memory-view-all" onClick={onViewAll} type="button">
          查看全部 {items.length} 条
        </button>
      )}
    </section>
  );
}

type ViewProps = Actions & {
  items: MemoryDisplayItem[];
  onBack: () => void;
  title: string;
};

export function MemoryCollectionView({ items, onAdd, onBack, onDelete, onEdit, title }: ViewProps) {
  return (
    <section className="memory-collection-view">
      <button className="memory-back-button" onClick={onBack} type="button">
        <ArrowLeft aria-hidden size={16} /> 返回作品企划
      </button>
      <header className="memory-detail-heading">
        <div>
          <p>项目内容分类</p>
          <h2>{title}</h2>
          <span>共 {items.length} 条，可在这里编辑或直接删除。</span>
        </div>
        <button className="primary-action" onClick={onAdd} type="button">
          <Plus aria-hidden size={16} /> 新增{title}
        </button>
      </header>
      {items.length ? (
        <MemoryItems expanded items={items} onDelete={onDelete} onEdit={onEdit} />
      ) : (
        <div className="memory-detail-empty">这个分类还没有内容。</div>
      )}
    </section>
  );
}

function MemoryItems({
  expanded = false,
  items,
  onDelete,
  onEdit,
}: Pick<CardProps, "items" | "onDelete" | "onEdit"> & { expanded?: boolean }) {
  return (
    <ul className={expanded ? "memory-entry-list expanded" : "memory-entry-list"}>
      {items.map((item) => (
        <li key={item.id}>
          <div className="memory-entry-copy">
            <span>{item.meta}</span>
            <strong>{item.title}</strong>
            <p>{item.description || "暂无说明"}</p>
          </div>
          <div className="memory-entry-actions">
            <button aria-label={`编辑 ${item.title}`} onClick={() => onEdit(item.id)} type="button">
              <Pencil aria-hidden size={14} /> 编辑
            </button>
            <button
              aria-label={`删除 ${item.title}`}
              className="danger-text"
              onClick={() => onDelete(item.id)}
              type="button"
            >
              <Trash2 aria-hidden size={14} /> 删除
            </button>
          </div>
        </li>
      ))}
    </ul>
  );
}
