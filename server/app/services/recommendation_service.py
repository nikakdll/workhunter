from collections import Counter


class RecommendationService:
    @staticmethod
    def get_missing_skills_recommendations(
        ranked_vacancies: list[dict], top_n: int = 5
    ) -> list[dict]:
        top_vacancies = ranked_vacancies[:top_n]
        missing_skills_counter = Counter()
        skill_weights = Counter()

        for vacancy in top_vacancies:
            relevance = float(vacancy.get("relevance", 0.0))
            for skill in vacancy.get("missing_skills", []):
                missing_skills_counter[skill] += 1
                skill_weights[skill] += relevance

        recommendations = []
        total = len(top_vacancies) if top_vacancies else 1

        for skill, count in missing_skills_counter.most_common():
            avg_relevance = skill_weights[skill] / count if count else 0.0
            recommendations.append(
                {
                    "skill": skill,
                    "count": count,
                    "importance": round((count / total) * 100, 2),
                    "avg_relevance": round(avg_relevance, 2),
                }
            )

        return recommendations