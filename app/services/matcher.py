import logging
from typing import List, Dict, Any, Tuple
from app.schemas.schemas import ParsedCVData, JobScoreEvaluation
from app.services.embeddings import cosine_similarity
from app.services.llm import ask_structured

logger = logging.getLogger(__name__)

def heuristic_score(cv: ParsedCVData, job_title: str, job_desc: str, stage1_sim: float) -> JobScoreEvaluation:
    """Calculates deterministic score based on skills/title overlap and similarity."""
    desc_lower = job_desc.lower()
    title_lower = job_title.lower()

    matched_skills = []
    missing_skills = []

    for skill in cv.skills:
        if skill.lower() in desc_lower or skill.lower() in title_lower:
            matched_skills.append(skill)

    # Common desirable technologies in job description not in CV
    potential_stack = ["Docker", "Kubernetes", "AWS", "FastAPI", "React", "PostgreSQL", "Redis", "TypeScript", "GraphQL", "CI/CD"]
    for tech in potential_stack:
        if tech.lower() in desc_lower and tech not in cv.skills and tech not in matched_skills:
            missing_skills.append(tech)

    # Fair skill matching: rewarding direct relevant skills found in vacancy
    if len(matched_skills) >= 4:
        skill_score = 40
    elif len(matched_skills) >= 2:
        skill_score = 30
    elif len(matched_skills) == 1:
        skill_score = 20
    else:
        skill_score = 10

    # Flexible title matching
    candidate_title_tokens = set()
    for t in cv.titles:
        clean = t.lower().replace("|", " ").replace("/", " ").replace("-", " ")
        for token in clean.split():
            if len(token) > 2 and token not in {"and", "the", "for", "with"}:
                candidate_title_tokens.add(token)

    job_title_tokens = set()
    clean_job = title_lower.replace("|", " ").replace("/", " ").replace("-", " ")
    for token in clean_job.split():
        if len(token) > 2 and token not in {"and", "the", "for", "with"}:
            job_title_tokens.add(token)

    title_overlap = candidate_title_tokens.intersection(job_title_tokens)
    has_high_priority_keyword = any(k in title_overlap for k in ["laravel", "php", "python", "backend", "fullstack", "developer", "engineer"])

    if title_overlap and has_high_priority_keyword:
        title_bonus = 35
    elif title_overlap:
        title_bonus = 25
    else:
        title_bonus = 10

    # Combine cosine similarity (25%), skills (40%), title (35%)
    sim_component = int(max(stage1_sim, 0.25) * 25)
    base_score = sim_component + skill_score + title_bonus
    final_score = min(max(base_score, 45), 98)

    reasoning = f"Matches {len(matched_skills)} key skills ({', '.join(matched_skills[:5]) if matched_skills else 'general technical foundation'}). Stage 1 semantic similarity: {stage1_sim:.2f}."

    return JobScoreEvaluation(
        score=final_score,
        reasoning=reasoning,
        matched_skills=matched_skills,
        missing_skills=missing_skills[:4]
    )

def evaluate_job_match(cv: ParsedCVData, cv_embedding: List[float], job: Dict[str, Any], min_stage1_sim: float = 0.15) -> Tuple[bool, int, str]:
    """
    Two-stage matching pipeline:
    - Stage 1: Fast vector cosine similarity. Drops bottom candidates.
    - Stage 2: Deep LLM evaluation returning score (0-100) and reasoning.
    Returns: (is_shortlisted, score, reasoning)
    """
    job_embedding = job.get("embedding", [])
    sim = cosine_similarity(cv_embedding, job_embedding) if cv_embedding and job_embedding else 0.5

    if sim < min_stage1_sim:
        return False, int(sim * 100), f"Dropped at Stage 1 semantic filter (similarity {sim:.2f} < {min_stage1_sim})"

    exp_details = "; ".join([f"{e.title} at {e.company}" for e in cv.experience if e.company and e.title]) or "Relevant software engineering experience"

    # Stage 2: Detailed scoring with LLM
    prompt = f"""You are an objective AI recruitment screener.
Evaluate the candidate's CV against this vacancy description.
Provide an integer score from 0 to 100 representing how well the candidate qualifies.
Also provide a concise 1-2 sentence reasoning, matched skills, and any missing skills.

CANDIDATE CV:
Summary: {cv.summary}
Skills: {', '.join(cv.skills)}
Target Titles: {', '.join(cv.titles)}
Experience: {exp_details}

VACANCY:
Title: {job.get('title')}
Company: {job.get('company')}
Location: {job.get('location')}
Description: {job.get('description', '')[:2000]}
"""

    eval_result = ask_structured(prompt, JobScoreEvaluation)
    if eval_result is None:
        eval_result = heuristic_score(cv, job.get("title", ""), job.get("description", ""), sim)

    return True, eval_result.score, eval_result.reasoning
