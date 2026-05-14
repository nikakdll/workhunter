import { useEffect, useState } from "react";
import axios from "axios";
import "./App.css";
import { API_BASE_URL } from "./config";
import TemplatePage from "./TemplatePage";
import TopBar from "./TopBar";
import { AuthModal } from "./AuthModal";
import FavoritesModal from "./FavoritesModal";
import { FavoriteStarIcon } from "./FavoriteStarIcon";
import { useAuth } from "./AuthContext";

type Vacancy = {
  id: number | string;
  title: string;
  company: string;
  skills: string[];
  relevance: number;
  source: string;
  level: string;
  position?: string;
  url?: string;
  vacancy_city?: string;
  is_remote?: boolean;
};

const STACK_TAGS_MAX = 8;

/** Нормализация для сопоставления с навыками из резюме (без словаря шума). */
function canonSkillKey(s: string): string {
  return s
    .trim()
    .toLowerCase()
    .replace(/[\s._\-/]+/g, "");
}

/**
 * Показ стека только по пересечению с навыками резюме: мусор из парсинга
 * вакансии (случайные слова) сюда не попадает.
 */
function filterVacancyStackForDisplay(
  vacancySkills: string[],
  resumeSkills: string[],
  max: number
): string[] {
  const cleanResume = (resumeSkills || [])
    .map((s) => s.trim())
    .filter((s) => s.length >= 2 && s.length <= 64);
  if (cleanResume.length === 0) return [];

  const keys = new Set(cleanResume.map(canonSkillKey).filter((k) => k.length >= 2));
  const out: string[] = [];
  const seen = new Set<string>();

  const matches = (vRaw: string): boolean => {
    const t = vRaw.trim();
    if (t.length < 2 || t.length > 64) return false;
    const c = canonSkillKey(t);
    if (keys.has(c)) return true;
    for (const r of cleanResume) {
      const cr = canonSkillKey(r);
      if (!cr || c.length < 2) continue;
      if (c === cr) return true;
      if (c.length >= 3 && cr.length >= 3 && (c.startsWith(cr) || cr.startsWith(c))) {
        return true;
      }
    }
    return false;
  };

  for (const raw of vacancySkills) {
    if (!raw) continue;
    const str = String(raw);
    if (!matches(str)) continue;
    const k = canonSkillKey(str);
    if (seen.has(k)) continue;
    seen.add(k);
    out.push(str.trim());
    if (out.length >= max) break;
  }
  return out;
}

type LocationBucket = "local" | "remote" | "other";

function locationBucket(v: Vacancy, resumeCity: string): LocationBucket | null {
  const rc = resumeCity.trim();
  if (!rc) return null;
  // Сначала удалёнка: иначе вакансия с той же геометкой в офисе попадала в «свой город».
  if (v.is_remote) return "remote";
  const vc = (v.vacancy_city || "").trim();
  if (!vc) return "other";
  const r1 = displayCityName(rc).toLowerCase();
  const v1 = displayCityName(vc).toLowerCase();
  if (r1 && v1 && r1 === v1) return "local";
  const a = rc.toLowerCase();
  const b = vc.toLowerCase();
  if (b.includes(a) || a.includes(b)) return "local";
  return "other";
}

function partitionByLocation(
  vacancies: Vacancy[],
  resumeCity: string | null | undefined
): { useFlat: boolean; local: Vacancy[]; remote: Vacancy[]; other: Vacancy[] } {
  const city = resumeCity?.trim() ?? "";
  if (!city) {
    return { useFlat: true, local: [], remote: [], other: [] };
  }
  const local: Vacancy[] = [];
  const remote: Vacancy[] = [];
  const other: Vacancy[] = [];
  for (const v of vacancies) {
    const b = locationBucket(v, city);
    if (b === "local") local.push(v);
    else if (b === "remote") remote.push(v);
    else other.push(v);
  }
  return { useFlat: false, local, remote, other };
}

type Recommendation = {
  skill: string;
  count: number;
  importance: number;
  avg_relevance?: number;
};

type DetectedRole = {
  label: string;
  label_ru: string;
  search_query: string;
  score: number;
};

type RecommendationsContext = {
  profession_query: string;
  vacancies_analyzed: number;
  source: string;
  market_fetch_provider?: string | null;
  market_fetch_fallback_reason?: string | null;
};

