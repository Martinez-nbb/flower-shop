import { useEffect, useState, type FormEvent } from "react";

import { api } from "../api";
import Alert from "../components/Alert";
import DataTable, { type TableColumn } from "../components/DataTable";
import Pagination from "../components/Pagination";
import { inferReportKind } from "../reportHelpers";
import type { ReportColumn, Row, SearchScope } from "../types";

export default function SearchPage() {
  const [scopes, setScopes] = useState<SearchScope[]>([]);
  const [scope, setScope] = useState("products");
  const [query, setQuery] = useState("");
  const [columns, setColumns] = useState<ReportColumn[]>([]);
  const [rows, setRows] = useState<Row[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [searched, setSearched] = useState(false);

  useEffect(() => {
    let active = true;
    api<SearchScope[]>("/api/search")
      .then((data) => {
        if (active) {
          setScopes(data);
        }
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : "Не удалось загрузить разделы поиска");
        }
      });
    return () => {
      active = false;
    };
  }, []);

  const current = scopes.find((item) => item.name === scope);

  const runSearch = async (targetPage: number) => {
    setError("");
    if (query.trim().length < 2) {
      setError("Введите не меньше двух символов для поиска");
      return;
    }
    setLoading(true);
    try {
      const params = new URLSearchParams({
        q: query.trim(),
        limit: "20",
        offset: String((targetPage - 1) * 20),
      });
      const data = await api<{ rows: Row[]; columns: ReportColumn[]; total: number }>(
        `/api/search/${encodeURIComponent(scope)}?${params}`,
      );
      setRows(data.rows);
      setColumns(data.columns);
      setTotal(data.total);
      setPage(targetPage);
      setSearched(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось выполнить поиск");
    } finally {
      setLoading(false);
    }
  };

  const handleSearch = (event: FormEvent) => {
    event.preventDefault();
    void runSearch(1);
  };

  const tableColumns: TableColumn[] = columns.map((column) => ({
    name: column.name,
    label: column.label,
    kind: inferReportKind(column.name, column.label),
  }));

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <h1>Поиск</h1>
          <p className="muted">Поиск объединяет несколько таблиц и показывает связанные данные в одной строке.</p>
        </div>
      </div>

      <div className="tabs" role="tablist" aria-label="Разделы поиска">
        {scopes.map((item) => (
          <button
            type="button"
            role="tab"
            aria-selected={scope === item.name}
            key={item.name}
            className={scope === item.name ? "tab tab-active" : "tab"}
            onClick={() => {
              setScope(item.name);
              setRows([]);
              setPage(1);
              setTotal(0);
              setSearched(false);
              setError("");
            }}
          >
            {item.label}
          </button>
        ))}
      </div>

      <div className="card search-card">
        <h2>{current?.label ?? "Поиск"}</h2>
        <p className="muted">{current?.description}</p>

        <form className="search-form" onSubmit={handleSearch}>
          <input
            className="input"
            type="search"
            placeholder={current?.placeholder ?? "Введите запрос"}
            aria-label="Поисковый запрос"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
          />
          <button type="submit" className="button button-primary" disabled={loading}>
            {loading ? "Ищем…" : "Найти"}
          </button>
        </form>

        {error && <Alert type="error">{error}</Alert>}

        {searched ? (
          <>
            <DataTable columns={tableColumns} rows={rows} rowKey={(row) => Object.values(row).join("|")} emptyText="Ничего не найдено. Попробуйте изменить запрос." />
            {rows.length > 0 && (
              <Pagination page={page} pageSize={20} total={total} onPageChange={(next) => void runSearch(next)} />
            )}
          </>
        ) : (
          <div className="empty-state">Введите запрос и нажмите «Найти»</div>
        )}
      </div>
    </div>
  );
}
