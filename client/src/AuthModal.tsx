import { type FormEvent, useEffect, useState } from "react";
import axios from "axios";
import { useAuth } from "./AuthContext";

export function AuthModal() {
  const { authModal, closeAuthModal, login, register, openAuthModal } = useAuth();
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);

  useEffect(() => {
    if (!authModal) return;
    setError("");
    setPending(false);
    setIdentifier("");
    setPassword("");
    setUsername("");
    setEmail("");
  }, [authModal]);

  if (!authModal) return null;

  const isLogin = authModal === "login";

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError("");
    setPending(true);
    try {
      if (isLogin) {
        await login(identifier, password);
      } else {
        await register(username, email, password);
      }
    } catch (err: unknown) {
      let msg = "Ошибка запроса";
      if (axios.isAxiosError(err)) {
        const d = err.response?.data;
        if (typeof d?.detail === "string") msg = d.detail;
        else if (Array.isArray(d?.detail))
          msg = d.detail
            .map((x: { msg?: string }) => x.msg)
            .filter(Boolean)
            .join(", ");
      }
      setError(msg);
    } finally {
      setPending(false);
    }
  }

  return (
    <div className="modal-overlay" role="presentation" onMouseDown={closeAuthModal}>
      <div
        className="modal-sheet"
        role="dialog"
        aria-modal="true"
        aria-labelledby="auth-modal-title"
        onMouseDown={(e) => e.stopPropagation()}
      >
        <button type="button" className="modal-close" aria-label="Закрыть" onClick={closeAuthModal}>
          ×
        </button>
        <h2 id="auth-modal-title" className="modal-title">
          {isLogin ? "Авторизация" : "Регистрация"}
        </h2>

        <form className="modal-form" onSubmit={onSubmit}>
          {!isLogin && (
            <>
              <label className="modal-field">
                <span>Логин</span>
                <input
                  type="text"
                  autoComplete="username"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  required
                  minLength={3}
                  maxLength={80}
                  placeholder="например, ivan_dev"
                  pattern="[a-zA-Z0-9._\-]+"
                  title="Латиница, цифры, точка, _ и дефис"
                />
              </label>
              <label className="modal-field">
                <span>Email</span>
                <input
                  type="email"
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  required
                  placeholder="you@example.com"
                />
              </label>
            </>
          )}
          {isLogin && (
            <label className="modal-field">
              <span>Логин или email</span>
              <input
                type="text"
                autoComplete="username"
                value={identifier}
                onChange={(e) => setIdentifier(e.target.value)}
                required
                placeholder="username или email"
              />
            </label>
          )}
          <label className="modal-field">
            <span>Пароль</span>
            <input
              type="password"
              autoComplete={isLogin ? "current-password" : "new-password"}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              minLength={isLogin ? 1 : 8}
              placeholder={isLogin ? "" : "не менее 8 символов"}
            />
          </label>

          {error && <div className="modal-error">{error}</div>}

          <button type="submit" className="btn modal-submit" disabled={pending}>
            {pending ? "Подождите…" : isLogin ? "Войти" : "Зарегистрироваться"}
          </button>
        </form>

        <div className="modal-bottom-register">
          {isLogin ? (
            <button
              type="button"
              className="modal-link-btn"
              onClick={() => {
                setError("");
                openAuthModal("register");
              }}
            >
              Регистрация
            </button>
          ) : (
            <button
              type="button"
              className="modal-link-btn"
              onClick={() => {
                setError("");
                openAuthModal("login");
              }}
            >
              Уже есть аккаунт? Войти
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
