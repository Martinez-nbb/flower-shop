interface PaginationProps {
  page: number;
  pageSize: number;
  total: number;
  onPageChange: (page: number) => void;
}

export default function Pagination({ page, pageSize, total, onPageChange }: PaginationProps) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  const current = Math.min(page, pages);

  return (
    <div className="pagination">
      <button
        type="button"
        className="button button-secondary button-small"
        onClick={() => onPageChange(current - 1)}
        disabled={current <= 1}
      >
        Назад
      </button>
      <span className="pagination-info">
        Страница {current} из {pages} · всего записей: {total}
      </span>
      <button
        type="button"
        className="button button-secondary button-small"
        onClick={() => onPageChange(current + 1)}
        disabled={current >= pages}
      >
        Далее
      </button>
    </div>
  );
}
