import { NavLink, Outlet, useNavigate } from "react-router-dom";

import { useAuth } from "../auth";
import { formatRole } from "../format";

const mainLinks = [
  { to: "/", label: "Главная", end: true },
  { to: "/tables", label: "Справочники" },
  { to: "/relations", label: "Связи записей" },
  { to: "/views", label: "Представления" },
];

const analyticsLinks = [
  { to: "/reports", label: "Отчёты" },
  { to: "/search", label: "Поиск" },
];

export default function Layout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = async () => {
    await logout();
    navigate("/login", { replace: true });
  };

  return (
    <div className="app-shell">
      <header className="app-header print-hide">
        <div className="brand">
          <span className="brand-mark" aria-hidden="true">
            Ц
          </span>
          <div>
            <div className="brand-title">Цветочный магазин</div>
            <div className="brand-subtitle">Учёт продаж, склада и доставки</div>
          </div>
        </div>
        <div className="user-box">
          <div className="user-name">{user?.full_name}</div>
          <div className="user-role">{user ? formatRole(user.role) : ""}</div>
        </div>
      </header>

      <div className="app-body">
        <aside className="sidebar print-hide">
          <nav aria-label="Основная навигация">
            <div className="nav-group-title">Работа</div>
            {mainLinks.map((link) => (
              <NavLink
                key={link.to}
                to={link.to}
                end={link.end}
                className={({ isActive }) => (isActive ? "nav-link nav-link-active" : "nav-link")}
              >
                {link.label}
              </NavLink>
            ))}

            <div className="nav-group-title">Анализ</div>
            {analyticsLinks.map((link) => (
              <NavLink
                key={link.to}
                to={link.to}
                className={({ isActive }) => (isActive ? "nav-link nav-link-active" : "nav-link")}
              >
                {link.label}
              </NavLink>
            ))}

            <div className="nav-group-title">Учётная запись</div>
            <NavLink
              to="/profile"
              className={({ isActive }) => (isActive ? "nav-link nav-link-active" : "nav-link")}
            >
              Профиль
            </NavLink>
          </nav>

          <button type="button" className="button button-secondary sidebar-logout" onClick={handleLogout}>
            Выйти
          </button>
        </aside>

        <main className="content">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
