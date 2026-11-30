import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import { api, ApiError, loadOptions } from "../api";
import Alert from "../components/Alert";
import DataTable, { type TableColumn } from "../components/DataTable";
import Field from "../components/Field";
import Modal from "../components/Modal";
import Pagination from "../components/Pagination";
import { toInputValue } from "../format";
import type { ColumnKind, ColumnMeta, Option, Row, ViewActionMeta, ViewMeta } from "../types";

type FormValues = Record<string, unknown>;

function inferKind(name: string): ColumnKind {
  if (/price|rate|revenue|total|amount|sum/.test(name)) {
    return "decimal";
  }
  if (/quantity|count|_id$/.test(name)) {
    return "int";
  }
  if (/date$/.test(name)) {
    return "date";
  }
  if (/time/.test(name)) {
    return "datetime";
  }
  return "text";
}

function validate(values: FormValues, fields: ColumnMeta[]): Record<string, string> {
  const errors: Record<string, string> = {};
  for (const field of fields) {
    const raw = values[field.name];
    const empty = raw === undefined || raw === null || (typeof raw === "string" && raw.trim() === "");
    if (empty) {
      if (field.required) {
        errors[field.name] = `Заполните поле «${field.label}»`;
      }
      continue;
    }
    if (field.kind === "int" || field.kind === "decimal") {
      const number = Number(String(raw).replace(",", "."));
      if (!Number.isFinite(number)) {
        errors[field.name] = "Введите число";
      } else if (field.min_value !== null && number < Number(field.min_value)) {
        errors[field.name] = `Значение должно быть не меньше ${field.min_value}`;
      }
    }
    if (field.kind === "text" && field.max_length !== null && String(raw).length > field.max_length) {
      errors[field.name] = `Не больше ${field.max_length} символов`;
    }
  }
  return errors;
}

