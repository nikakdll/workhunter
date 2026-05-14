import axios from "axios";
import { useEffect, useState } from "react";
import { API_BASE_URL } from "./config";
import "./App.css";

export type FavoriteRow = {
  id: number;
  source: string;
  external_id: string;
  vacancy_url: string | null;
  title_snapshot: string | null;
  company_snapshot: string | null;
};

type Props = {
  open: boolean;
  onClose: () => void;
  /** Ключ `${source}|${external_id}` — синхронизация со звёздочками в подборе */
  onFavoriteRemoved?: (favoriteKey: string) => void;
};

function favoriteKey(row: FavoriteRow): string {
  return `${row.source}|${row.external_id}`;
}

export default function FavoritesModal({ open, onClose, onFavoriteRemoved }: Props) {
  const [items, setItems] = useState<FavoriteRow[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [deletingId, setDeletingId] = useState<number | null>(null);

  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    setLoading(true);
    setError("");
    axios
      .get<FavoriteRow[]>(`${API_BASE_URL}/favorites`, { withCredentials: true })
      .then((r) => {
        if (!cancelled) setItems(r.data);
      })
      .catch(() => {
        if (!cancelled) setError("Не удалось загрузить избранное");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [open]);

  async function removeFavorite(row: FavoriteRow) {
    const key = favoriteKey(row);
    setError("");
    setDeletingId(row.id);
    try {
      await axios.delete(`${API_BASE_URL}/favorites/${row.id}`, { withCredentials: true });
      setItems((prev) => prev.filter((x) => x.id !== row.id));
      onFavoriteRemoved?.(key);
    } catch {
      setError("Не удалось удалить из избранного");
    } finally {
      setDeletingId(null);
    }
  }

  if (!open) return null;

  return (
    <div className="modal-overlay" role="presentation" onMouseDown={onClose}>
      <div
        className="modal-sheet modal-sheet--wide"
        role="dialog"
        aria-modal="true"
        aria-labelledby="fav-modal-title"
        onMouseDown={(e) => e.stopPropagation()}
      >
        <button type="button" className="modal-close" aria-label="Закрыть" onClick={onClose}>
          ×
        </button>
        <h2 id="fav-modal-title" className="modal-title">
          Избранные вакансии
        </h2>

        {loading && <p className="modal-sub">Загрузка…</p>}
        {error && <div className="modal-error">{error}</div>}

        {!loading && !error && items.length === 0 && (
          <p className="modal-sub">Пока пусто — отметьте звёздочкой вакансии в подборе.</p>
        )}

        {!loading && items.length > 0 && (
          <ul className="favorites-list">
            {items.map((row) => (
              <li key={`${row.source}-${row.id}`} className="favorites-item">
                <div className="favorites-item-main">
                  <div className="favorites-title">{row.title_snapshot || "Вакансия"}</div>
                  <div className="favorites-meta">
                    <span className="favorites-company">{row.company_snapshot || "—"}</span>
                    <span className="favorites-source">{row.source}</span>
                  </div>
                </div>
                <div className="favorites-item-actions">
                  {row.vacancy_url && (
                    <a
                      className="favorites-link"
                      href={row.vacancy_url}
                      target="_blank"
                      rel="noreferrer"
                    >
                      Открыть
                    </a>
                  )}
                  <button
                    type="button"
                    className="favorites-delete"
                    aria-label="Удалить из избранного"
                    disabled={deletingId === row.id}
                    onClick={() => void removeFavorite(row)}
                  >
                    {deletingId === row.id ? "Удаление…" : "Удалить"}
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
