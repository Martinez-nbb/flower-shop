import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";

import { api } from "../api";
import { useAuth } from "../auth";
import Alert from "../components/Alert";
import { formatRole } from "../format";

export default function ProfilePage() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [repeatPassword, setRepeatPassword] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [saving, setSaving] = useState(false);

  const [newUser, setNewUser] = useState({
    full_name: "",
    email: "",
    password: "",
    role: "user",
  });
  const [userFormError, setUserFormError] = useState("");
  const [userFormNotice, setUserFormNotice] = useState("");
  const [creating, setCreating] = useState(false);

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setError("");
    setNotice("");
    if (newPassword.length < 8) {
      setError("Новый пароль должен содержать не меньше 8 символов");
      return;
    }
    if (newPassword !== repeatPassword) {
      setError("Повтор пароля не совпадает");
      return;
    }
    setSaving(true);
    try {
      const data = await api<{ message: string }>("/api/auth/password", {
        method: "POST",
        body: { current_password: currentPassword, new_password: newPassword },
      });
      setNotice(data.message);
      setCurrentPassword("");
      setNewPassword("");
      setRepeatPassword("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось изменить пароль");
    } finally {
      setSaving(false);
    }
  };

  const handleCreateUser = async (event: FormEvent) => {
    event.preventDefault();
    setUserFormError("");
    setUserFormNotice("");
    setCreating(true);
    try {
      const data = await api<{ message: string }>("/api/auth/users", {
        method: "POST",
        body: newUser,
      });
      setUserFormNotice(data.message);
      setNewUser({ full_name: "", email: "", password: "", role: "user" });
    } catch (err) {
      setUserFormError(err instanceof Error ? err.message : "Не удалось создать пользователя");
    } finally {
      setCreating(false);
    }
  };

  const handleLogout = async () => {
    await logout();
    navigate("/login", { replace: true });
  };

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <h1>Профиль</h1>
          <p className="muted">Сведения о вошедшем пользователе и смена пароля.</p>
        </div>
      </div>

      {error && <Alert type="error">{error}</Alert>}
      {notice && <Alert type="success">{notice}</Alert>}

      <div className="profile-layout">
        <div className="card">
          <h2>Учётная запись</h2>
          <dl className="definition-list">
            <dt>Имя</dt>
            <dd>{user?.full_name}</dd>
            <dt>Роль</dt>
            <dd>{user ? formatRole(user.role) : "—"}</dd>
            <dt>Номер сотрудника</dt>
            <dd>{user?.employee_id ?? "—"}</dd>
          </dl>
          <button type="button" className="button button-secondary" onClick={handleLogout}>
            Выйти из системы
          </button>
        </div>

        <div className="card">
          <h2>Смена пароля</h2>
          <form onSubmit={handleSubmit} className="password-form">
            <label className="field">
              <span className="field-label">Текущий пароль</span>
              <input
                className="input"
                type="password"
                autoComplete="current-password"
                value={currentPassword}
                onChange={(event) => setCurrentPassword(event.target.value)}
                required
              />
            </label>
            <label className="field">
              <span className="field-label">Новый пароль</span>
              <input
                className="input"
                type="password"
                autoComplete="new-password"
                value={newPassword}
                onChange={(event) => setNewPassword(event.target.value)}
                required
              />
            </label>
            <label className="field">
              <span className="field-label">Повторите новый пароль</span>
              <input
                className="input"
                type="password"
                autoComplete="new-password"
                value={repeatPassword}
                onChange={(event) => setRepeatPassword(event.target.value)}
                required
              />
            </label>
            <button type="submit" className="button button-primary" disabled={saving}>
              {saving ? "Сохраняем…" : "Сохранить пароль"}
            </button>
          </form>
        </div>
      </div>

      {user?.role === "admin" && (
        <div className="card">
          <h2>Новый пользователь</h2>
          <p className="muted">
            Создайте учётную запись для сотрудника. Пароль будет сохранён в хешированном виде.
          </p>

          {userFormError && <Alert type="error">{userFormError}</Alert>}
          {userFormNotice && <Alert type="success">{userFormNotice}</Alert>}

          <form onSubmit={handleCreateUser} className="password-form">
            <label className="field">
              <span className="field-label">Имя и фамилия</span>
              <input
                className="input"
                value={newUser.full_name}
                onChange={(event) =>
                  setNewUser((current) => ({ ...current, full_name: event.target.value }))
                }
                required
              />
            </label>
            <label className="field">
              <span className="field-label">Электронная почта</span>
              <input
                className="input"
                type="email"
                value={newUser.email}
                onChange={(event) =>
                  setNewUser((current) => ({ ...current, email: event.target.value }))
                }
                required
              />
            </label>
            <label className="field">
              <span className="field-label">Пароль</span>
              <input
                className="input"
                type="password"
                autoComplete="new-password"
                value={newUser.password}
                onChange={(event) =>
                  setNewUser((current) => ({ ...current, password: event.target.value }))
                }
                required
              />
            </label>
            <label className="field">
              <span className="field-label">Роль</span>
              <select
                className="input"
                value={newUser.role}
                onChange={(event) =>
                  setNewUser((current) => ({ ...current, role: event.target.value }))
                }
              >
                <option value="user">Пользователь</option>
                <option value="admin">Администратор</option>
              </select>
            </label>
            <button type="submit" className="button button-primary" disabled={creating}>
              {creating ? "Создаём…" : "Создать пользователя"}
            </button>
          </form>
        </div>
      )}
    </div>
  );
}
