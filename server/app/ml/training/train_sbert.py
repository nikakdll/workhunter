"""
Fine-tuning SBERT для задачи resume-vacancy matching.

Дообучаем paraphrase-multilingual-MiniLM-L12-v2 на парах (резюме, вакансия)
с contrastive loss, чтобы модель лучше понимала семантическую связь
между текстом резюме и описанием вакансии.

Запуск:
    cd server
    python -m app.ml.training.train_sbert
"""

from __future__ import annotations

import json
import math
import random
from pathlib import Path

BASE_MODEL = "paraphrase-multilingual-MiniLM-L12-v2"
DATA_DIR = Path(__file__).resolve().parents[4] / "data" / "evaluation"
MODEL_DIR = Path(__file__).resolve().parents[3] / "models" / "sbert_finetuned"

EPOCHS = 4
BATCH_SIZE = 16
WARMUP_RATIO = 0.1
LR = 2e-5
EVAL_SPLIT = 0.15
SEED = 42


def load_training_data() -> list[dict]:
    path = DATA_DIR / "sbert_training_pairs.json"
    if not path.exists():
        raise FileNotFoundError(
            f"Training data not found: {path}\n"
            "Run: python -m app.ml.training.collect_dataset first."
        )
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def train():
    from sentence_transformers import (
        SentenceTransformer,
        InputExample,
        losses,
        evaluation,
    )
    from torch.utils.data import DataLoader

    print("=" * 60)
    print("  SBERT Fine-Tuning: Resume-Vacancy Matching")
    print("=" * 60)

    # 1. Загрузка данных
    print("\n[1/5] Загрузка training pairs...")
    pairs = load_training_data()
    random.seed(SEED)
    random.shuffle(pairs)

    split_idx = int(len(pairs) * (1 - EVAL_SPLIT))
    train_pairs = pairs[:split_idx]
    eval_pairs = pairs[split_idx:]
    print(f"  Train: {len(train_pairs)}, Eval: {len(eval_pairs)}")

    # 2. Формируем InputExample
    print("\n[2/5] Подготовка примеров...")
    train_examples = [
        InputExample(
            texts=[p["resume_text"], p["vacancy_text"]],
            label=float(p["label"]),
        )
        for p in train_pairs
    ]

    eval_sentences1 = [p["resume_text"] for p in eval_pairs]
    eval_sentences2 = [p["vacancy_text"] for p in eval_pairs]
    eval_labels = [float(p["label"]) for p in eval_pairs]

    # 3. Загрузка базовой модели
    print(f"\n[3/5] Загрузка базовой модели: {BASE_MODEL}")
    model = SentenceTransformer(BASE_MODEL)

    # 4. Обучение
    print(f"\n[4/5] Обучение ({EPOCHS} эпох, batch_size={BATCH_SIZE}, lr={LR})")

    train_dataloader = DataLoader(train_examples, shuffle=True, batch_size=BATCH_SIZE)
    warmup_steps = math.ceil(len(train_dataloader) * EPOCHS * WARMUP_RATIO)

    train_loss = losses.CosineSimilarityLoss(model=model)

    evaluator = evaluation.EmbeddingSimilarityEvaluator(
        eval_sentences1,
        eval_sentences2,
        eval_labels,
        name="resume_vacancy_eval",
        show_progress_bar=False,
    )

    MODEL_DIR.mkdir(parents=True, exist_ok=True)

    model.fit(
        train_objectives=[(train_dataloader, train_loss)],
        evaluator=evaluator,
        epochs=EPOCHS,
        warmup_steps=warmup_steps,
        optimizer_params={"lr": LR},
        output_path=str(MODEL_DIR),
        evaluation_steps=max(1, len(train_dataloader) // 2),
        save_best_model=True,
        show_progress_bar=True,
    )

    # 5. Оценка
    print("\n[5/5] Финальная оценка на eval-сете...")
    finetuned_model = SentenceTransformer(str(MODEL_DIR))
    eval_result = evaluator(finetuned_model)
    # evaluator may return a dict (newer versions) or float
    if isinstance(eval_result, dict):
        eval_score = eval_result.get(
            "eval_resume_vacancy_eval_spearman_cosine",
            eval_result.get("spearman_cosine", list(eval_result.values())[0]),
        )
        eval_score = float(eval_score)
    else:
        eval_score = float(eval_result)
    print(f"  Cosine similarity correlation (eval): {eval_score:.4f}")

    # Сравнение с базовой моделью
    print("\n  Сравнение с базовой моделью...")
    base_model = SentenceTransformer(BASE_MODEL)
    base_result = evaluator(base_model)
    if isinstance(base_result, dict):
        base_score = base_result.get(
            "eval_resume_vacancy_eval_spearman_cosine",
            base_result.get("spearman_cosine", list(base_result.values())[0]),
        )
        base_score = float(base_score)
    else:
        base_score = float(base_result)
    print(f"  Base model eval score:      {base_score:.4f}")
    print(f"  Fine-tuned model eval score: {eval_score:.4f}")
    delta = eval_score - base_score
    print(f"  Improvement: {delta:+.4f} ({delta / max(abs(base_score), 1e-9) * 100:+.1f}%)")

    # Сохраняем метрики
    metrics = {
        "base_model": BASE_MODEL,
        "epochs": EPOCHS,
        "batch_size": BATCH_SIZE,
        "lr": LR,
        "train_size": len(train_pairs),
        "eval_size": len(eval_pairs),
        "base_eval_score": round(base_score, 4),
        "finetuned_eval_score": round(eval_score, 4),
        "improvement": round(delta, 4),
    }
    metrics_path = MODEL_DIR / "training_metrics.json"
    with open(metrics_path, "w", encoding="utf-8") as f:
        json.dump(metrics, f, ensure_ascii=False, indent=2)
    print(f"\n  Метрики сохранены: {metrics_path}")
    print(f"  Модель сохранена: {MODEL_DIR}")

    print("\n" + "=" * 60)
    print("  Fine-tuning завершён!")
    print("=" * 60)


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
    train()
