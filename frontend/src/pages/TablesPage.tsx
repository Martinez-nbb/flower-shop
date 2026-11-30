import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { api } from "../api";
import Alert from "../components/Alert";
import { useAuth } from "../auth";
import type { TableMeta } from "../types";

export default function TablesPage() {
  const { user } = useAuth();
  const [tables, setTables] = useState<TableMeta[]>([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    api<TableMeta[]>("/api/tables")
      .then((data) => {
        if (active) {
          setTables(data);
        }
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : "Не удалось загрузить справочники");
        }
      })
      .finally(() => {
        if (active) {
          setLoading(false);
        }
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <h1>Справочники</h1>
          <p className="muted">
            Таблицы предметной области. {user?.role === "admin"
              ? "Администратор может добавлять, изменять и удалять записи."
              : "Продавец может изменять клиентов, чеки, продажи и доставки."}
          </p>
        </div>
      </div>

      {error && <Alert type="error">{error}</Alert>}
      {loading && <div className="inline-loading">Загружаем список таблиц…</div>}

      <div className="card-grid">
        {tables.map((table) => (
          <Link to={`/tables/${table.name}`} className="entity-card" key={table.name}>
            <div className="entity-card-head">
              <h2>{table.label}</h2>
              <span className={table.can_write ? "badge badge-success" : "badge badge-muted"}>
                {table.can_write ? "Можно изменять" : "Только просмотр"}
              </span>
            </div>
            <p>{table.description}</p>
            <div className="entity-card-footer">
              <span className="muted">Полей: {table.columns.length}</span>
              <span className="link-arrow">Открыть →</span>
            </div>
          </Link>
        ))}
      </div>
    </div>
  );
}
