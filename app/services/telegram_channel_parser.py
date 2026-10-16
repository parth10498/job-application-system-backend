import re
import logging
from datetime import datetime
from typing import Dict, Any, Optional, List
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from app.models.models import User, CV, Job, Application, TelegramAccount
from app.schemas.schemas import ParsedCVData
from app.services.dedupe import job_hash
from app.services.matcher import evaluate_job_match
from app.services.cover_letter import generate_cover_letter
from app.services.telegram import send_telegram_message
from app.services.llm import ask_structured

logger = logging.getLogger(__name__)

class ExtractedTelegramJob(BaseModel):
    is_job_posting: bool = Field(True, description="True if text represents a job vacancy or hiring announcement")
    company: str = Field("IT Company", description="Name of hiring company, or 'IT - Helping Hands@Surat' if unstated")
    title: str = Field("Software Engineer", description="Job title / role name")
    location: str = Field("Surat, Gujarat", description="Job location or Remote")
    apply_url: Optional[str] = Field(None, description="Direct URL, Google Form, or apply link if present")
    contact_email: Optional[str] = Field(None, description="HR or apply email if present")
    contact_phone: Optional[str] = Field(None, description="WhatsApp or contact phone number if present")
    tech_stack: List[str] = Field(default_factory=list, description="List of technologies, frameworks, languages")
    description_summary: str = Field("", description="Cleaned 2-3 sentence summary of requirements")

def heuristic_extract_telegram_job(text: str, channel_title: Optional[str] = None) -> ExtractedTelegramJob:
    """Fast regex and keyword fallback extractor for Telegram channel postings."""
    channel_name = channel_title or "IT - Helping Hands@Surat"
    
    # 1. Extract email
    email_match = re.search(r'[\w\.-]+@[\w\.-]+\.\w+', text)
    contact_email = email_match.group(0) if email_match else None

    # 2. Extract phone / WhatsApp
    phone_match = re.search(r'(?:\+91[\-\s]?)?[6-9]\d{9}', text)
    contact_phone = phone_match.group(0) if phone_match else None

    # 3. Extract URLs
    url_match = re.search(r'https?://[^\s]+', text)
    apply_url = url_match.group(0) if url_match else None

    # 4. Extract common titles
    title = "Software Engineer"
    title_patterns = [
        r'(?:hiring|urgent requirement for|opening for|looking for)\s+([A-Za-z0-9\s\+\#\.\/]+(?:Developer|Engineer|Designer|Tester|Lead|Architect|Specialist|Manager))',
        r'([A-Za-z0-9\s\+\#\.\/]+(?:Developer|Engineer|Designer|Tester))\s+(?:required|needed|vacancy)'
    ]
    for p in title_patterns:
        m = re.search(p, text, re.IGNORECASE)
        if m:
            title = m.group(1).strip()
            break

    # If title not matched via regex, look for role keywords
    if title == "Software Engineer":
        for role_kw in ["Laravel Developer", "PHP Developer", "Python Developer", "React Developer", "Full Stack Developer", "Flutter Developer", "Node.js Developer", "Android Developer", "QA Tester", "UI/UX Designer"]:
            if role_kw.lower() in text.lower():
                title = role_kw
                break

    # 5. Extract location (favoring Surat / Gujarat if present)
    location = "Surat, Gujarat" if ("surat" in text.lower() or "gujarat" in text.lower()) else ("Remote" if "remote" in text.lower() else "India")

    # 6. Extract tech keywords
    common_techs = ["PHP", "Laravel", "Python", "React", "Vue", "Node.js", "MySQL", "PostgreSQL", "Flutter", "Django", "FastAPI", "AWS", "Docker", "Git", "JavaScript", "TypeScript"]
    tech_stack = [tech for tech in common_techs if tech.lower() in text.lower()]

    return ExtractedTelegramJob(
        is_job_posting=True,
        company=channel_name,
        title=title,
        location=location,
        apply_url=apply_url,
        contact_email=contact_email,
        contact_phone=contact_phone,
        tech_stack=tech_stack,
        description_summary=text[:350].strip()
    )

def is_job_related(text: str) -> bool:
    """Detects whether an incoming text message looks like a job vacancy post."""
    text_lower = text.lower()
    keywords = [
        "hiring", "vacancy", "opening", "openings", "requirement", "recruitment",
        "developer", "engineer", "experience", "exp:", "exp -", "ctc", "salary",
        "apply", "resume", "cv", "job", "urgent", "surat", "ahmedabad", "laravel",
        "php", "python", "react", "fullstack", "backend", "frontend", "intern",
        "location", "skills", "send cv", "share cv", "mail id", "hr@", "contact:"
    ]
    matches = sum(1 for kw in keywords if kw in text_lower)
    return matches >= 2

