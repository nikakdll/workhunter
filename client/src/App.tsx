import { useState } from "react";
import axios from "axios";
import "./App.css";
import { API_BASE_URL } from "./config";
import AboutPage from "./AboutPage";
import TemplatePage from "./TemplatePage";

type Vacancy = {
  id: number;
  title: string;
  company: string;
  skills: string[];
  matched_skills: string[];
  missing_skills: string[];
  relevance: number;
  source: string;
  level: string;
  url?: string;
};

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

type MatchResponse = {
  filename: string;
  analysis: {
    skills: string[];
    positions: string[];
    desired_position_raw?: string | null;
    experience_years: number | null;
    level: string;
    city?: string | null;
    education: string[];
    companies: string[];
    summary: string;
  };
  detected_roles?: DetectedRole[];
  vacancies: Vacancy[];
  recommendations: Recommendation[];
  vacancies_provider?: string;
  fallback_reason?: string | null;
};

function App() {
  const [page, setPage] = useState<"main" | "about" | "template">("main");
  const [file, setFile] = useState<File | null>(null);
  const [result, setResult] = useState<MatchResponse | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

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

  if (page === "about") {
    return <AboutPage onBack={() => setPage("main")} onTemplate={() => setPage("template")} />;
  }
  if (page === "template") {
    return <TemplatePage onBack={() => setPage("main")} onAbout={() => setPage("about")} />;
  }

  const isMain = page === ("main" as string);

  return (
    <div className="layout">
      {/* ── Topbar ── */}
      <header className="topbar">
        <span className="topbar-logo">WorkHunter</span>
        <span className="topbar-sub">Интеллектуальный подбор вакансий</span>
        <nav className="topbar-nav">
          <button
            className={`topbar-nav-btn ${isMain ? "active" : ""}`}
            onClick={() => setPage("main")}
          >
            Подбор
          </button>
          <button
            className="topbar-nav-btn"
            onClick={() => setPage("about")}
          >
            О системе
          </button>
          <button
            className="topbar-nav-btn"
            onClick={() => setPage("template")}
          >
            Шаблон резюме
          </button>
        </nav>
      </header>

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
                  <div className="profile-item">
                    <span className="profile-item-label">Желаемая должность</span>
                    <span className="profile-item-value" style={{ color: "var(--accent)", fontWeight: 600 }}>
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
                      ? `${result.analysis.experience_years} ${result.analysis.experience_years === 1 ? "год" : "лет"}`
                      : "Нет данных"}
                  </span>
                </div>
                {result.analysis.city && (
                  <div className="profile-item">
                    <span className="profile-item-label">📍 Город</span>
                    <span className="profile-item-value">{result.analysis.city}</span>
                  </div>
                )}
                <div className="profile-item">
                  <span className="profile-item-label">Образование</span>
                  <span className="profile-item-value">
                    {result.analysis.education[0] || "Нет данных"}
                  </span>
                </div>
              </div>
            </div>

            {result.detected_roles && result.detected_roles.length > 0 && (
              <div className="panel">
                <div className="panel-title">ML: Определённые роли</div>
                <div className="role-list">
                  {result.detected_roles.map((role) => (
                    <div key={role.label} className="role-item">
                      <span className="role-name">{role.label_ru}</span>
                      <div className="role-bar-wrap">
                        <div
                          className="role-bar"
                          style={{ width: `${Math.round(role.score * 100)}%` }}
                        />
                      </div>
                      <span className="role-score">{Math.round(role.score * 100)}%</span>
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
            <div className="status-bar">
              <span>📡 Источник: <b>{result.vacancies_provider || "—"}</b></span>
              {result.fallback_reason && (
                <span style={{ color: "var(--text-secondary)" }}>· {result.fallback_reason}</span>
              )}
            </div>

            <div className="section-heading">
              Вакансии ({result.vacancies.length})
            </div>

            <div className="vacancies-grid">
              {result.vacancies.map((v) => (
                <div key={`${v.source}-${v.id}`} className="vacancy-card">
                  <div className="vacancy-header">
                    <span className="vacancy-title">{v.title || "Нет данных"}</span>
                    <span className={`relevance-badge ${relevanceColor(v.relevance)}`}>
                      {v.relevance}%
                    </span>
                  </div>

                  <div className="vacancy-meta">
                    <span>🏢 {v.company || "Нет данных"}</span>
                    <span>⚡ {v.level || "Нет данных"}</span>
                    <span>📌 {v.source}</span>
                  </div>

                  {v.url && (
                    <a
                      href={v.url}
                      target="_blank"
                      rel="noreferrer"
                      className="vacancy-link"
                    >
                      Открыть вакансию →
                    </a>
                  )}

                  {v.matched_skills.length > 0 && (
                    <div className="vacancy-skills-row">
                      <span className="skills-row-label">Совпадают</span>
                      <div className="tags">
                        {v.matched_skills.map((s) => (
                          <span key={s} className="tag green">{s}</span>
                        ))}
                      </div>
                    </div>
                  )}

                  {v.missing_skills.length > 0 && (
                    <div className="vacancy-skills-row">
                      <span className="skills-row-label">Пробелы</span>
                      <div className="tags">
                        {v.missing_skills.slice(0, 6).map((s) => (
                          <span key={s} className="tag red">{s}</span>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              ))}
            </div>
          </>
        )}
      </main>
    </div>
  );
}

export default App;
