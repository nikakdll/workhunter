import { FavoriteStarIcon } from "./FavoriteStarIcon";
import { useAuth } from "./AuthContext";
import "./App.css";

type Props = {
  activePage: "main" | "template";
  onMain: () => void;
  onTemplate: () => void;
  onOpenFavorites: () => void;
};

export default function TopBar({ activePage, onMain, onTemplate, onOpenFavorites }: Props) {
  const { user, userReady, openAuthModal, logout } = useAuth();

  const isMain = activePage === "main";

  return (
    <header className="topbar">
      <div className="topbar-brand">
        <span className="topbar-logo">WorkHunter</span>
        <span className="topbar-sub">Интеллектуальный подбор вакансий</span>
      </div>
      <div className="topbar-actions">
        <nav className="topbar-nav" aria-label="Разделы">
          <button type="button" className={`topbar-nav-btn ${isMain ? "active" : ""}`} onClick={onMain}>
            Подбор
          </button>
          <button type="button" className={`topbar-nav-btn ${!isMain ? "active" : ""}`} onClick={onTemplate}>
            Шаблон резюме
          </button>
        </nav>
        <div className="topbar-auth" aria-label="Аккаунт">
          {!userReady ? (
            <span className="topbar-auth-placeholder" aria-hidden />
          ) : user ? (
            <>
              <button type="button" className="topbar-nav-btn topbar-fav-catalog" onClick={onOpenFavorites}>
                <FavoriteStarIcon className="topbar-fav-star-svg" />
                <span>Избранное</span>
              </button>
              <div className="topbar-user-block">
                <span className="topbar-user" title={user.email}>
                  {user.username}
                </span>
                <button type="button" className="topbar-logout" onClick={() => void logout()}>
                  Выйти
                </button>
              </div>
            </>
          ) : (
            <>
              <button type="button" className="topbar-nav-btn" onClick={() => openAuthModal("login")}>
                Авторизация
              </button>
              <button type="button" className="topbar-nav-btn active" onClick={() => openAuthModal("register")}>
                Регистрация
              </button>
            </>
          )}
        </div>
      </div>
    </header>
  );
}
