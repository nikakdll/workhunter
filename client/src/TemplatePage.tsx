import "./TemplatePage.css";
import "./App.css";
import TopBar from "./TopBar";

type Props = { onBack: () => void; onOpenFavorites: () => void };

const RESUME_TEMPLATE = `Город: Воронеж

ЖЕЛАЕМАЯ ДОЛЖНОСТЬ
Frontend-разработчик

ОПЫТ РАБОТЫ
Опыт работы: 1 год

НАВЫКИ
Javascript, Typescript, Next.js, PostgreSQL, Docker, Git, REST API, SQL, CSS, HTML, React, Vue, Vite, ESLint, Prettier, Jira, UI/UX

`;

const TIPS = [
  {
    icon: "📍",
    title: "Город",
    desc: "Нужен для фильтра по региону (HeadHunter, Трудвсем, Habr, Rabota.ru). Укажите строкой «Город: Москва» (двоеточие важно для распознавания).",
  },
  {
    icon: "💼",
    title: "Желаемая должность",
    desc: "Главный сигнал для поискового запроса в вакансиях. Укажите реальную цель, например «Frontend-разработчик» или «Python Backend Developer».",
  },
  {
    icon: "🛠️",
    title: "Навыки",
    desc: "Список технологий через запятую под заголовком «НАВЫКИ» — по ним считается совпадение с требованиями вакансий.",
  },
  {
    icon: "📅",
    title: "Опыт в годах",
    desc: "Строка «Опыт работы: N лет» задаёт уровень (Junior / Middle / Senior) и участвует в ранжировании.",
  },
  {
    icon: "ℹ️",
    title: "ФИО, контакты, образование",
    desc: "Можно добавить в свой файл — но на подбор вакансий в WorkHunter система это не использует. Шаблон минимальный: только поля для поиска.",
  },
];

function downloadTemplate() {
  const blob = new Blob([RESUME_TEMPLATE], { type: "text/plain;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "resume_template.txt";
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

export default function TemplatePage({ onBack, onOpenFavorites }: Props) {
  return (
    <div className="template-layout">
      <TopBar
        activePage="template"
        onMain={onBack}
        onTemplate={() => {}}
        onOpenFavorites={onOpenFavorites}
      />

      <div className="template-content">
        {/* Hero */}
        <section className="template-hero">
          <h1 className="template-title">Шаблон резюме</h1>
          <p className="template-lead">
            Скачайте минимальный шаблон: в нём только блоки, которые участвуют в поиске вакансий
            и ранжировании — город, желаемая должность, опыт в годах и навыки.
          </p>
          <button className="btn-download" onClick={downloadTemplate}>
            ⬇ Скачать шаблон (.txt)
          </button>
        </section>

        <div className="template-main">
          {/* Preview */}
          <section className="template-section">
            <h2 className="template-section-title">Пример заполнения</h2>
            <pre className="template-preview">{RESUME_TEMPLATE}</pre>
          </section>

          {/* Tips */}
          <section className="template-section">
            <h2 className="template-section-title">Советы по заполнению</h2>
            <div className="tips-grid">
              {TIPS.map((tip) => (
                <div key={tip.title} className="tip-card">
                  <span className="tip-icon">{tip.icon}</span>
                  <div>
                    <div className="tip-title">{tip.title}</div>
                    <div className="tip-desc">{tip.desc}</div>
                  </div>
                </div>
              ))}
            </div>
          </section>

          {/* Supported formats */}
          <section className="template-section">
            <h2 className="template-section-title">Поддерживаемые форматы</h2>
            <div className="formats-row">
              <div className="format-badge">
                <span className="format-ext">.txt</span>
                <span className="format-note">Лучший выбор — точное извлечение структуры</span>
              </div>
              <div className="format-badge">
                <span className="format-ext">.pdf</span>
                <span className="format-note">Поддерживается через pdfplumber</span>
              </div>
              <div className="format-badge">
                <span className="format-ext">.docx</span>
                <span className="format-note">Поддерживается через python-docx</span>
              </div>
            </div>
          </section>
        </div>
      </div>
    </div>
  );
}
