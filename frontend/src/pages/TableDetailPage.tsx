import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import { api, ApiError, loadOptions } from "../api";
import Alert from "../components/Alert";
import DataTable, { type TableColumn } from "../components/DataTable";
import Field from "../components/Field";
import Modal from "../components/Modal";
import Pagination from "../components/Pagination";
import { toInputValue } from "../format";
import type { ColumnMeta, Option, Row, TableMeta } from "../types";

type FormValues = Record<string, unknown>;
type FormErrors = Record<string, string>;

function defaultValues(meta: TableMeta): FormValues {
  const values: FormValues = {};
  for (const column of meta.columns) {
    if (column.readonly) {
      continue;
    }
    values[column.name] = column.default ?? (column.kind === "bool" ? false : "");
  }
  return values;
}

function valuesFromRow(meta: TableMeta, row: Row): FormValues {
  const values: FormValues = {};
  for (const column of meta.columns) {
    if (column.readonly) {
      continue;
    }
    if (column.kind === "bool") {
      values[column.name] = Boolean(row[column.name]);
    } else {
      values[column.name] = toInputValue(row[column.name], column.kind);
    }
  }
  return values;
}

function isEmpty(value: unknown): boolean {
  return value === undefined || value === null || (typeof value === "string" && value.trim() === "");
}

function validateForm(meta: TableMeta, values: FormValues): FormErrors {
  const errors: FormErrors = {};

  for (const column of meta.columns) {
    if (column.readonly || column.kind === "bool") {
      continue;
    }

    const raw = values[column.name];
    if (isEmpty(raw)) {
      if (column.required) {
        errors[column.name] = `Заполните поле «${column.label}»`;
      }
      continue;
    }

    if (column.kind === "text" || column.kind === "select") {
      const text = String(raw);
      if (column.min_length !== null && text.length < column.min_length) {
        errors[column.name] = `Не меньше ${column.min_length} символов`;
      } else if (column.max_length !== null && text.length > column.max_length) {
        errors[column.name] = `Не больше ${column.max_length} символов`;
      }
    }

    if (column.kind === "int" || column.kind === "decimal") {
      const number = Number(String(raw).replace(",", "."));
      if (!Number.isFinite(number)) {
        errors[column.name] = "Введите число";
      } else if (column.kind === "int" && !Number.isInteger(number)) {
        errors[column.name] = "Введите целое число";
      } else if (column.min_value !== null && number < Number(column.min_value)) {
        errors[column.name] = `Значение должно быть не меньше ${column.min_value}`;
      } else if (column.max_value !== null && number > Number(column.max_value)) {
        errors[column.name] = `Значение должно быть не больше ${column.max_value}`;
      }
    }
  }

  return errors;
}

function buildPayload(meta: TableMeta, values: FormValues): FormValues {
  const payload: FormValues = {};
  for (const column of meta.columns) {
    if (column.readonly) {
      continue;
    }
    const raw = values[column.name];
    if (column.kind === "bool") {
      payload[column.name] = Boolean(raw);
    } else if (isEmpty(raw)) {
      if (column.default === null && !column.server_default) {
        payload[column.name] = null;
      }
    } else {
      payload[column.name] = raw;
    }
  }
  return payload;
}

