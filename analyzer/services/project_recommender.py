from typing import List, Dict

from analyzer.models import RecommendedProject
from analyzer.models import Analysis, SkillGap
from jobs.models import Skill

PRIORITY_WEIGHTS = {
    'critical': 4,
    'high': 3,
    'medium': 2,
    'low': 1,
}

def _get_latest_analysis(profile, target_role):
    """Return the most recent Analysis for a given profile/role."""
    return Analysis.objects.filter(student=profile, target_role=target_role).order_by('-created_at').first()

def recommend_projects(profile, target_role, limit: int = 5) -> List[Dict]:
    """Return a deterministic list of recommended projects.

    Each dict includes:
        - project: RecommendedProject instance
        - relevance_score: int (sum of priority weights for gaps the project covers)
        - critical_high_count: int (how many covered gaps are critical or high priority)
        - covered_skills: set of Skill IDs the project addresses
        - explanation: human‑readable description of why the project is suggested
    """
    analysis = _get_latest_analysis(profile, target_role)
    if not analysis:
        return []

    # Unmet gaps: missing or needs improvement
    gaps_qs = SkillGap.objects.filter(
        analysis=analysis,
        status__in=[SkillGap.Status.MISSING, SkillGap.Status.NEEDS_IMPROVEMENT]
    ).select_related('skill')
    if not gaps_qs:
        return []

    # Map skill ID -> weight and priority string
    skill_weights = {gap.skill.id: PRIORITY_WEIGHTS.get(gap.priority, 0) for gap in gaps_qs}
    skill_priorities = {gap.skill.id: gap.priority for gap in gaps_qs}
    skill_names = {skill.id: skill.name for skill in Skill.objects.filter(id__in=skill_weights.keys())}

    projects = RecommendedProject.objects.filter(is_active=True).prefetch_related('skills')
    recommendations = []
    for project in projects:
        project_skill_ids = set(project.skills.values_list('id', flat=True))
        intersect = project_skill_ids.intersection(skill_weights.keys())
        relevance = sum(skill_weights[sid] for sid in intersect) if intersect else 0
        critical_high = sum(1 for sid in intersect if skill_priorities[sid] in ('critical', 'high'))
        if intersect:
            covered_names = [skill_names[sid] for sid in intersect]
            explanation = f"Addresses gaps in: {', '.join(covered_names)}."
        else:
            explanation = "Does not directly address any current skill gaps."
        recommendations.append({
            'project': project,
            'relevance_score': relevance,
            'critical_high_count': critical_high,
            'covered_skills': intersect,
            'explanation': explanation,
        })

    # Deterministic sorting: score desc, critical/high count desc, difficulty (alphabetical), title asc
    recommendations.sort(
        key=lambda r: (
            -r['relevance_score'],
            -r['critical_high_count'],
            r['project'].difficulty,
            r['project'].title.lower()
        )
    )
    return recommendations[:limit]
