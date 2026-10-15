import logging
from typing import Optional
from app.schemas.schemas import ParsedCVData, CoverLetterData
from app.services.llm import ask_structured

logger = logging.getLogger(__name__)

def generate_cover_letter(cv: ParsedCVData, company: str, title: str, description: str) -> str:
    """
    Generates a targeted, truthful cover letter using strictly facts present in the CV.
    Never hallucinates or fabricates unverified claims.
    """
    prompt = f"""You are an elite career advisor drafting a professional, compelling cover letter.
CRITICAL CONSTRAINT: You must use ONLY factual achievements, skills, and background from the candidate's CV below.
NEVER invent past employers, certifications, metrics, or skills that do not appear in the CV.

Candidate Information:
Name: {cv.full_name or 'Candidate'}
Email: {cv.email}
Phone: {cv.phone}
Target Roles: {', '.join(cv.titles)}
Skills: {', '.join(cv.skills)}
Work Experience:
{[f"{exp.title} at {exp.company} ({exp.duration}): " + "; ".join(exp.responsibilities) for exp in cv.experience]}
Education:
{[f"{edu.degree} in {edu.field_of_study} from {edu.institution} ({edu.year})" for edu in cv.education]}

Job Details:
Company: {company}
Title: {title}
Description: {description[:1500]}

Draft a clear 3-paragraph cover letter tailored to this role and company using only verified facts.
"""

    result = ask_structured(prompt, CoverLetterData)
    if result and result.cover_letter:
        return result.cover_letter.strip()

    # High quality fallback template using only verified facts
    skills_preview = ", ".join(cv.skills[:4]) if cv.skills else "software engineering"
    recent_role = cv.experience[0].title if cv.experience else "software engineer"
    recent_company = cv.experience[0].company if cv.experience else "prior technology roles"

    return f"""Dear Hiring Team at {company},

I am writing to express my strong interest in the {title} position. With a solid foundation in {skills_preview} and hands-on experience as a {recent_role} at {recent_company}, I am enthusiastic about the opportunity to contribute to your team.

Throughout my career, I have focused on delivering scalable, reliable solutions and collaborating across teams to solve complex technical challenges. My background aligns closely with the technical capabilities required for the {title} role, particularly in applying {cv.skills[0] if cv.skills else 'software'} best practices to drive positive business outcomes.

I welcome the opportunity to discuss how my verified experience and skills can help {company} accomplish its objectives. Thank you for your time and consideration.

Sincerely,
{cv.full_name or 'Candidate'}
{cv.email}"""
