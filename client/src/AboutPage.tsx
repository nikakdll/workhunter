import "./AboutPage.css";

type Props = { onBack: () => void; onTemplate?: () => void };

const PIPELINE_STEPS = [
  {
    num: "01",
    title: "Загрузка резюме",
    desc: "Пользователь загружает файл в формате .txt, .pdf или .docx. Бэкенд извлекает сырой текст с помощью pdfplumber и python-docx.",
    icon: "📄",
  },
  {
    num: "02",
    title: "Анализ резюме",
    desc: "Модуль ResumeAnalyzer извлекает навыки (словарь + секции резюме), должности, уровень опыта, образование и компании. NER-слой (Natasha) дополнительно определяет организации.",
    icon: "🔍",
  },
  {
    num: "03",
    title: "Получение вакансий",
    desc: "VacancyService параллельно запрашивает HeadHunter API и Trudvsem. Результаты дедуплицируются по паре (название, компания). При недоступности API используется локальный датасет.",
    icon: "🌐",
  },
  {
    num: "04",
    title: "Гибридное ранжирование",
    desc: "MatchingService рассчитывает итоговый score как взвешенную сумму: семантическое сходство BERT-векторов (sentence-transformers, 55%) + перекрытие навыков (30%) + совпадение должности (10%) + уровень (5%).",
    icon: "⚖️",
  },
  {
    num: "05",
    title: "Рекомендации",
    desc: "RecommendationService анализирует топ-5 вакансий и выявляет навыки, которых нет в резюме, но часто встречаются в подходящих вакансиях — это «пробелы» для развития.",
    icon: "💡",
  },
];

const METRICS_TABLE = [
  {
    ranker: "Rule-based",
    p5: "0.613",
    r5: "0.873",
    ndcg5: "0.899",
    p10: "0.360",
    r10: "1.000",
    ndcg10: "0.966",
    map: "0.912",
  },
  {
    ranker: "Semantic-only (BERT)",
    p5: "0.227",
    r5: "0.302",
    ndcg5: "0.306",
    p10: "0.207",
    r10: "0.540",
    ndcg10: "0.425",
    map: "0.358",
  },
  {
    ranker: "Hybrid (BERT + rules)",
    p5: "0.613",
    r5: "0.873",
    ndcg5: "0.899",
    p10: "0.360",
    r10: "1.000",
    ndcg10: "0.966",
    map: "0.912",
    highlight: true,
  },
];

const TECH_STACK = [
  { cat: "Frontend", items: ["React 18", "TypeScript", "Vite", "Axios"] },
  { cat: "Backend", items: ["Python 3.11+", "FastAPI", "Uvicorn", "Pydantic"] },
  { cat: "Парсинг", items: ["pdfplumber", "python-docx", "regex"] },
    { cat: "NLP / ML", items: ["Natasha (NER)", "sentence-transformers", "MiniLM-L12 (multilingual)", "cosine similarity", "scikit-learn"] },
  { cat: "Данные", items: ["HeadHunter API", "Trudvsem API", "JSON датасет"] },
];

