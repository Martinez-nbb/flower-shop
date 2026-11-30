import { useState, type FormEvent } from "react";
import { Navigate, useNavigate } from "react-router-dom";

import Alert from "../components/Alert";
import { useAuth } from "../auth";

export default function LoginPage() {
  const { user, login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  if (user) {
    return <Navigate to="/" replace />;
  }

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      await login(email.trim(), password);
      navigate("/", { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось войти");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="login-page">
      <div className="login-panel">
        <div className="login-brand">
          <span className="brand-mark brand-mark-large" aria-hidden="true">
            Ц
          </span>
          <div>
            <h1>Цветочный магазин</h1>
            <p>Учёт продаж, склада и доставки</p>
          </div>
        </div>

        <form className="login-form" onSubmit={handleSubmit} noValidate>
          <h2>Вход в систему</h2>
          <p className="muted">Введите почту и пароль, выданные администратором.</p>

          {error && <Alert type="error">{error}</Alert>}

          <div className="field">
            <label htmlFor="login-email" className="field-label">
              Электронная почта
            </label>
            <input
              id="login-email"
              className="input"
              type="email"
              autoComplete="username"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              required
            />
          </div>

          <div className="field">
            <label htmlFor="login-password" className="field-label">
              Пароль
            </label>
            <input
              id="login-password"
              className="input"
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              required
            />
          </div>

          <button type="submit" className="button button-primary button-block" disabled={busy}>
            {busy ? "Входим…" : "Войти"}
          </button>
        </form>
      </div>
    </div>
  );
}