type MatchResponse = {
  filename: string;
  analysis: {
    skills: string[];
    positions: string[];
    desired_position_raw?: string | null;
    experience_years: number | null;
    level: string;
    city?: string | null;
    summary: string;
  };
  detected_roles?: DetectedRole[];
  vacancies: Vacancy[];
  recommendations: Recommendation[];
  recommendations_context?: RecommendationsContext;
  vacancies_provider?: string;
  fallback_reason?: string | null;
};

function vacancyFavoriteKey(v: Vacancy): string {
  return `${v.source}|${String(v.id)}`;
}

/** Склонение: 1 год, 2–4 года, 5–20 лет, 11–14 лет. */
function yearsWordRu(n: number): "год" | "года" | "лет" {
  const n0 = Math.floor(Math.abs(n));
  const c100 = n0 % 100;
  if (c100 >= 11 && c100 <= 14) return "лет";
  const c10 = n0 % 10;
  if (c10 === 1) return "год";
  if (c10 >= 2 && c10 <= 4) return "года";
  return "лет";
}

function formatExperienceYears(n: number): string {
  return `${n} ${yearsWordRu(n)}`;
}

/** «г. », «г » в начале; только для согласованного с displayCityName разбора. */
function stripGorodPrefix(s: string): string {
  return s.replace(/^\s*г[.\s]\s*/i, "").trim();
}

/**
 * Краткое имя для UI и сравнения: «Москва», «Санкт-Петербург», «Воронеж»;
 * префикс «г.»/«г» у этих трёх снимаем. Остальные города — как в строке.
 */
function displayCityName(raw: string): string {
  const t = stripGorodPrefix((raw || "").trim());
  if (!t) return "";
  const low = t.toLowerCase();
  if (low === "спб" || /санкт(-|\s+)?пет|петербург/.test(low)) {
    return "Санкт-Петербург";
  }
  if (/воронеж/.test(low)) return "Воронеж";
  if (/москв/.test(low) && !/петербург/.test(low)) return "Москва";
  return t;
}

/** Заголовок «В …» (предложный падёж) — словарь для трёх городов, иначе как в `displayCityName` */
function cityInHeadingLocative(raw: string): string {
  const d = displayCityName(raw);
  if (!d) return (raw || "").trim();
  const k = d.toLowerCase();
  if (k === "москва") return "Москве";
  if (k === "санкт-петербург") return "Санкт-Петербурге";
  if (k === "воронеж") return "Воронеже";
  return d;
}

/** "Trudvsem+Habr" -> "Trudvsem, Habr" (как в ответе API) */
function formatSourcesList(provider: string): string {
  return provider
    .split(/\+/g)
    .map((s) => s.trim())
    .filter(Boolean)
    .join(", ");
}

/** Секция «Недоступны: ...» в fallback_reason */
function parseUnavailableNames(
  fallback: string | null | undefined
): string | null {
  if (!fallback) return null;
  const m = fallback.match(/Недоступны:\s*([^;]+)/i);
  if (!m) return null;
  const rest = m[1].trim();
  return rest || null;
}

