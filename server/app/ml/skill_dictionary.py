SKILL_ALIASES: dict[str, list[str]] = {
    # ── Python экосистема ──────────────────────────────────────────────────
    "Python":        ["python", "python3", "python 3", "py"],
    "Django":        ["django", "django rest framework", "drf", "django orm"],
    "FastAPI":       ["fastapi", "fast api"],
    "Flask":         ["flask"],
    "Aiohttp":       ["aiohttp", "aio-http"],
    "SQLAlchemy":    ["sqlalchemy", "sqlalchemy orm"],
    "Celery":        ["celery"],
    "Pydantic":      ["pydantic"],
    "pytest":        ["pytest", "py.test", "unittest"],
    "asyncio":       ["asyncio", "async/await", "async await", "асинхронное программирование"],

    # ── Базы данных ────────────────────────────────────────────────────────
    "PostgreSQL":    ["postgresql", "postgres", "psql", "pg"],
    "MySQL":         ["mysql"],
    "SQLite":        ["sqlite", "sqlite3"],
    "MongoDB":       ["mongodb", "mongo"],
    "Redis":         ["redis"],
    "Elasticsearch": ["elasticsearch", "elastic", "opensearch"],
    "ClickHouse":    ["clickhouse"],
    "SQL":           ["sql", "pl/sql", "t-sql"],
    "NoSQL":         ["nosql", "no-sql"],

    # ── DevOps / инфраструктура ────────────────────────────────────────────
    "Docker":        ["docker", "docker-compose", "docker compose", "докер"],
    "Kubernetes":    ["kubernetes", "k8s", "кубернетес"],
    "CI/CD":         ["ci/cd", "cicd", "gitlab ci", "github actions", "jenkins", "teamcity", "circleci"],
    "Nginx":         ["nginx", "нджинкс"],
    "Linux":         ["linux", "ubuntu", "debian", "centos", "rhel", "bash", "shell scripting"],
    "Git":           ["git", "github", "gitlab", "bitbucket"],
    "Terraform":     ["terraform"],
    "Ansible":       ["ansible"],
    "RabbitMQ":      ["rabbitmq", "rabbit mq"],
    "Kafka":         ["kafka", "apache kafka"],
    "gRPC":          ["grpc", "grpc api"],

    # ── REST / API ─────────────────────────────────────────────────────────
    "REST API":      ["rest api", "restful api", "restful", "rest", "http api"],
    "GraphQL":       ["graphql", "graph ql"],
    "WebSocket":     ["websocket", "websockets", "ws"],
    "OpenAPI":       ["openapi", "swagger", "open api"],

    # ── ML / Data Science ──────────────────────────────────────────────────
    "Pandas":        ["pandas"],
    "NumPy":         ["numpy"],
    "scikit-learn":  ["scikit-learn", "sklearn", "scikit learn"],
    "PyTorch":       ["pytorch", "torch"],
    "TensorFlow":    ["tensorflow", "tf", "keras"],
    "NLP":           ["nlp", "natural language processing", "обработка естественного языка",
                      "обработка текста", "text processing"],
    "Computer Vision": ["computer vision", "cv", "opencv", "компьютерное зрение"],
    "Hugging Face":  ["hugging face", "huggingface", "transformers", "bert", "gpt"],
    "LLM":           ["llm", "large language model", "langchain", "llama", "openai api"],
    "XGBoost":       ["xgboost", "xgb", "lightgbm", "catboost"],
    "MLflow":        ["mlflow", "ml flow"],
    "Airflow":       ["airflow", "apache airflow"],

    # ── Frontend ───────────────────────────────────────────────────────────
    "React":         ["react", "react.js", "reactjs"],
    "Vue":           ["vue", "vue.js", "vuejs", "vue 3"],
    "Angular":       ["angular", "angularjs", "angular.js"],
    "TypeScript":    ["typescript", "ts"],
    "JavaScript":    ["javascript", "js", "es6", "es2015", "ecmascript"],
    "HTML":          ["html", "html5"],
    "CSS":           ["css", "css3", "scss", "sass", "less"],
    "Next.js":       ["next.js", "nextjs", "next js"],
    "Node.js":       ["node.js", "nodejs", "node js"],

    # ── Базовые навыки ─────────────────────────────────────────────────────
    "OOP":           ["oop", "оop", "объектно-ориентированное программирование",
                      "объектно ориентированное программирование", "ооп"],
    "Микросервисы":  ["microservices", "микросервис", "микросервисная архитектура",
                      "микросервисы", "service-oriented"],
    "Алгоритмы":     ["алгоритмы", "структуры данных", "algorithms", "data structures"],
    "Agile":         ["agile", "scrum", "kanban", "спринт"],
    "SOLID":         ["solid", "solid принципы", "design patterns", "паттерны проектирования"],
}
