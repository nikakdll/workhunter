import "./TemplatePage.css";

type Props = { onBack: () => void; onAbout?: () => void };

const RESUME_TEMPLATE = `ФИО: Иванов Иван Иванович
Город: Москва
Телефон: +7 (999) 123-45-67
Email: ivan@example.com

ЖЕЛАЕМАЯ ДОЛЖНОСТЬ
Python Backend Developer

ОПЫТ РАБОТЫ
Опыт работы: 3 года

Компания: ООО Технологии
Период: 2022 — 2024
Должность: Backend-разработчик
Обязанности: Разработка REST API на FastAPI, работа с PostgreSQL, оптимизация запросов, написание юнит-тестов на pytest.

Компания: ООО Стартап
Период: 2021 — 2022
Должность: Junior Python Developer
Обязанности: Разработка микросервисов на Flask, интеграция с внешними API, настройка Docker-окружения.

НАВЫКИ
Python, FastAPI, Django, Flask
PostgreSQL, Redis, SQLAlchemy
Docker, Git, Linux
REST API, pytest, Celery
SQL, asyncio

ОБРАЗОВАНИЕ
Бакалавр, Московский государственный университет
Факультет: Прикладная математика и информатика
Год окончания: 2021

О СЕБЕ
Опыт разработки серверных приложений на Python. Знаком с микросервисной архитектурой.
Умею работать в команде по методологии Agile/Scrum.
`;

const TIPS = [
  {
    icon: "📍",
    title: "Укажите город",
    desc: "Напишите «Город: Москва» — система автоматически найдёт вакансии в вашем городе через HH API.",
  },
  {
    icon: "🛠️",
    title: "Секция «Навыки»",
    desc: "Перечислите технологии через запятую или с новой строки под заголовком «Навыки». Это самая важная секция для подбора.",
  },
  {
    icon: "💼",
    title: "Желаемая должность",
    desc: "Укажите конкретное название позиции: «Python Backend Developer», «Data Engineer» — система использует это для поиска.",
  },
  {
    icon: "📅",
    title: "Опыт в годах",
    desc: "Напишите «Опыт работы: 3 года» — система определит ваш уровень (Junior / Middle / Senior) и подберёт подходящие вакансии.",
  },
  {
    icon: "🏢",
    title: "Компании",
    desc: "Указывайте полные названия компаний — система использует NER для их распознавания и анализа вашего опыта.",
  },
  {
    icon: "📝",
    title: "Описание обязанностей",
    desc: "Перечисляйте технологии в описании опыта работы — система найдёт их автоматически даже без явной секции «Навыки».",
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

export default function TemplatePage({ onBack, onAbout }: Props) {
  return (
    <div className="template-layout">
      <header className="topbar">
        <span className="topbar-logo">WorkHunter</span>
        <span className="topbar-sub">Интеллектуальный подбор вакансий</span>
        <nav className="topbar-nav">
          <button className="topbar-nav-btn" onClick={onBack}>Подбор</button>
          <button className="topbar-nav-btn" onClick={onAbout}>О системе</button>
          <button className="topbar-nav-btn active">Шаблон резюме</button>
        </nav>
      </header>

      <div className="template-content">
        {/* Hero */}
        <section className="template-hero">
          <h1 className="template-title">Шаблон резюме</h1>
          <p className="template-lead">
            Скачайте готовый шаблон и заполните его — система распознает структуру
            и подберёт наиболее подходящие вакансии по вашим навыкам и городу.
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
