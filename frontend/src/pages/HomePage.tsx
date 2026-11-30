import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { api } from "../api";
import { useAuth } from "../auth";
import Alert from "../components/Alert";
import { formatRole } from "../format";
import type { Summary } from "../types";

const quickLinks = [
  {
    to: "/tables",
    title: "Справочники",
    description: "Товары, сотрудники, клиенты, акции и другие таблицы.",
  },
  {
    to: "/relations",
    title: "Связи записей",
    description: "Состав букетов, позиции чеков и закупки поставщиков.",
  },
  {
    to: "/views",
    title: "Представления",
    description: "Просмотр и ввод данных через представления базы.",
  },
  {
    to: "/reports",
    title: "Отчёты",
    description: "Пять готовых отчётов по продажам, складу и клиентам.",
  },
  {
    to: "/search",
    title: "Поиск",
    description: "Поиск по товарам, клиентам и букетам с соединением таблиц.",
  },
];

export default function HomePage() {
  const { user } = useAuth();
  const [summary, setSummary] = useState<Summary | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    api<Summary>("/api/summary")
      .then((data) => {
        if (active) {
          setSummary(data);
        }
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : "Не удалось загрузить сводку");
        }
      });
    return () => {
      active = false;
    };
  }, []);

  const revenue = summary ? Number(summary.revenue_today) : 0;

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <h1>Главная</h1>
          <p className="muted">
            {user?.full_name}, вы вошли как {user ? formatRole(user.role).toLowerCase() : "гость"}.
          </p>
        </div>
      </div>

      {error && <Alert type="error">{error}</Alert>}

      <div className="stat-grid">
        <div className="stat-card">
          <div className="stat-label">Товаров в каталоге</div>
          <div className="stat-value">{summary?.products_count ?? "…"}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Клиентов</div>
          <div className="stat-value">{summary?.clients_count ?? "…"}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Сотрудников</div>
          <div className="stat-value">{summary?.employees_count ?? "…"}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Чеков сегодня</div>
          <div className="stat-value">{summary?.cheques_today ?? "…"}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Выручка сегодня</div>
          <div className="stat-value">
            {revenue.toLocaleString("ru-RU", { minimumFractionDigits: 2, maximumFractionDigits: 2 })} ₽
          </div>
        </div>
        <div className="stat-card stat-card-warning">
          <div className="stat-label">Низкий остаток</div>
          <div className="stat-value">{summary?.low_stock_count ?? "…"}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Активных доставок</div>
          <div className="stat-value">{summary?.active_deliveries ?? "…"}</div>
        </div>
      </div>

      <h2 className="section-title">С чего начать</h2>
      <div className="link-grid">
        {quickLinks.map((link) => (
          <Link to={link.to} className="link-card" key={link.to}>
            <span className="link-card-title">{link.title}</span>
            <span className="link-card-description">{link.description}</span>
          </Link>
        ))}
      </div>

      {user?.role === "user" && (
        <Alert type="info">
          В режиме продавца доступны клиенты, чеки, продажи и доставки. Служебные таблицы
          сотрудников и поставщиков открыты только для просмотра.
        </Alert>
      )}
    </div>
  );
}