export default function TableDetailPage() {
  const { name = "" } = useParams();
  const [meta, setMeta] = useState<TableMeta | null>(null);
  const [rows, setRows] = useState<Row[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const [options, setOptions] = useState<Record<string, Option[]>>({});
  const [formOpen, setFormOpen] = useState(false);
  const [editingRow, setEditingRow] = useState<Row | null>(null);
  const [formValues, setFormValues] = useState<FormValues>({});
  const [formErrors, setFormErrors] = useState<FormErrors>({});
  const [formError, setFormError] = useState("");
  const [saving, setSaving] = useState(false);
  const [deletingRow, setDeletingRow] = useState<Row | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await api<{ meta: TableMeta; rows: Row[]; total: number }>(
        `/api/tables/${encodeURIComponent(name)}?q=${encodeURIComponent(query)}`
          + `&limit=20&offset=${(page - 1) * 20}`,
      );
      setMeta(data.meta);
      setRows(data.rows);
      setTotal(data.total);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось загрузить записи");
    } finally {
      setLoading(false);
    }
  }, [name, query, page]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void load();
    }, query ? 300 : 0);
    return () => window.clearTimeout(timer);
  }, [load, query]);

  useEffect(() => {
    setQuery("");
    setPage(1);
    setNotice("");
  }, [name]);

  useEffect(() => {
    if (!meta) {
      return;
    }
    let active = true;
    const refs = Array.from(
      new Set(
        meta.columns
          .filter((column) => column.kind === "ref" && column.ref_table)
          .map((column) => column.ref_table as string),
      ),
    );
    void Promise.all(
      refs.map(async (table) => [table, await loadOptions(table)] as const),
    )
      .then((entries) => {
        if (active) {
          setOptions(Object.fromEntries(entries));
        }
      })
      .catch(() => {
      });
    return () => {
      active = false;
    };
  }, [meta]);

  const openCreate = () => {
    if (!meta) {
      return;
    }
    setEditingRow(null);
    setFormValues(defaultValues(meta));
    setFormErrors({});
    setFormError("");
    setFormOpen(true);
  };

  const openEdit = (row: Row) => {
    if (!meta) {
      return;
    }
    setEditingRow(row);
    setFormValues(valuesFromRow(meta, row));
    setFormErrors({});
    setFormError("");
    setFormOpen(true);
  };

  const handleSave = async () => {
    if (!meta) {
      return;
    }
    const errors = validateForm(meta, formValues);
    setFormErrors(errors);
    if (Object.keys(errors).length > 0) {
      setFormError("Проверьте выделенные поля");
      return;
    }

    setSaving(true);
    setFormError("");
    try {
      const payload = buildPayload(meta, formValues);
      if (editingRow) {
        const pk = meta.pk[0];
        await api<Row>(`/api/tables/${encodeURIComponent(meta.name)}/${editingRow[pk]}`, {
          method: "PUT",
          body: payload,
        });
        setNotice("Запись изменена");
      } else {
        await api<Row>(`/api/tables/${encodeURIComponent(meta.name)}`, {
          method: "POST",
          body: payload,
        });
        setNotice("Запись добавлена");
      }
      setFormOpen(false);
      await load();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Не удалось сохранить запись");
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async () => {
    if (!meta || !deletingRow) {
      return;
    }
    setSaving(true);
    setError("");
    try {
      const params = new URLSearchParams();
      for (const pk of meta.pk) {
        params.append(pk, String(deletingRow[pk]));
      }
      await api<{ message: string }>(`/api/tables/${encodeURIComponent(meta.name)}?${params}`, {
        method: "DELETE",
      });
      setNotice("Запись удалена");
      setDeletingRow(null);
      await load();
    } catch (err) {
      const message = err instanceof Error ? err.message : "Не удалось удалить запись";
      if (err instanceof ApiError && err.status === 409) {
        setNotice(message);
        setDeletingRow(null);
      } else {
        setError(message);
        setDeletingRow(null);
      }
    } finally {
      setSaving(false);
    }
  };

  const columns: TableColumn[] = (meta?.columns ?? []).map((column) => ({
    name: column.name,
    label: column.label,
    kind: column.kind,
    render:
      column.name === "status" || column.name === "is_cancelled"
        ? (row) => {
            const value = row[column.name];
            if (column.name === "is_cancelled") {
              return (
                <span className={value ? "badge badge-danger" : "badge badge-muted"}>
                  {value ? "Да" : "Нет"}
                </span>
              );
            }
            return <span className="badge badge-info">{String(value ?? "—")}</span>;
          }
        : undefined,
  }));

  const formFields: ColumnMeta[] = (meta?.columns ?? []).filter((column) => !column.readonly);

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <Link to="/tables" className="back-link">
            ← К справочникам
          </Link>
          <h1>{meta?.label ?? "Справочник"}</h1>
          <p className="muted">{meta?.description}</p>
        </div>
        {meta?.can_write && (
          <button type="button" className="button button-primary" onClick={openCreate}>
            Добавить запись
          </button>
        )}
      </div>

      {notice && <Alert type="success">{notice}</Alert>}
      {error && <Alert type="error">{error}</Alert>}

      <div className="toolbar">
        <input
          className="input search-input"
          type="search"
          placeholder="Например: роза, Иванова, Кассир"
          value={query}
          onChange={(event) => {
            setQuery(event.target.value);
            setPage(1);
          }}
          aria-label="Поиск по текстовым полям"
        />
        {meta && !meta.can_write && <span className="badge badge-muted">Только просмотр</span>}
      </div>

      {loading && <div className="inline-loading">Загружаем записи…</div>}
      {!loading && (
        <DataTable
          columns={columns}
          rows={rows}
          rowKey={(row) =>
            meta ? meta.pk.map((pk) => String(row[pk])).join("-") : String(row)
          }
          emptyText="Записей не найдено. Измените поиск или добавьте новую запись."
          actions={
            meta?.can_write
              ? (row) => (
                  <div className="row-actions">
                    {meta.supports_update && (
                      <button type="button" className="button button-text" onClick={() => openEdit(row)}>
                        Изменить
                      </button>
                    )}
                    <button
                      type="button"
                      className="button button-text button-text-danger"
                      onClick={() => setDeletingRow(row)}
                    >
                      Удалить
                    </button>
                  </div>
                )
              : undefined
          }
        />
      )}
      {!loading && rows.length > 0 && (
        <Pagination page={page} pageSize={20} total={total} onPageChange={setPage} />
      )}

      <Modal
        open={formOpen}
        title={editingRow ? "Изменение записи" : "Новая запись"}
        onClose={() => setFormOpen(false)}
        footer={
          <>
            <button type="button" className="button button-secondary" onClick={() => setFormOpen(false)}>
              Отмена
            </button>
            <button type="button" className="button button-primary" onClick={handleSave} disabled={saving}>
              {saving ? "Сохраняем…" : "Сохранить"}
            </button>
          </>
        }
      >
        {formError && <Alert type="error">{formError}</Alert>}
        <div className="form-grid">
          {formFields.map((column) => (
            <div
              key={column.name}
              className={column.kind === "text" && (column.max_length ?? 0) > 120 ? "field-wide" : undefined}
            >
              <Field
                column={column}
                value={formValues[column.name]}
                onChange={(value) => {
                  setFormValues((current) => ({ ...current, [column.name]: value }));
                  setFormErrors((current) => ({ ...current, [column.name]: "" }));
                }}
                options={column.ref_table ? options[column.ref_table] : undefined}
                error={formErrors[column.name]}
              />
            </div>
          ))}
        </div>
      </Modal>

      <Modal
        open={deletingRow !== null}
        title="Подтверждение удаления"
        onClose={() => setDeletingRow(null)}
        footer={
          <>
            <button type="button" className="button button-secondary" onClick={() => setDeletingRow(null)}>
              Отмена
            </button>
            <button type="button" className="button button-danger" onClick={handleDelete} disabled={saving}>
              {saving ? "Удаляем…" : "Удалить"}
            </button>
          </>
        }
      >
        <p>Удалить выбранную запись? Это действие нельзя отменить.</p>
        {deletingRow && meta && (
          <p className="muted">
            {meta.label}: {meta.pk.map((pk) => `${pk} — ${String(deletingRow[pk])}`).join(", ")}
          </p>
        )}
      </Modal>
    </div>
  );
}
