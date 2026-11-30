import { Link, Navigate, Route, Routes } from "react-router-dom";
import type { ReactNode } from "react";

import { useAuth } from "./auth";
import Layout from "./components/Layout";
import HomePage from "./pages/HomePage";
import LoginPage from "./pages/LoginPage";
import ProfilePage from "./pages/ProfilePage";
import RelationsPage from "./pages/RelationsPage";
import ReportsPage from "./pages/ReportsPage";
import SearchPage from "./pages/SearchPage";
import TableDetailPage from "./pages/TableDetailPage";
import TablesPage from "./pages/TablesPage";
import ViewDetailPage from "./pages/ViewDetailPage";
import ViewsPage from "./pages/ViewsPage";

function LoadingScreen() {
  return (
    <div className="loading-screen">
      <div className="spinner" aria-hidden="true" />
      <p>Загружаем данные…</p>
    </div>
  );
}

function RequireAuth({ children }: { children: ReactNode }) {
  const { user, loading } = useAuth();
  if (loading) {
    return <LoadingScreen />;
  }
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  return <>{children}</>;
}

function NotFound() {
  return (
    <div className="page">
      <div className="card empty-state">
        <h2>Страница не найдена</h2>
        <p>Раздел, который вы открыли, отсутствует.</p>
        <Link to="/" className="button button-primary">
          На главную
        </Link>
      </div>
    </div>
  );
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route
        element={
          <RequireAuth>
            <Layout />
          </RequireAuth>
        }
      >
        <Route index element={<HomePage />} />
        <Route path="/tables" element={<TablesPage />} />
        <Route path="/tables/:name" element={<TableDetailPage />} />
        <Route path="/relations" element={<RelationsPage />} />
        <Route path="/views" element={<ViewsPage />} />
        <Route path="/views/:name" element={<ViewDetailPage />} />
        <Route path="/reports" element={<ReportsPage />} />
        <Route path="/search" element={<SearchPage />} />
        <Route path="/profile" element={<ProfilePage />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}
