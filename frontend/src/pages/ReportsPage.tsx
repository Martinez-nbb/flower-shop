import { useEffect, useState } from "react";

import { api } from "../api";
import Alert from "../components/Alert";
import DataTable, { type TableColumn } from "../components/DataTable";
import Pagination from "../components/Pagination";
import { inferReportKind } from "../reportHelpers";
import type { Option, ReportMeta, Row } from "../types";

interface ReportFormProps {
  report: ReportMeta;
}

function ReportForm({ report }: ReportFormProps) {
  const [values, setValues] = useState<Record<string, string>>(() => {
    const initial: Record<string, string> = {};
    for (const param of report.params) {
      initial[param.name] = param.default === undefined || param.default === null ? "" : String(param.default);
    }
    return initial;
  });
  const [items, setItems] = useState<{ product_id: string; quantity: string }[]>([{ product_id: "", quantity: "1" }]);
  const [productOptions, setProductOptions] = useState<Option[]>([]);
  const [productQuery, setProductQuery] = useState("");
  const [clientOptions, setClientOptions] = useState<Option[]>([]);
  const [clientQuery, setClientQuery] = useState("");
  const [rows, setRows] = useState<Row[]>([]);
  const [totalRows, setTotalRows] = useState(0);
  const [limit, setLimit] = useState("20");
  const [page, setPage] = useState(1);
  const [lastPayload, setLastPayload] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [ran, setRan] = useState(false);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      const suffix = productQuery.trim()
        ? `?q=${encodeURIComponent(productQuery.trim())}`
        : "";
      void api<Option[]>(`/api/tables/products/options${suffix}`)
        .then(setProductOptions)
        .catch(() => undefined);
    }, productQuery ? 250 : 0);
    return () => window.clearTimeout(timer);
  }, [productQuery, report]);

  useEffect(() => {
    if (!report.params.some((param) => param.ref_table === "clients")) {
      return;
    }
    const timer = window.setTimeout(() => {
      const suffix = clientQuery.trim()
        ? `?q=${encodeURIComponent(clientQuery.trim())}`
        : "";
      void api<Option[]>(`/api/tables/clients/options${suffix}`)
        .then(setClientOptions)
        .catch(() => undefined);
    }, clientQuery ? 250 : 0);
    return () => window.clearTimeout(timer);
  }, [clientQuery, report]);

  const fetchReport = async (payload: Record<string, unknown>, targetPage: number) => {
    setLoading(true);
    setError("");
    try {
      const data = await api<{ rows: Row[]; total_rows: number }>(
        `/api/reports/${report.name}?limit=${limit}&offset=${(targetPage - 1) * Number(limit)}`,
        { method: "POST", body: payload },
      );
      setRows(data.rows);
      setTotalRows(data.total_rows);
      setPage(targetPage);
      setRan(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось построить отчёт");
      setRan(false);
    } finally {
      setLoading(false);
    }
  };

  const handleRun = async () => {
    setError("");
    const payload: Record<string, unknown> = {};

    for (const param of report.params) {
      const raw = values[param.name];
      if (!raw) {
        if (param.required) {
          setError(`Заполните поле «${param.label}»`);
          return;
        }
        continue;
      }
      if (param.kind === "int") {
        const number = Number(raw);
        if (!Number.isInteger(number)) {
          setError(`Поле «${param.label}» должно быть целым числом`);
          return;
        }
        if (param.min !== undefined && number < param.min) {
          setError(`Поле «${param.label}» должно быть не меньше ${param.min}`);
          return;
        }
        payload[param.name] = number;
      } else if (param.kind === "decimal") {
        const number = Number(raw.replace(",", "."));
        if (!Number.isFinite(number)) {
          setError(`Поле «${param.label}» должно быть числом`);
          return;
        }
        payload[param.name] = number;
      } else if (param.kind === "ref") {
        payload[param.name] = Number(raw);
      } else {
        payload[param.name] = raw;
      }
    }

    if (report.items) {
      const prepared: { product_id: number; quantity: number }[] = [];
      for (const item of items) {
        if (!item.product_id) {
          setError("Выберите товар в каждой позиции корзины");
          return;
        }
        const quantity = Number(item.quantity);
        if (!Number.isInteger(quantity) || quantity < 1) {
          setError("Количество должно быть целым числом не меньше 1");
          return;
        }
        prepared.push({ product_id: Number(item.product_id), quantity });
      }
      payload.items = prepared;
    }

    setLastPayload(payload);
    await fetchReport(payload, 1);
  };

  const columns: TableColumn[] = report.columns.map((column) => ({
    name: column.name,
    label: column.label,
    kind: inferReportKind(column.name, column.label),
    render:
      column.name === "needs_reorder"
        ? (row) => (
            <span className={row.needs_reorder ? "badge badge-warning" : "badge badge-muted"}>
              {row.needs_reorder ? "Да" : "Нет"}
            </span>
          )
        : undefined,
  }));

  return (
    <div className="card report-card">
      <h2>{report.label}</h2>
      <p className="muted">{report.description}</p>

      <div className="report-form print-hide">
        {report.params.map((param) => (
          <label className="field" key={param.name}>
            <span className="field-label">
              {param.label}
              {param.required && <span className="required-mark"> *</span>}
            </span>
            {param.kind === "ref" ? (
              <>
                <div className="client-search">
                  <input
                    className="input"
                    type="search"
                    placeholder="Фамилия или номер клиента"
                    aria-label="Поиск клиента"
                    value={clientQuery}
                    onChange={(event) => setClientQuery(event.target.value)}
                  />
                </div>
                <select
                  className="input"
                  value={values[param.name] ?? ""}
                  onChange={(event) =>
                    setValues((current) => ({ ...current, [param.name]: event.target.value }))
                  }
                >
                  <option value="">Без клиента</option>
                  {(param.ref_table === "clients" ? clientOptions : []).map((option) => (
                    <option key={option.id} value={option.id}>
                      {option.label}
                    </option>
                  ))}
                </select>
              </>
            ) : (
              <input
                className="input"
                type={param.kind === "date" ? "date" : "number"}
                step={param.kind === "decimal" ? "0.01" : "1"}
                min={param.min}
                max={param.max}
                value={values[param.name] ?? ""}
                onChange={(event) =>
                  setValues((current) => ({ ...current, [param.name]: event.target.value }))
                }
              />
            )}
          </label>
        ))}

        {report.items && (
          <div className="report-items">
            <h3>Корзина для расчёта</h3>
            <input
              className="input"
              type="search"
              placeholder="Найти товар: роза, тюльпан, ваза"
              aria-label="Поиск товара"
              value={productQuery}
              onChange={(event) => setProductQuery(event.target.value)}
            />
            {items.map((item, index) => (
              <div className="report-item-row" key={index}>
                <select
                  className="input"
                  aria-label={`Товар ${index + 1}`}
                  value={item.product_id}
                  onChange={(event) =>
                    setItems((current) =>
                      current.map((value, i) =>
                        i === index ? { ...value, product_id: event.target.value } : value,
                      ),
                    )
                  }
                >
                  <option value="">Выберите товар</option>
                  {productOptions.map((option) => (
                    <option key={option.id} value={option.id}>
                      {option.label}
                    </option>
                  ))}
                </select>
                <input
                  className="input input-short"
                  type="number"
                  min="1"
                  step="1"
                  aria-label={`Количество ${index + 1}`}
                  value={item.quantity}
                  onChange={(event) =>
                    setItems((current) =>
                      current.map((value, i) =>
                        i === index ? { ...value, quantity: event.target.value } : value,
                      ),
                    )
                  }
                />
                <button
                  type="button"
                  className="button button-secondary button-small"
                  disabled={items.length === 1}
                  onClick={() => setItems((current) => current.filter((_, i) => i !== index))}
                >
                  Убрать
                </button>
              </div>
            ))}
            <button
              type="button"
              className="button button-secondary button-small"
              onClick={() => setItems((current) => [...current, { product_id: "", quantity: "1" }])}
            >
              Добавить товар
            </button>
          </div>
        )}

        {error && <Alert type="error">{error}</Alert>}

        <div className="report-actions">
          <label className="report-limit">
            Строк на экране
            <input
              className="input input-short"
              type="number"
              min="1"
              max="5000"
              value={limit}
              onChange={(event) => setLimit(event.target.value)}
            />
          </label>
          <button type="button" className="button button-primary" onClick={handleRun} disabled={loading}>
            {loading ? "Считаем…" : "Сформировать отчёт"}
          </button>
          {ran && (
            <button type="button" className="button button-secondary" onClick={() => window.print()}>
              Печать
            </button>
          )}
        </div>
      </div>

      {ran && (
        <div className="report-result">
          <h3>Результат</h3>
          {totalRows > rows.length && (
            <p className="muted">
              Показано {rows.length} строк из {totalRows}. Используйте страницы ниже, чтобы увидеть остальные.
            </p>
          )}
          {rows.length === 0 ? (
            <div className="empty-state">За выбранный период данных нет</div>
          ) : (
            <>
              <DataTable columns={columns} rows={rows} rowKey={(row) => Object.values(row).join("|")} />
              <Pagination
                page={page}
                pageSize={Number(limit)}
                total={totalRows}
                onPageChange={(next) => {
                  if (lastPayload) {
                    void fetchReport(lastPayload, next);
                  }
                }}
              />
            </>
          )}
        </div>
      )}
    </div>
  );
}

export default function ReportsPage() {
  const [reports, setReports] = useState<ReportMeta[]>([]);
  const [selected, setSelected] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    api<ReportMeta[]>("/api/reports")
      .then((data) => {
        if (active) {
          setReports(data);
          setSelected(data[0]?.name ?? "");
        }
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : "Не удалось загрузить отчёты");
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

  const current = reports.find((item) => item.name === selected);

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <h1>Отчёты</h1>
          <p className="muted">Отчёты формируются хранимыми функциями базы данных и выводятся на экране.</p>
        </div>
      </div>

      {error && <Alert type="error">{error}</Alert>}
      {loading && <div className="inline-loading">Загружаем отчёты…</div>}

      <div className="reports-layout">
        <div className="card report-list print-hide">
          <h2>Доступные отчёты</h2>
          {reports.map((report) => (
            <button
              type="button"
              key={report.name}
              className={report.name === selected ? "report-link report-link-active" : "report-link"}
              onClick={() => setSelected(report.name)}
            >
              {report.label}
            </button>
          ))}
        </div>

        {current && <ReportForm key={current.name} report={current} />}
      </div>
    </div>
  );
}