export default function ViewDetailPage() {
  const { name = "" } = useParams();
  const [meta, setMeta] = useState<ViewMeta | null>(null);
  const [rows, setRows] = useState<Row[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const [options, setOptions] = useState<Record<string, Option[]>>({});
  const [action, setAction] = useState<ViewActionMeta | null>(null);
  const [rowId, setRowId] = useState<number | null>(null);
  const [values, setValues] = useState<FormValues>({});
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState("");
  const [deleteRow, setDeleteRow] = useState<Row | null>(null);
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await api<{ meta: ViewMeta; rows: Row[]; total: number }>(
        `/api/views/${encodeURIComponent(name)}?limit=20&offset=${(page - 1) * 20}`,
      );
      setMeta(data.meta);
      setRows(data.rows);
      setTotal(data.total);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось загрузить представление");
    } finally {
      setLoading(false);
    }
  }, [name, page]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    setPage(1);
  }, [name]);

  useEffect(() => {
    if (!meta) {
      return;
    }
    let active = true;
    const refs = Array.from(
      new Set(
        meta.actions
          .flatMap((item) => item.fields)
          .filter((field) => field.kind === "ref" && field.ref_table)
          .map((field) => field.ref_table as string),
      ),
    );
    void Promise.all(refs.map(async (table) => [table, await loadOptions(table)] as const))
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

  const openForm = (selectedAction: ViewActionMeta, row: Row | null) => {
    setAction(selectedAction);
    setRowId(row ? Number(row[selectedAction.pk ?? "id"]) : null);
    const initial: FormValues = {};
    for (const field of selectedAction.fields) {
      initial[field.name] = row
        ? toInputValue(row[field.name], field.kind)
        : (field.default ?? (field.kind === "bool" ? false : ""));
    }
    setValues(initial);
    setErrors({});
    setFormError("");
  };

  const handleSubmit = async () => {
    if (!action || !meta) {
      return;
    }
    const foundErrors = validate(values, action.fields);
    setErrors(foundErrors);
    if (Object.keys(foundErrors).length > 0) {
      setFormError("Проверьте выделенные поля");
      return;
    }

    const payload: FormValues = {};
    for (const field of action.fields) {
      const raw = values[field.name];
      if (raw === "" || raw === undefined || raw === null) {
        if (field.required) {
          continue;
        }
        payload[field.name] = null;
      } else if (field.kind === "int" || field.kind === "ref") {
        payload[field.name] = Number(raw);
      } else if (field.kind === "decimal") {
        payload[field.name] = String(raw).replace(",", ".");
      } else {
        payload[field.name] = raw;
      }
    }

    setSaving(true);
    setFormError("");
    try {
      const path =
        action.kind === "insert"
          ? `/api/views/${encodeURIComponent(meta.name)}/rows`
          : `/api/views/${encodeURIComponent(meta.name)}/${rowId}`;
      await api<{ message: string }>(path, { method: "POST", body: payload });
      setNotice(action.kind === "insert" ? "Данные добавлены через представление" : "Изменение сохранено");
      setAction(null);
      await load();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Не удалось сохранить изменение");
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async () => {
    if (!meta || !deleteRow) {
      return;
    }
    const deleteAction = meta.actions.find((item) => item.kind === "delete");
    if (!deleteAction) {
      return;
    }
    setSaving(true);
    setError("");
    try {
      await api<{ message: string }>(
        `/api/views/${encodeURIComponent(meta.name)}/${deleteRow[deleteAction.pk ?? "id"]}`,
        { method: "DELETE" },
      );
      setNotice("Запись удалена через представление");
      setDeleteRow(null);
      await load();
    } catch (err) {
      const message = err instanceof Error ? err.message : "Не удалось удалить запись";
      if (err instanceof ApiError && err.status === 409) {
        setNotice(message);
      } else {
        setError(message);
      }
      setDeleteRow(null);
    } finally {
      setSaving(false);
    }
  };

  const insertAction = meta?.actions.find((item) => item.kind === "insert");
  const updateAction = meta?.actions.find((item) => item.kind === "update");
  const deleteAction = meta?.actions.find((item) => item.kind === "delete");

  const columns: TableColumn[] = (meta?.columns ?? []).map((column) => ({
    name: column.name,
    label: column.label,
    kind: inferKind(column.name),
    render:
      column.name === "status"
        ? (row) => <span className="badge badge-info">{String(row.status ?? "—")}</span>
        : undefined,
  }));

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <Link to="/views" className="back-link">
            ← К представлениям
          </Link>
          <h1>{meta?.label ?? "Представление"}</h1>
          <p className="muted">{meta?.description}</p>
        </div>
        {insertAction && (
          <button type="button" className="button button-primary" onClick={() => openForm(insertAction, null)}>
            {insertAction.label}
          </button>
        )}
      </div>

      {notice && <Alert type="success">{notice}</Alert>}
      {error && <Alert type="error">{error}</Alert>}
      {meta?.name === "view_employees_local" && (
        <Alert type="warning">
          Попробуйте добавить сотрудника с должностью «Уборщик» и ставкой 700 ₽/час: локальная
          проверка проверит только ставку, запись добавится в таблицу, но не появится в этом списке.
        </Alert>
      )}
      {meta?.name === "view_employees_cascaded" && (
        <Alert type="warning">
          Каскадная проверка контролирует и ставку, и должность. Попытка добавить «Уборщика» будет отклонена базой данных.
        </Alert>
      )}

      {loading && <div className="inline-loading">Загружаем данные…</div>}
      {!loading && (
        <DataTable
          columns={columns}
          rows={rows}
          rowKey={(row) => String(row[deleteAction?.pk ?? updateAction?.pk ?? "id"] ?? row)}
          emptyText="В представлении пока нет записей"
          actions={
            updateAction || deleteAction
              ? (row) => (
                  <div className="row-actions">
                    {updateAction && (
                      <button type="button" className="button button-text" onClick={() => openForm(updateAction, row)}>
                        Изменить
                      </button>
                    )}
                    {deleteAction && (
                      <button type="button" className="button button-text button-text-danger" onClick={() => setDeleteRow(row)}>
                        Удалить
                      </button>
                    )}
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
        open={action !== null}
        title={action?.label ?? ""}
        onClose={() => setAction(null)}
        footer={
          <>
            <button type="button" className="button button-secondary" onClick={() => setAction(null)}>
              Отмена
            </button>
            <button type="button" className="button button-primary" onClick={handleSubmit} disabled={saving}>
              {saving ? "Сохраняем…" : "Сохранить"}
            </button>
          </>
        }
      >
        {formError && <Alert type="error">{formError}</Alert>}
        <div className="form-grid">
          {(action?.fields ?? []).map((field) => (
            <Field
              key={field.name}
              column={field}
              value={values[field.name]}
              onChange={(value) => {
                setValues((current) => ({ ...current, [field.name]: value }));
                setErrors((current) => ({ ...current, [field.name]: "" }));
              }}
              options={field.ref_table ? options[field.ref_table] : undefined}
              error={errors[field.name]}
            />
          ))}
        </div>
      </Modal>

      <Modal
        open={deleteRow !== null}
        title="Подтверждение удаления"
        onClose={() => setDeleteRow(null)}
        footer={
          <>
            <button type="button" className="button button-secondary" onClick={() => setDeleteRow(null)}>
              Отмена
            </button>
            <button type="button" className="button button-danger" onClick={handleDelete} disabled={saving}>
              {saving ? "Удаляем…" : "Удалить"}
            </button>
          </>
        }
      >
        <p>{meta?.description}</p>
      </Modal>
    </div>
  );
}
