import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { api } from "../api";
import Alert from "../components/Alert";
import type { ViewMeta } from "../types";

const actionLabels: Record<string, string> = {
  insert: "Ввод данных",
  update: "Изменение",
  delete: "Удаление",
};

export default function ViewsPage() {
  const [views, setViews] = useState<ViewMeta[]>([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    api<ViewMeta[]>("/api/views")
      .then((data) => {
        if (active) {
          setViews(data);
        }
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : "Не удалось загрузить представления");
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
          <h1>Представления</h1>
          <p className="muted">
            Готовые выборки базы данных. Часть представлений позволяет вводить, изменять и удалять данные.
          </p>
        </div>
      </div>

      {error && <Alert type="error">{error}</Alert>}
      {loading && <div className="inline-loading">Загружаем список представлений…</div>}

      <div className="card-grid">
        {views.map((view) => (
          <Link to={`/views/${view.name}`} className="entity-card" key={view.name}>
            <div className="entity-card-head">
              <h2>{view.label}</h2>
            </div>
            <p>{view.description}</p>
            <div className="entity-card-footer">
              <span className="muted">Столбцов: {view.columns.length}</span>
              <span>
                {view.actions.map((action) => (
                  <span className="badge badge-success badge-small" key={action.kind}>
                    {actionLabels[action.kind] ?? action.label}
                  </span>
                ))}
              </span>
            </div>
          </Link>
        ))}
      </div>
    </div>
  );
}
