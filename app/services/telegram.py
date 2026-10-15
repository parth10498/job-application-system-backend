import secrets
import logging
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
import httpx
from sqlalchemy.orm import Session
from app.config import settings
from app.models.models import TelegramAccount, Application, User

logger = logging.getLogger(__name__)

def generate_link_code(db: Session, user_id: int) -> str:
    """Generates a secure 8-character single-use link code valid for 10 minutes."""
    code = f"LINK{secrets.token_hex(4).upper()}"
    expires_at = datetime.utcnow() + timedelta(minutes=10)

    account = db.query(TelegramAccount).filter(TelegramAccount.user_id == user_id).first()
    if not account:
        account = TelegramAccount(
            user_id=user_id,
            link_code=code,
            link_code_expires_at=expires_at,
            is_active=False
        )
        db.add(account)
    else:
        account.link_code = code
        account.link_code_expires_at = expires_at
    db.commit()
    return code

async def send_telegram_message(chat_id: int, text: str, reply_markup: Optional[Dict[str, Any]] = None, db: Optional[Session] = None, user_id: Optional[int] = None) -> bool:
    """Sends a message via Telegram Bot API with error / 403 deactivation handling."""
    token = settings.TELEGRAM_BOT_TOKEN
    if not token:
        logger.info(f"[Mock Telegram -> Chat {chat_id}]: {text}")
        return True

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": False
    }
    if reply_markup:
        payload["reply_markup"] = reply_markup

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(url, json=payload)
            if resp.status_code == 200:
                return True
            elif resp.status_code == 403:
                # User blocked or stopped the bot
                logger.warning(f"Telegram user blocked the bot for chat_id {chat_id}")
                if db and user_id:
                    account = db.query(TelegramAccount).filter(TelegramAccount.user_id == user_id).first()
                    if account:
                        account.is_active = False
                        db.commit()
                return False
            else:
                logger.error(f"Telegram API error {resp.status_code}: {resp.text}")
                return False
    except Exception as e:
        logger.error(f"Failed to send telegram message to {chat_id}: {e}")
        return False

async def notify_auto_applied(db: Session, user_id: int, application: Application):
    """Sends notification for successful auto-application with match score >= 50%."""
    # Ensure only companies with match score > 50% are dispatched to Telegram
    if application.score is not None and application.score <= 50:
        logger.info(f"Skipping Telegram notification for application #{application.id}: match score {application.score}% is not > 50%")
        return

    account = db.query(TelegramAccount).filter(TelegramAccount.user_id == user_id, TelegramAccount.is_active == True).first()
    if not account or not account.chat_id:
        return

    company = application.job.company if application.job else "Company"
    title = application.job.title if application.job else "Role"
    location = application.job.location if application.job and application.job.location else "Not specified"
    job_url = application.job.url if application.job else "#"

    text = (
        f"🚀 <b>AUTO-APPLIED OPPORTUNITY</b>\n\n"
        f"🎯 <b>Match Score:</b> <b>{application.score}%</b>\n"
        f"🏢 <b>Company:</b> {company}\n"
        f"💼 <b>Role:</b> {title}\n"
        f"📍 <b>Location:</b> {location}\n"
        f"⚡ <b>Route:</b> AUTO (Safe public ATS submission)\n\n"
        f"🔗 <a href='{job_url}'>View Job Posting</a>"
    )

    await send_telegram_message(account.chat_id, text, db=db, user_id=user_id)

async def notify_manual_apply(db: Session, user_id: int, application: Application, reason: Optional[str] = None):
    """Sends notification with prominent match score and 1-click action buttons for manual applications."""
    # Ensure only companies with match score > 50% are dispatched to Telegram
    if application.score is not None and application.score <= 50:
        logger.info(f"Skipping Telegram notification for application #{application.id}: match score {application.score}% is not > 50%")
        return

    account = db.query(TelegramAccount).filter(TelegramAccount.user_id == user_id, TelegramAccount.is_active == True).first()
    if not account or not account.chat_id:
        return

    company = application.job.company if application.job else "Company"
    title = application.job.title if application.job else "Role"
    location = application.job.location if application.job and application.job.location else "Not specified"
    job_url = application.job.url if application.job else "https://example.com"

    header_reason = f"\n💡 <b>Match Analysis:</b> {reason}\n" if reason else ""
    snippet = application.cover_letter[:350].strip() if application.cover_letter else "Ready in your dashboard."

    text = (
        f"📋 <b>NEW JOB MATCH: {company}</b>\n\n"
        f"🎯 <b>Match Score:</b> <b>{application.score}%</b> (Qualifies > 50% Threshold)\n"
        f"🏢 <b>Company:</b> {company}\n"
        f"💼 <b>Role:</b> {title}\n"
        f"📍 <b>Location:</b> {location}"
        f"{header_reason}\n"
        f"📝 <b>Prepared Cover Letter:</b>\n"
        f"<code>{snippet}...</code>\n\n"
        f"👇 <i>Tap below to open the job portal or update status:</i>"
    )

    inline_keyboard = {
        "inline_keyboard": [
            [
                {"text": f"🔗 Open {company} Career Page", "url": job_url}
            ],
            [
                {"text": "✅ Mark Applied", "callback_data": f"apply_{application.id}"},
                {"text": "⏭️ Skip", "callback_data": f"skip_{application.id}"}
            ]
        ]
    }

    await send_telegram_message(account.chat_id, text, reply_markup=inline_keyboard, db=db, user_id=user_id)

async def answer_callback_query(callback_query_id: str, text: Optional[str] = None) -> bool:
    """Answers a callback query to acknowledge button tap and remove loading state."""
    token = settings.TELEGRAM_BOT_TOKEN
    if not token or not callback_query_id:
        return True

    url = f"https://api.telegram.org/bot{token}/answerCallbackQuery"
    payload = {"callback_query_id": callback_query_id}
    if text:
        payload["text"] = text

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.post(url, json=payload)
            return resp.status_code == 200
    except Exception as e:
        logger.error(f"Failed to answer callback query {callback_query_id}: {e}")
        return False