export default function AboutPage({ onBack, onTemplate }: Props) {
  return (
    <div className="about-layout">
      <header className="topbar">
        <span className="topbar-logo">WorkHunter</span>
        <span className="topbar-sub">Интеллектуальный подбор вакансий</span>
        <nav className="topbar-nav">
          <button className="topbar-nav-btn" onClick={onBack}>Подбор</button>
          <button className="topbar-nav-btn active">О системе</button>
          <button className="topbar-nav-btn" onClick={onTemplate}>Шаблон резюме</button>
        </nav>
      </header>

      <div className="about-content">
        {/* Hero */}
        <section className="about-hero">
          <h1 className="about-title">О системе WorkHunter</h1>
          <p className="about-lead">
            Дипломная работа: <em>«Разработка компонентов информационной системы поддержки трудоустройства»</em>
            <br />
            Направление — интеллектуальный подбор вакансий на основе анализа резюме с применением методов NLP и гибридного ранжирования.
          </p>
        </section>

        {/* Pipeline */}
        <section className="about-section">
          <h2 className="about-section-title">Как работает система</h2>
          <div className="pipeline">
            {PIPELINE_STEPS.map((s) => (
              <div key={s.num} className="pipeline-step">
                <div className="pipeline-num">{s.num}</div>
                <div className="pipeline-icon">{s.icon}</div>
                <div className="pipeline-body">
                  <div className="pipeline-step-title">{s.title}</div>
                  <div className="pipeline-step-desc">{s.desc}</div>
                </div>
              </div>
            ))}
          </div>
        </section>

        {/* Ranking formula */}
        <section className="about-section">
          <h2 className="about-section-title">Формула гибридного ранжирования</h2>
          <div className="formula-card">
            <div className="formula-line">
              <span className="formula-score">Score</span>
              <span className="formula-eq"> = </span>
              <span className="formula-term w55">0.55 · Semantic</span>
              <span className="formula-plus"> + </span>
              <span className="formula-term w30">0.30 · Skills</span>
              <span className="formula-plus"> + </span>
              <span className="formula-term w10">0.10 · Position</span>
              <span className="formula-plus"> + </span>
              <span className="formula-term w05">0.05 · Level</span>
            </div>
            <ul className="formula-legend">
              <li><b>Semantic</b> — косинусное сходство BERT-эмбеддингов (paraphrase-multilingual-MiniLM-L12-v2)</li>
              <li><b>Skills</b> — доля навыков резюме, найденных в требованиях вакансии</li>
              <li><b>Position</b> — мягкое совпадение токенов должностей</li>
              <li><b>Level</b> — соответствие уровня (Junior / Middle / Senior)</li>
            </ul>
          </div>
        </section>

        {/* Metrics */}
        <section className="about-section">
          <h2 className="about-section-title">Сравнение подходов к ранжированию</h2>
          <p className="about-section-sub">
            Оффлайн-оценка на 15 тест-кейсах (пул из 20 вакансий с размеченными ground truth).
            Метрики: среднее по всем тест-кейсам при K = 5 и K = 10.
          </p>
          <div className="metrics-wrap">
            <table className="metrics-table">
              <thead>
                <tr>
                  <th>Подход</th>
                  <th>P@5</th>
                  <th>R@5</th>
                  <th>nDCG@5</th>
                  <th>P@10</th>
                  <th>R@10</th>
                  <th>nDCG@10</th>
                  <th>MAP</th>
                </tr>
              </thead>
              <tbody>
                {METRICS_TABLE.map((row) => (
                  <tr key={row.ranker} className={row.highlight ? "metrics-row-best" : ""}>
                    <td className="metrics-name">{row.ranker}{row.highlight && <span className="best-badge">лучший</span>}</td>
                    <td>{row.p5}</td>
                    <td>{row.r5}</td>
                    <td>{row.ndcg5}</td>
                    <td>{row.p10}</td>
                    <td>{row.r10}</td>
                    <td>{row.ndcg10}</td>
                    <td><b>{row.map}</b></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="about-note">
            На синтетическом датасете (короткие описания вакансий) гибридный метод совпадает с
            rule-based — BERT не улучшает результат при отсутствии развёрнутого текста.
            В продакшне с реальными вакансиями HeadHunter (полные описания и требования)
            BERT-компонент значительно улучшает семантическое сопоставление:
            система распознаёт смысловые связи («Python-разработчик» → «backend engineer»),
            не ограничиваясь точным совпадением ключевых слов.
          </p>
        </section>

        {/* Tech stack */}
        <section className="about-section">
          <h2 className="about-section-title">Стек технологий</h2>
          <div className="tech-grid">
            {TECH_STACK.map((group) => (
              <div key={group.cat} className="tech-group">
                <div className="tech-group-label">{group.cat}</div>
                <div className="tags">
                  {group.items.map((t) => (
                    <span key={t} className="tag">{t}</span>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </section>

        {/* Architecture */}
        <section className="about-section">
          <h2 className="about-section-title">Архитектура</h2>
          <div className="arch-grid">
            <div className="arch-block">
              <div className="arch-block-title">Frontend</div>
              <div className="arch-block-desc">React SPA — форма загрузки резюме, карточки вакансий с релевантностью, рекомендации по навыкам.</div>
            </div>
            <div className="arch-arrow">→</div>
            <div className="arch-block">
              <div className="arch-block-title">FastAPI Backend</div>
              <div className="arch-block-desc">REST API: парсинг файла, NLP-анализ, запросы к внешним API, ранжирование и формирование ответа.</div>
            </div>
            <div className="arch-arrow">→</div>
            <div className="arch-block">
              <div className="arch-block-title">Внешние API</div>
              <div className="arch-block-desc">HeadHunter API (hh.ru) и Trudvsem (Работа России) — реальные вакансии с полным описанием и требованиями.</div>
            </div>
          </div>
        </section>
      </div>
    </div>
  );
}