function App() {
  const [page, setPage] = useState<"main" | "template">("main");
  const [file, setFile] = useState<File | null>(null);
  const [result, setResult] = useState<MatchResponse | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [favoritesOpen, setFavoritesOpen] = useState(false);
  const [favoriteKeys, setFavoriteKeys] = useState<Set<string>>(() => new Set());
  const { user, openAuthModal } = useAuth();

  useEffect(() => {
    if (!result?.vacancies?.length || !user) {
      setFavoriteKeys(new Set());
      return;
    }
    let cancelled = false;
    axios
      .post<{ keys: string[] }>(
        `${API_BASE_URL}/favorites/status`,
        {
          vacancies: result.vacancies.map((v) => ({
            source: v.source,
            external_id: String(v.id),
          })),
        },
        { withCredentials: true }
      )
      .then((r) => {
        if (!cancelled) setFavoriteKeys(new Set(r.data.keys || []));
      })
      .catch(() => {
        if (!cancelled) setFavoriteKeys(new Set());
      });
    return () => {
      cancelled = true;
    };
  }, [result, user]);

  const handleStarVacancy = async (v: Vacancy) => {
    if (!user) {
      openAuthModal("login");
      return;
    }
    const key = vacancyFavoriteKey(v);
    try {
      const { data } = await axios.post<{ favorited: boolean }>(
        `${API_BASE_URL}/favorites/toggle`,
        {
          source: v.source,
          external_id: String(v.id),
          title_snapshot: v.title,
          company_snapshot: v.company,
          vacancy_url: v.url ?? null,
        },
        { withCredentials: true }
      );
      setFavoriteKeys((prev) => {
        const next = new Set(prev);
        if (data.favorited) next.add(key);
        else next.delete(key);
        return next;
      });
    } catch {
      /* ignore */
    }
  };

  const handleMatch = async () => {
    if (!file) { setError("Выберите файл резюме"); return; }
    setLoading(true);
    setError("");
    setResult(null);

    const formData = new FormData();
    formData.append("file", file);

    try {
      const response = await axios.post<MatchResponse>(
        `${API_BASE_URL}/resume/match`,
        formData,
        { headers: { "Content-Type": "multipart/form-data" } }
      );
      setResult(response.data);
    } catch (err: unknown) {
      setError(
        axios.isAxiosError(err)
          ? err.response?.data?.detail || "Ошибка подбора вакансий"
          : "Неизвестная ошибка"
      );
    } finally {
      setLoading(false);
    }
  };

  const relevanceColor = (r: number) => {
    if (r >= 55) return "green";
    if (r >= 30) return "yellow";
    return "";
  };

  const renderVacancyCard = (v: Vacancy, resumeSkillList: string[]) => {
    const rawCity = (v.vacancy_city || "").trim();
    const loc = rawCity
      ? displayCityName(rawCity)
      : v.is_remote
        ? "Удалённо"
        : "";
    const stackTags = filterVacancyStackForDisplay(
      v.skills || [],
      resumeSkillList,
      STACK_TAGS_MAX
    );
    const subtitle = (v.position || "").trim();
    const showSubtitle =
      subtitle &&
      subtitle.toLowerCase() !== (v.title || "").trim().toLowerCase();
    const fav = favoriteKeys.has(vacancyFavoriteKey(v));
    return (
      <div key={`${v.source}-${v.id}`} className="vacancy-card">
        <div className="vacancy-header">
          <div className="vacancy-title-block">
            <span className="vacancy-title">{v.title || "Нет данных"}</span>
            {showSubtitle && (
              <span className="vacancy-subtitle">{subtitle}</span>
            )}
          </div>
          <div className="vacancy-header-actions">
            <button
              type="button"
              className={`vacancy-star ${fav ? "vacancy-star--on" : ""}`}
              aria-label={fav ? "Убрать из избранного" : "Добавить в избранное"}
              aria-pressed={fav}
              title={fav ? "В избранном" : "В избранное"}
              onClick={() => void handleStarVacancy(v)}
            >
              <FavoriteStarIcon className="vacancy-star-svg" size={18} />
            </button>
            <span className={`relevance-badge ${relevanceColor(v.relevance)}`}>
              {v.relevance}%
            </span>
          </div>
        </div>

        <div className="vacancy-chips" aria-label="Параметры вакансии">
          <span className="vacancy-chip vacancy-chip--company" title="Компания">
            {v.company || "Компания не указана"}
          </span>
          {loc && (
            <span className="vacancy-chip" title="Локация">
              {loc}
            </span>
          )}
          <span className="vacancy-chip" title="Уровень">
            {v.level || "—"}
          </span>
        </div>

        {stackTags.length > 0 && (
          <div className="vacancy-stack" aria-label="Навыки вакансии, совпадающие с резюме">
            <span className="vacancy-stack-label">Совпадения с резюме</span>
            <div className="vacancy-stack-tags">
              {stackTags.map((s, i) => (
                <span key={`${s}-${i}`} className="vacancy-stack-tag">
                  {s}
                </span>
              ))}
            </div>
          </div>
        )}

        {(v.url || v.source) && (
          <div className="vacancy-card-footer">
            {v.url && (
              <a
                href={v.url}
                target="_blank"
                rel="noreferrer"
                className="vacancy-cta"
              >
                Подробнее о вакансии
              </a>
            )}
            {v.source && (
              <p className="vacancy-source-line">Источник: {v.source}</p>
            )}
          </div>
        )}
      </div>
    );
  };

  const modals = (
    <>
      <AuthModal />
      <FavoritesModal
        open={favoritesOpen}
        onClose={() => setFavoritesOpen(false)}
        onFavoriteRemoved={(key) => {
          setFavoriteKeys((prev) => {
            const next = new Set(prev);
            next.delete(key);
            return next;
          });
        }}
      />
    </>
  );

  if (page === "template") {
    return (
      <>
        {modals}
        <TemplatePage
          onBack={() => setPage("main")}
          onOpenFavorites={() => setFavoritesOpen(true)}
        />
      </>
    );
  }

  return (
    <>
      {modals}
      <div className="layout">
      {/* ── Topbar ── */}
      <TopBar
        activePage="main"
        onMain={() => setPage("main")}
        onTemplate={() => setPage("template")}
        onOpenFavorites={() => setFavoritesOpen(true)}
      />

      {/* ── Sidebar ── */}
      <aside className="sidebar">
        {/* Upload */}
        <div className="panel">
          <div className="panel-title">Резюме</div>
          <div className="upload-area">
            <label className="file-label">
              <span>📄 Загрузить файл</span>
              <input
                type="file"
                accept=".txt,.pdf,.docx"
                onChange={(e) => {
                  setFile(e.target.files?.[0] || null);
                  setError("");
                  setResult(null);
                }}
              />
            </label>
            {file && <span className="file-name">{file.name}</span>}
            <button className="btn" onClick={handleMatch} disabled={loading}>
              {loading ? <><span className="spinner" /> Подбираем...</> : "Найти вакансии"}
            </button>
          </div>
        </div>

        {/* Profile */}
        {result && (
          <>
            <div className="panel">
              <div className="panel-title">Профиль</div>
              <div className="profile-row">
                {result.analysis.desired_position_raw && (
                  <div className="profile-item profile-item--stacked">
                    <span className="profile-item-label">Желаемая должность</span>
                    <span
                      className="profile-item-value profile-item-value--desired"
                    >
                      {result.analysis.desired_position_raw}
                    </span>
                  </div>
                )}
                <div className="profile-item">
                  <span className="profile-item-label">Уровень</span>
                  <span className="profile-item-value">
                    {result.analysis.level || "Нет данных"}
                  </span>
                </div>
                <div className="profile-item">
                  <span className="profile-item-label">Опыт</span>
                  <span className="profile-item-value">
                    {result.analysis.experience_years != null
                      ? formatExperienceYears(result.analysis.experience_years)
                      : "Нет данных"}
                  </span>
                </div>
                {result.analysis.city && (
                  <div className="profile-item">
                    <span className="profile-item-label">📍 Город</span>
                    <span className="profile-item-value">
                      {result.analysis.city
                        ? displayCityName(result.analysis.city)
                        : ""}
                    </span>
                  </div>
                )}
              </div>
            </div>

            {result.detected_roles && result.detected_roles.length > 0 && (
              <div className="panel">
                <div className="panel-title">ML: Определённые роли</div>
                <div className="role-list">
                  {result.detected_roles.map((role) => (
                    <div key={role.label} className="role-item">
                      <div className="role-name">{role.label_ru}</div>
                      <div className="role-bar-row">
                        <div className="role-bar-wrap">
                          <div
                            className="role-bar"
                            style={{ width: `${Math.round(role.score * 100)}%` }}
                          />
                        </div>
                        <span className="role-score">
                          {Math.round(role.score * 100)}%
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            <div className="panel">
              <div className="panel-title">Навыки из резюме</div>
              <div className="tags">
                {result.analysis.skills.length > 0
                  ? result.analysis.skills.map((s) => (
                      <span key={s} className="tag">{s}</span>
                    ))
                  : <span style={{ fontSize: 13, color: "var(--text-muted)" }}>не обнаружены</span>
                }
              </div>
            </div>

            {result.recommendations.length > 0 && (
              <div className="panel">
                <div className="panel-title">Что стоит изучить</div>
                {(() => {
                  const rc = result.recommendations_context;
                  const hint =
                    rc?.source === "profession_market" && rc.vacancies_analyzed > 0
                      ? `По ${rc.vacancies_analyzed} вакансиям по запросу «${rc.profession_query}» (приоритет: название, затем уровень)`
                      : rc?.source === "displayed_vacancies"
                        ? "По вакансиям из текущей подборки"
                        : null;
                  return hint ? <p className="rec-context">{hint}</p> : null;
                })()}
                <div className="rec-list">
                  {result.recommendations.slice(0, 8).map((r) => (
                    <div key={r.skill} className="rec-item">
                      <span className="rec-label">{r.skill}</span>
                      <div className="rec-bar-wrap">
                        <div className="rec-bar" style={{ width: `${r.importance}%` }} />
                      </div>
                      <span className="rec-pct">{r.importance}%</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </>
        )}
      </aside>

      {/* ── Main ── */}
      <main className="main">
        {error && <div className="error">{error}</div>}

        {!result && !loading && !error && (
          <div className="empty">
            <span className="empty-icon">🔍</span>
            <p>Загрузите резюме и нажмите «Найти вакансии»</p>
            <p style={{ fontSize: 12 }}>Поддерживаются форматы .txt, .pdf, .docx</p>
          </div>
        )}

        {result && (
          <>
            {result.vacancies.length === 0 ? (
              <div className="empty">
                <span className="empty-icon">⚠️</span>
                <p>
                  {result.fallback_reason && result.fallback_reason.includes("Недоступны")
                    ? "Внешние источники вакансий временно недоступны"
                    : "По вашему запросу ничего не найдено"}
                </p>
                {result.fallback_reason && (
                  <p style={{ fontSize: 12, color: "var(--text-secondary)" }}>
                    {result.fallback_reason}
                  </p>
                )}
                <p style={{ fontSize: 12 }}>
                  Попробуйте изменить желаемую должность, уровень или повторить запрос позже
                </p>
              </div>
            ) : (
              <>
            {(() => {
              const resumeCity = result.analysis.city;
              const resumeSkillList = result.analysis.skills ?? [];
              const byRelevance = [...result.vacancies].sort(
                (a, b) => b.relevance - a.relevance
              );
              const { useFlat, local, remote } = partitionByLocation(
                byRelevance,
                resumeCity
              );
              const card = (v: Vacancy) =>
                renderVacancyCard(v, resumeSkillList);
              const countShown = useFlat
                ? byRelevance.length
                : local.length + remote.length;
              if (useFlat) {
                return (
                  <>
                    <div className="section-heading">
                      Вакансии ({countShown})
                    </div>
                    <div className="vacancies-grid">
                      {byRelevance.map(card)}
                    </div>
                  </>
                );
              }
              if (local.length === 0 && remote.length === 0) {
                return (
                  <>
                    <div className="section-heading">Вакансии (0)</div>
                    {byRelevance.length > 0 && (
                      <p className="vacancy-region-sub" style={{ margin: "0 0 8px" }}>
                        В «своём городе» и «удалённо» сейчас нет вакансий из подборки;
                        раздел «другие города» отключён.
                      </p>
                    )}
                  </>
                );
              }
              const sortVac = (vs: typeof result.vacancies) =>
                [...vs].sort((a, b) => b.relevance - a.relevance);
              const remoteNoCity = remote.every(
                (v) => !(v.vacancy_city || "").trim()
              );
              return (
                <>
                  <div className="section-heading">
                    Вакансии ({countShown})
                  </div>
                  {local.length > 0 && (
                    <section className="vacancy-region-block">
                      <h3 className="vacancy-region-heading">
                        В {cityInHeadingLocative(resumeCity ?? "")}
                      </h3>
                      <div className="vacancies-grid">
                        {sortVac(local).map(card)}
                      </div>
                    </section>
                  )}
                  {remote.length > 0 && (
                    <section className="vacancy-region-block">
                      <h3 className="vacancy-region-heading">Удалённый формат</h3>
                      {remoteNoCity && (
                        <p className="vacancy-region-sub">
                          Город в карточках вакансий не указан (удалённая работа)
                        </p>
                      )}
                      <div className="vacancies-grid">
                        {sortVac(remote).map(card)}
                      </div>
                    </section>
                  )}
                </>
              );
            })()}
              </>
            )}
          </>
        )}
      </main>

      {result && result.vacancies_provider && (() => {
        const unavailable = parseUnavailableNames(result.fallback_reason);
        return (
        <footer
          className="page-footer"
          role="contentinfo"
          aria-label="Источники данных о вакансиях"
        >
          <div className="status-bar status-bar--stacked">
            <p className="status-bar-line">
              Источники:{" "}
              <b>{formatSourcesList(result.vacancies_provider)}</b>
            </p>
            {unavailable && (
              <p className="status-bar-line status-bar-line--secondary">
                Недоступно: <b>{unavailable}</b>
              </p>
            )}
          </div>
        </footer>
        );
      })()}
      </div>
    </>
  );
}

export default App;
