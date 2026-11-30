import { useCallback, useEffect, useRef, useState } from "react";

import { api, loadOptions } from "../api";
import { useAuth } from "../auth";
import Alert from "../components/Alert";
import DataTable, { type TableColumn } from "../components/DataTable";
import Modal from "../components/Modal";
import Pagination from "../components/Pagination";
import { formatValue } from "../format";
import type { Option, Row } from "../types";

type Tab = "bouquets" | "cheques" | "suppliers";

const tabs: { key: Tab; label: string; description: string }[] = [
  {
    key: "bouquets",
    label: "Букеты и цветы",
    description: "Выберите букет слева — справа будет показан его состав. Можно добавить цветы и удалить позиции.",
  },
  {
    key: "cheques",
    label: "Чеки и продажи",
    description: "Выберите чек слева — справа будут его позиции. Количество и сумма чека пересчитываются автоматически.",
  },
  {
    key: "suppliers",
    label: "Поставщики и закупки",
    description: "Выберите поставщика слева — справа будут все его поставки за период наблюдения.",
  },
];

export default function RelationsPage() {
  const { user } = useAuth();
  const [tab, setTab] = useState<Tab>("bouquets");
  const [parents, setParents] = useState<Row[]>([]);
  const [parentTotal, setParentTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [parentQuery, setParentQuery] = useState("");
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [detail, setDetail] = useState<Row | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const [productOptions, setProductOptions] = useState<Option[]>([]);
  const [flowerOptions, setFlowerOptions] = useState<Option[]>([]);
  const [itemId, setItemId] = useState("");
  const [quantity, setQuantity] = useState("1");
  const [formError, setFormError] = useState("");
  const [saving, setSaving] = useState(false);
  const [deleteId, setDeleteId] = useState<number | null>(null);

  const stateKeyRef = useRef("");
  stateKeyRef.current = `${tab}:${selectedId ?? ""}`;

  const loadParents = useCallback(async () => {
    const requestedTab = tab;
    setLoading(true);
    setError("");
    setDetail(null);
    setParents([]);
    setParentTotal(0);
    try {
      const query = parentQuery.trim();
      const params = new URLSearchParams({ limit: "20", offset: String((page - 1) * 20) });
      if (query) {
        params.set("q", query);
      }
      const data = await api<{ rows: Row[]; total: number }>(
        `/api/relations/${requestedTab}?${params}`,
      );
      if (stateKeyRef.current.split(":")[0] !== requestedTab) {
        return;
      }
      const rows = data.rows;
      setParents(rows);
      setParentTotal(data.total);
      const idField = tab === "suppliers" ? "supplier_id" : tab === "cheques" ? "cheque_id" : "product_id";
      const firstId = rows.length > 0 ? Number(rows[0][idField]) : NaN;
      setSelectedId(Number.isInteger(firstId) && firstId > 0 ? firstId : null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось загрузить список");
    } finally {
      setLoading(false);
    }
  }, [tab, parentQuery, page]);

  useEffect(() => {
    setSelectedId(null);
    const timer = window.setTimeout(() => {
      void loadParents();
    }, parentQuery ? 300 : 0);
    return () => window.clearTimeout(timer);
  }, [loadParents, parentQuery]);

  useEffect(() => {
    void Promise.all([loadOptions("products"), loadOptions("flowers")])
      .then(([products, flowers]) => {
        setProductOptions(products);
        setFlowerOptions(flowers);
      })
      .catch(() => {
      });
  }, []);

  const loadDetail = useCallback(async () => {
    if (selectedId === null || !Number.isInteger(selectedId) || selectedId <= 0) {
      setDetail(null);
      return;
    }
    const requestedKey = `${tab}:${selectedId}`;
    setError("");
    try {
      const data = await api<Row>(`/api/relations/${tab}/${selectedId}`);
      if (stateKeyRef.current !== requestedKey) {
        return;
      }
      setDetail(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось загрузить детали");
    }
  }, [tab, selectedId]);

  useEffect(() => {
    void loadDetail();
  }, [loadDetail]);

  const selectedTab = tabs.find((item) => item.key === tab) as (typeof tabs)[number];

  const parentLabel = (row: Row): string => {
    if (tab === "bouquets") {
      return String(row.name_of_product ?? "Букет");
    }
    if (tab === "cheques") {
      const id = row.cheque_id ?? row.id;
      const date = row.date_of_sale ? formatValue(row.date_of_sale, "datetime") : "—";
      return `Чек №${id ?? "—"} от ${date}`;
    }
    return String(row.name_of_supplier ?? "Поставщик");
  };

  const itemColumns: TableColumn[] =
    tab === "bouquets"
      ? [
          { name: "flower_name", label: "Цветок" },
          { name: "color", label: "Цвет" },
          { name: "quantity", label: "Количество", kind: "int" },
          { name: "price", label: "Цена, ₽", kind: "decimal" },
          { name: "line_total", label: "Сумма, ₽", kind: "decimal" },
        ]
      : tab === "cheques"
        ? [
            { name: "name_of_product", label: "Товар" },
            { name: "quantity", label: "Количество", kind: "int" },
            { name: "price", label: "Цена, ₽", kind: "decimal" },
            { name: "line_total", label: "Сумма, ₽", kind: "decimal" },
          ]
        : [
            { name: "date_of_purchase", label: "Дата", kind: "date" },
            { name: "name_of_product", label: "Товар" },
            { name: "quantity", label: "Количество", kind: "int" },
            { name: "price", label: "Цена, ₽", kind: "decimal" },
            { name: "total", label: "Сумма, ₽", kind: "decimal" },
          ];

  const itemRows: Row[] =
    detail === null ? [] : (detail[tab === "suppliers" ? "purchases" : "items"] as Row[]) ?? [];

  const itemKey = (row: Row): string => {
    if (tab === "bouquets") {
      return String(row.flower_id);
    }
    if (tab === "cheques") {
      return String(row.sale_id);
    }
    return String(row.purchase_id);
  };

  const canAdd = tab !== "suppliers" && (tab === "cheques" || user?.role === "admin");

  const handleAdd = async () => {
    if (selectedId === null || !itemId) {
      setFormError("Выберите товар из списка");
      return;
    }
    const amount = Number(quantity);
    if (!Number.isInteger(amount) || amount < 1) {
      setFormError("Количество должно быть целым числом не меньше 1");
      return;
    }

    setSaving(true);
    setFormError("");
    setError("");
    try {
      const body =
        tab === "bouquets"
          ? { flower_id: Number(itemId), quantity: amount }
          : { product_id: Number(itemId), quantity: amount };
      await api<Row>(`/api/relations/${tab}/${selectedId}/items`, { method: "POST", body });
      setNotice("Позиция добавлена");
      await Promise.all([loadDetail(), loadParents()]);
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Не удалось добавить позицию");
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async () => {
    if (selectedId === null || deleteId === null) {
      return;
    }
    setSaving(true);
    setError("");
    try {
      await api<Row>(`/api/relations/${tab}/${selectedId}/items/${deleteId}`, { method: "DELETE" });
      setNotice("Позиция удалена");
      setDeleteId(null);
      await Promise.all([loadDetail(), loadParents()]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось удалить позицию");
      setDeleteId(null);
    } finally {
      setSaving(false);
    }
  };

  const parentObject: Row | null =
    detail === null ? null : (detail[tab === "suppliers" ? "supplier" : tab === "cheques" ? "cheque" : "bouquet"] as Row);

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <h1>Связи записей</h1>
          <p className="muted">Формы «один ко многим»: выберите запись-родителя и работайте с её позициями.</p>
        </div>
      </div>

      <div className="tabs" role="tablist" aria-label="Разделы связей">
        {tabs.map((item) => (
          <button
            key={item.key}
            type="button"
            role="tab"
            aria-selected={tab === item.key}
            className={tab === item.key ? "tab tab-active" : "tab"}
            onClick={() => {
              setTab(item.key);
              setParentQuery("");
              setPage(1);
              setSelectedId(null);
              setParents([]);
              setParentTotal(0);
              setNotice("");
              setItemId("");
              setFormError("");
              setDeleteId(null);
            }}
          >
            {item.label}
          </button>
        ))}
      </div>

      <p className="muted tab-description">{selectedTab.description}</p>
      {notice && <Alert type="success">{notice}</Alert>}
      {error && <Alert type="error">{error}</Alert>}

      <div className="relations-layout">
        <div className="card relations-parents">
          <h2>{tab === "bouquets" ? "Букеты" : tab === "cheques" ? "Чеки" : "Поставщики"}</h2>
          <input
            className="input"
            type="search"
            placeholder={
              tab === "cheques"
                ? "Номер чека, сотрудник или клиент"
                : "Поиск по названию"
            }
            aria-label="Поиск записи"
            value={parentQuery}
            onChange={(event) => {
              setParentQuery(event.target.value);
              setPage(1);
            }}
          />
          {!loading && parents.length > 0 && (
            <p className="muted">Показаны первые {parents.length} записей. Уточните поиск, чтобы найти нужную.</p>
          )}
          {loading && <div className="inline-loading">Загружаем…</div>}
          <div className="parent-list">
            {parents.map((row) => {
              const id = Number(
                row[tab === "suppliers" ? "supplier_id" : tab === "cheques" ? "cheque_id" : "product_id"],
              );
              return (
                <button
                  key={id}
                  type="button"
                  className={id === selectedId ? "parent-item parent-item-active" : "parent-item"}
                  onClick={() => setSelectedId(id)}
                >
                  <span>{parentLabel(row)}</span>
                  <small>
                    {tab === "bouquets" && `Цветов: ${row.flowers_count ?? 0}`}
                    {tab === "cheques" && `Сумма: ${formatValue(row.total_amount, "decimal")} ₽`}
                    {tab === "suppliers" && `Поставок: ${row.purchases_count ?? 0}`}
                  </small>
                </button>
              );
            })}
            {!loading && parents.length === 0 && <div className="empty-state">Родительских записей пока нет</div>}
          </div>
          {!loading && parents.length > 0 && (
            <Pagination page={page} pageSize={20} total={parentTotal} onPageChange={setPage} />
          )}
        </div>

        <div className="card relations-detail">
          <h2>
            {parentObject ? parentLabel(parentObject) : "Выберите запись"}
          </h2>

          {parentObject && (
            <div className="detail-summary">
              {tab === "bouquets" && (
                <>
                  <span>Цена: {formatValue(parentObject.price, "decimal")} ₽</span>
                  <span>Остаток: {formatValue(parentObject.quantity, "int")}</span>
                </>
              )}
              {tab === "cheques" && (
                <>
                  <span>{formatValue(parentObject.date_of_sale, "datetime")}</span>
                  <span>Сотрудник: {formatValue(parentObject.employee_name)}</span>
                  <span>Клиент: {formatValue(parentObject.client_name)}</span>
                  <strong>Итого: {formatValue(parentObject.total_amount, "decimal")} ₽</strong>
                  {parentObject.is_cancelled && <span className="badge badge-danger">Чек отменён</span>}
                </>
              )}
              {tab === "suppliers" && (
                <>
                  <span>{formatValue(parentObject.phone)}</span>
                  <span>{formatValue(parentObject.address)}</span>
                </>
              )}
            </div>
          )}

          {canAdd && selectedId !== null && (
            <div className="inline-form">
              <label className="field">
                <span className="field-label">{tab === "bouquets" ? "Цветок" : "Товар"}</span>
                <select className="input" value={itemId} onChange={(event) => setItemId(event.target.value)}>
                  <option value="">Выберите значение</option>
                  {(tab === "bouquets" ? flowerOptions : productOptions).map((option) => (
                    <option key={option.id} value={option.id}>
                      {option.label}
                    </option>
                  ))}
                </select>
              </label>
              <label className="field field-narrow">
                <span className="field-label">Количество</span>
                <input
                  className="input"
                  type="number"
                  min="1"
                  step="1"
                  value={quantity}
                  onChange={(event) => setQuantity(event.target.value)}
                />
              </label>
              <button type="button" className="button button-primary" onClick={handleAdd} disabled={saving}>
                Добавить позицию
              </button>
            </div>
          )}
          {formError && <Alert type="error">{formError}</Alert>}

          <DataTable
            columns={itemColumns}
            rows={itemRows}
            rowKey={itemKey}
            emptyText="Связанных записей пока нет"
            actions={
              canAdd
                ? (row) => (
                    <button
                      type="button"
                      className="button button-text button-text-danger"
                      onClick={() => setDeleteId(Number(itemKey(row)))}
                    >
                      Удалить
                    </button>
                  )
                : undefined
            }
          />
        </div>
      </div>

      <Modal
        open={deleteId !== null}
        title="Удаление позиции"
        onClose={() => setDeleteId(null)}
        footer={
          <>
            <button type="button" className="button button-secondary" onClick={() => setDeleteId(null)}>
              Отмена
            </button>
            <button type="button" className="button button-danger" onClick={handleDelete} disabled={saving}>
              {saving ? "Удаляем…" : "Удалить"}
            </button>
          </>
        }
      >
        <p>Удалить выбранную позицию? Остатки товара будут восстановлены автоматически.</p>
      </Modal>
    </div>
  );
}
