"""
Learning-to-Rank: обучение весов гибридной формулы ранжирования.

Вместо захардкоженных весов (0.55/0.30/0.10/0.05) обучаем
логистическую регрессию на фичах (semantic, skill_overlap, position_match, level_match)
с целевой переменной — бинарная/graded релевантность из размеченного датасета.

Запуск:
    cd server
    python -m app.ml.training.train_ranker
"""

from __future__ import annotations

import json
import random
from pathlib import Path

import numpy as np

DATA_DIR = Path(__file__).resolve().parents[4] / "data" / "evaluation"
MODEL_DIR = Path(__file__).resolve().parents[3] / "models"
SEED = 42


def _compute_features(resume: dict, vacancy: dict) -> dict:
    """Вычисляет фичи для пары резюме-вакансия."""
    from app.ml.resume_analyzer import ResumeAnalyzer
    from app.services.matching_service import MatchingService
    from app.services.embedding_service import EmbeddingService

    resume_text = resume["text"]
    resume_skills = set(ResumeAnalyzer.extract_skills(resume_text))
    resume_positions = ResumeAnalyzer.extract_positions(resume_text)

    vac_skills = set(vacancy.get("key_skills", []))
    vac_title = vacancy.get("title", "")
    vac_desc = vacancy.get("description", "")
    vac_text = f"{vac_title}. {vac_desc}"

    # Semantic similarity
    sims = EmbeddingService.cosine_similarities(resume_text[:2000], [vac_text[:2000]])
    semantic = sims[0] if sims else 0.0

    # Skill overlap
    if vac_skills:
        matched = resume_skills & vac_skills
        skill_score = len(matched) / len(vac_skills)
    else:
        skill_score = 0.0

    # Position match
    position_score = MatchingService._position_score(
        vac_title, set(resume_positions)
    )

    # Level match
    exp = ResumeAnalyzer.extract_experience_years(resume_text)
    resume_level = ResumeAnalyzer.detect_level(exp)
    vac_level = vacancy.get("experience", "")
    normalized_resume = MatchingService._normalize_level(resume_level)
    normalized_vac = MatchingService._normalize_level(vac_level)
    level_score = 1.0 if normalized_resume == normalized_vac else 0.0

    # Category match (meta-feature)
    cat_match = 1.0 if resume.get("category") == vacancy.get("category") else 0.0

    return {
        "semantic": semantic,
        "skill_overlap": skill_score,
        "position_match": position_score,
        "level_match": level_score,
        "category_match": cat_match,
    }


def train():
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    from sklearn.model_selection import cross_val_score
    from sklearn.metrics import classification_report
    import pickle

    print("=" * 60)
    print("  Learning-to-Rank: Training Hybrid Weights")
    print("=" * 60)

    # 1. Загрузка данных
    print("\n[1/4] Загрузка датасета...")
    with open(DATA_DIR / "relevance_labels.json", "r", encoding="utf-8") as f:
        labels = json.load(f)
    with open(DATA_DIR / "test_resumes_meta.json", "r", encoding="utf-8") as f:
        resumes = json.load(f)
    with open(DATA_DIR / "vacancies_pool.json", "r", encoding="utf-8") as f:
        vacancies = json.load(f)

    resume_by_id = {r["id"]: r for r in resumes}
    vac_by_id = {v["id"]: v for v in vacancies}

    # 2. Вычисляем фичи для подмножества пар (все пары — слишком долго)
    print("\n[2/4] Вычисление feature vectors...")

    # Берём все positive + sample negative
    positive_labels = [l for l in labels if l["relevance"] >= 1]
    negative_labels = [l for l in labels if l["relevance"] == 0]
    random.seed(SEED)
    neg_sample = random.sample(negative_labels, min(len(positive_labels) * 2, len(negative_labels)))
    selected = positive_labels + neg_sample
    random.shuffle(selected)

    X_list: list[list[float]] = []
    y_list: list[int] = []
    computed = 0

    for item in selected:
        resume = resume_by_id.get(item["resume_id"])
        vac = vac_by_id.get(item["vacancy_id"])
        if not resume or not vac:
            continue

        feats = _compute_features(resume, vac)
        X_list.append([
            feats["semantic"],
            feats["skill_overlap"],
            feats["position_match"],
            feats["level_match"],
        ])
        y_list.append(1 if item["relevance"] >= 1 else 0)
        computed += 1
        if computed % 50 == 0:
            print(f"  Обработано {computed}/{len(selected)} пар...")

    X = np.array(X_list)
    y = np.array(y_list)
    print(f"  Всего пар: {len(X)} (positive: {sum(y)}, negative: {len(y) - sum(y)})")

    # 3. Обучение
    print("\n[3/4] Обучение LogisticRegression...")
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    model = LogisticRegression(
        C=1.0,
        max_iter=1000,
        random_state=SEED,
        class_weight="balanced",
    )

    # Cross-validation
    cv_scores = cross_val_score(model, X_scaled, y, cv=5, scoring="f1")
    print(f"  Cross-validation F1: {cv_scores.mean():.4f} (+/- {cv_scores.std():.4f})")

    # Финальное обучение на всех данных
    model.fit(X_scaled, y)

    # Извлекаем веса
    raw_weights = model.coef_[0]
    abs_weights = np.abs(raw_weights)
    normalized_weights = abs_weights / abs_weights.sum()

    feature_names = ["semantic", "skill_overlap", "position_match", "level_match"]
    print("\n  Обученные веса (нормализованные):")
    for name, w_raw, w_norm in zip(feature_names, raw_weights, normalized_weights):
        print(f"    {name:20s}: raw={w_raw:+.4f}  normalized={w_norm:.4f}")

    print(f"\n  Сравнение с захардкоженными:")
    hardcoded = [0.55, 0.30, 0.10, 0.05]
    for name, hc, learned in zip(feature_names, hardcoded, normalized_weights):
        delta = learned - hc
        print(f"    {name:20s}: hardcoded={hc:.2f}  learned={learned:.4f}  delta={delta:+.4f}")

    # 4. Сохранение
    print("\n[4/4] Сохранение модели и весов...")

    weights_dict = {
        "feature_names": feature_names,
        "raw_weights": raw_weights.tolist(),
        "normalized_weights": normalized_weights.tolist(),
        "intercept": float(model.intercept_[0]),
        "cv_f1_mean": round(float(cv_scores.mean()), 4),
        "cv_f1_std": round(float(cv_scores.std()), 4),
        "hardcoded_weights": hardcoded,
        "n_train_samples": len(X),
        "n_positive": int(sum(y)),
        "n_negative": int(len(y) - sum(y)),
    }

    weights_path = MODEL_DIR / "ranker_weights.json"
    with open(weights_path, "w", encoding="utf-8") as f:
        json.dump(weights_dict, f, ensure_ascii=False, indent=2)
    print(f"  Веса: {weights_path}")

    # Сохраняем sklearn модель для потенциального использования
    model_path = MODEL_DIR / "ranker_model.pkl"
    with open(model_path, "wb") as f:
        pickle.dump({"model": model, "scaler": scaler}, f)
    print(f"  Модель: {model_path}")

    # Classification report
    y_pred = model.predict(X_scaled)
    print(f"\n  Classification Report:")
    print(classification_report(y, y_pred, target_names=["irrelevant", "relevant"]))

    print("=" * 60)
    print("  Learning-to-Rank завершён!")
    print("=" * 60)


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
    train()