async def process_telegram_job_post(
    text: str,
    sender_chat_id: int,
    db: Session,
    channel_title: Optional[str] = "IT - Helping Hands@Surat",
    forwarded_from: Optional[str] = None
) -> Optional[Dict[str, Any]]:
    """
    Parses a job post from a Telegram channel or forward, evaluates fit against
    the user's CV, logs to the database, and sends an interactive triage card.
    """
    if not is_job_related(text):
        return None

    # Find the linked user
    account = db.query(TelegramAccount).filter(TelegramAccount.chat_id == sender_chat_id).first()
    if not account:
        return None

    user = account.user
    if not user:
        return None

    # Fetch candidate's active CV
    cv_record = db.query(CV).filter(CV.user_id == user.id).order_by(CV.created_at.desc()).first()
    if not cv_record:
        await send_telegram_message(
            sender_chat_id,
            "⚠️ <b>Job post detected</b>, but you haven't uploaded a CV yet. Please upload your resume in the dashboard first!"
        )
        return None

    parsed_cv = ParsedCVData.model_validate(cv_record.parsed_json)
    cv_embedding = cv_record.embedding or []

    # 1. Structure extraction with LLM (with heuristic fallback)
    channel_display = forwarded_from or channel_title or "IT - Helping Hands@Surat"
    prompt = f"""You are an intelligent recruitment parser.
Analyze this Telegram job post from channel '{channel_display}' and extract the structured job attributes.

POST TEXT:
\"\"\"{text[:2000]}\"\"\"
"""
    extracted = ask_structured(prompt, ExtractedTelegramJob)
    if not extracted or not extracted.is_job_posting:
        extracted = heuristic_extract_telegram_job(text, channel_display)

    # 2. Deduplication check
    h = job_hash(extracted.company, extracted.title, extracted.location)
    existing_job = db.query(Job).filter(Job.job_hash == h).first()
    if not existing_job:
        existing_job = Job(
            source=f"Telegram: {channel_display}",
            external_id=f"tg_{sender_chat_id}_{int(datetime.utcnow().timestamp())}",
            url=extracted.apply_url or f"https://t.me/jobvacanciessurat",
            company=extracted.company or channel_display,
            title=extracted.title,
            location=extracted.location or "Surat, Gujarat",
            description=text,
            job_hash=h
        )
        db.add(existing_job)
        db.flush()

    # 3. Evaluate Match Score against CV
    job_dict = {
        "title": existing_job.title,
        "company": existing_job.company,
        "location": existing_job.location,
        "description": existing_job.description,
        "embedding": []
    }
    _, score, reasoning = evaluate_job_match(parsed_cv, cv_embedding, job_dict)

    # 4. Generate Fact-Grounded Cover Letter
    cover_letter = generate_cover_letter(parsed_cv, existing_job.company, existing_job.title, existing_job.description)

    # 5. Check if application record already exists
    app_rec = db.query(Application).filter(Application.user_id == user.id, Application.job_hash == h).first()
    if not app_rec:
        app_rec = Application(
            user_id=user.id,
            job_id=existing_job.id,
            job_hash=h,
            route="MANUAL",
            status="notified",
            score=score,
            cover_letter=cover_letter,
            error=reasoning
        )
        db.add(app_rec)
        db.commit()
        db.refresh(app_rec)
    else:
        app_rec.score = score
        app_rec.cover_letter = cover_letter
        db.commit()

    # 6. Build Interactive Telegram Card
    score_badge = "🔥 Exceptional Match" if score >= 80 else ("⚡ High Match" if score >= 65 else ("🎯 Moderate Fit" if score >= 50 else "⚠️ Low Match"))
    
    # Ensure button URL is strictly a valid http/https URL for Telegram API
    if extracted.apply_url and (extracted.apply_url.startswith("http://") or extracted.apply_url.startswith("https://")):
        button_url = extracted.apply_url
    elif extracted.contact_phone:
        clean_num = re.sub(r'\D', '', extracted.contact_phone)[-10:]
        button_url = f"https://api.whatsapp.com/send?phone=91{clean_num}&text=Hello%2C%20I%20am%20applying%20for%20the%20{extracted.title}%20role"
    else:
        button_url = "https://t.me/jobvacanciessurat"

    contact_info_lines = []
    if extracted.contact_email:
        contact_info_lines.append(f"📧 <b>Apply Email:</b> <code>{extracted.contact_email}</code>")
    if extracted.contact_phone:
        contact_info_lines.append(f"📞 <b>Phone / WhatsApp:</b> <code>{extracted.contact_phone}</code>")
    contact_block = "\n".join(contact_info_lines) + "\n\n" if contact_info_lines else ""

    msg_text = (
        f"📬 <b>TELEGRAM VACANCY DETECTED</b>\n"
        f"From: <b>{channel_display}</b>\n\n"
        f"🎯 <b>Match Score:</b> <b>{score}%</b> ({score_badge})\n"
        f"🏢 <b>Company:</b> {existing_job.company}\n"
        f"💼 <b>Role:</b> {existing_job.title}\n"
        f"📍 <b>Location:</b> {existing_job.location}\n"
        f"🆔 <b>Application ID:</b> #{app_rec.id}\n\n"
        f"{contact_block}"
        f"💡 <b>Reasoning:</b> {reasoning}\n\n"
        f"📄 <b>Tailored Cover Letter:</b> Ready in your dashboard!"
    )

    reply_markup = {
        "inline_keyboard": [
            [
                {"text": "🔗 Open Channel / Apply", "url": button_url},
                {"text": "✅ Mark Applied", "callback_data": f"apply_{app_rec.id}"}
            ],
            [
                {"text": "⏭️ Skip", "callback_data": f"skip_{app_rec.id}"}
            ]
        ]
    }

    await send_telegram_message(
        chat_id=sender_chat_id,
        text=msg_text,
        reply_markup=reply_markup,
        db=db,
        user_id=user.id
    )

    logger.info(f"Telegram vacancy #{app_rec.id} ({existing_job.title}) processed with score {score}% for user {user.id}")
    return {"status": "processed", "app_id": app_rec.id, "score": score}
