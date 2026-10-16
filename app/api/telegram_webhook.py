import logging
from datetime import datetime
from typing import Dict, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, Header, Request, status
from sqlalchemy.orm import Session
from app.db import get_db
from app.config import settings
from app.models.models import TelegramAccount, Application, User
from app.schemas.schemas import TelegramLinkResponse, TelegramStatusResponse
from app.services.security import get_current_user
from app.services.telegram import generate_link_code, send_telegram_message, answer_callback_query
from app.services.telegram_channel_parser import process_telegram_job_post

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/telegram", tags=["Telegram"])

@router.post("/link", response_model=TelegramLinkResponse)
def create_link_code(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Generates a secure 10-minute link code for connecting Telegram."""
    code = generate_link_code(db, current_user.id)
    bot_name = settings.TELEGRAM_BOT_USERNAME or "job_application_system_BOT"
    return {
        "code": code,
        "bot_url": f"https://t.me/{bot_name}?start={code}",
        "command": f"/start {code}",
        "expires_in_seconds": 600
    }

@router.get("/status", response_model=TelegramStatusResponse)
def get_telegram_status(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    account = db.query(TelegramAccount).filter(TelegramAccount.user_id == current_user.id).first()
    if not account or not account.chat_id:
        return TelegramStatusResponse(is_linked=False, is_active=False)

    return TelegramStatusResponse(
        is_linked=bool(account.chat_id and account.is_active),
        chat_id=account.chat_id,
        telegram_user_id=account.telegram_user_id,
        username=account.username,
        first_name=account.first_name,
        last_name=account.last_name,
        is_active=account.is_active,
        linked_at=account.linked_at
    )

@router.delete("/link")
def disconnect_telegram(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    account = db.query(TelegramAccount).filter(TelegramAccount.user_id == current_user.id).first()
    if account:
        account.chat_id = None
        account.telegram_user_id = None
        account.username = None
        account.first_name = None
        account.last_name = None
        account.is_active = False
        account.linked_at = None
        db.commit()
    return {"status": "success", "message": "Telegram account disconnected."}

async def process_update_data(data: Dict[str, Any], db: Session) -> Dict[str, Any]:
    """
    Core processing logic for incoming Telegram updates:
    - /start <CODE> account linking
    - Inline button callbacks (apply_{id}, skip_{id})
    """
    # 1. Handle incoming Message (/start)
    if "message" in data:
        msg = data["message"]
        text = msg.get("text", "").strip()
        chat = msg.get("chat", {})
        from_user = msg.get("from", {})

        chat_id = chat.get("id")
        user_id = from_user.get("id")
        username = from_user.get("username")
        first_name = from_user.get("first_name")
        last_name = from_user.get("last_name")
        language_code = from_user.get("language_code")

        if text.startswith("/start"):
            parts = text.split()
            if len(parts) > 1:
                input_code = parts[1].strip()
                account = db.query(TelegramAccount).filter(
                    TelegramAccount.link_code == input_code,
                    TelegramAccount.link_code_expires_at > datetime.utcnow()
                ).first()

                if account:
                    account.chat_id = chat_id
                    account.telegram_user_id = user_id
                    account.username = username
                    account.first_name = first_name
                    account.last_name = last_name
                    account.language_code = language_code
                    account.is_active = True
                    account.linked_at = datetime.utcnow()
                    account.link_code = None  # Single-use code consumed
                    db.commit()

                    welcome_msg = (
                        f"🎉 <b>Success!</b> Your Telegram is now linked to Auto Job Application System.\n\n"
                        f"You will receive alerts for safe auto-applications and manual triage cards with 1-click actions."
                    )
                    await send_telegram_message(chat_id, welcome_msg)
                    return {"status": "linked"}
                else:
                    await send_telegram_message(chat_id, "⚠️ Invalid or expired link code. Please generate a new code from the dashboard.")
                    return {"status": "expired_code"}
            else:
                await send_telegram_message(
                    chat_id,
                    "👋 Welcome to <b>Auto Job Application System Bot</b>!\n\n"
                    "To link your account, open the dashboard Preferences, click <b>Connect Telegram</b>, and tap the link or send <code>/start LINK...</code> here."
                )
                return {"status": "help_sent"}
        else:
            # Handle forwarded job vacancies from channels (e.g. IT - Helping Hands@Surat) or direct job text
            fwd_chat = msg.get("forward_from_chat", {})
            fwd_title = fwd_chat.get("title") or (f"@{fwd_chat.get('username')}" if fwd_chat.get("username") else None)

            job_result = await process_telegram_job_post(
                text=text,
                sender_chat_id=chat_id,
                db=db,
                channel_title="IT - Helping Hands@Surat",
                forwarded_from=fwd_title
            )
            if job_result:
                return job_result
            else:
                await send_telegram_message(
                    chat_id,
                    "💡 <b>Job Channel Connector Active!</b>\n\n"
                    "You can forward any IT vacancy post from Telegram channels (like <b>IT - Helping Hands@Surat</b>) directly to this bot.\n\n"
                    "⚡ <b>What happens automatically:</b>\n"
                    "• Extracts role, company, location & contact info\n"
                    "• Evaluates your match score against your CV\n"
                    "• Drafts a custom cover letter\n"
                    "• Adds it to your Applications Dashboard with 1-click triage!"
                )
                return {"status": "info_sent"}

    # 2. Handle Direct Channel Posts (if bot is added to a channel/group)
    if "channel_post" in data:
        cp = data["channel_post"]
        cp_text = cp.get("text", "")
        cp_chat = cp.get("chat", {})
        cp_title = cp_chat.get("title") or "IT - Helping Hands@Surat"

        active_accounts = db.query(TelegramAccount).filter(TelegramAccount.is_active == True, TelegramAccount.chat_id != None).all()
        for acc in active_accounts:
            await process_telegram_job_post(
                text=cp_text,
                sender_chat_id=acc.chat_id,
                db=db,
                channel_title=cp_title
            )
        return {"status": "channel_post_processed"}

    # 3. Handle Callback Queries from Inline Buttons
    if "callback_query" in data:
        cb = data["callback_query"]
        cb_id = cb.get("id")
        cb_data = cb.get("data", "")
        from_user = cb.get("from", {})
        sender_chat_id = from_user.get("id")

        # Refresh username if present
        account = db.query(TelegramAccount).filter(TelegramAccount.telegram_user_id == sender_chat_id).first()
        if account and from_user.get("username"):
            account.username = from_user.get("username")
            db.commit()

        if cb_data.startswith("apply_"):
            app_id = int(cb_data.split("_")[1])
            app_rec = db.query(Application).filter(Application.id == app_id).first()
            if app_rec:
                app_rec.status = "manual_done"
                app_rec.applied_at = datetime.utcnow()
                db.commit()
                if cb_id:
                    await answer_callback_query(cb_id, "Marked as Applied!")
                if sender_chat_id:
                    await send_telegram_message(sender_chat_id, f"✅ Marked application #{app_id} as Applied!")
                return {"status": "marked_applied"}

        elif cb_data.startswith("skip_"):
            app_id = int(cb_data.split("_")[1])
            app_rec = db.query(Application).filter(Application.id == app_id).first()
            if app_rec:
                app_rec.status = "skipped"
                db.commit()
                if cb_id:
                    await answer_callback_query(cb_id, "Application skipped.")
                if sender_chat_id:
                    await send_telegram_message(sender_chat_id, f"⏭️ Application #{app_id} skipped.")
                return {"status": "skipped"}

        if cb_id:
            await answer_callback_query(cb_id)

    return {"status": "ignored"}

@router.post("/webhook")
async def telegram_webhook(
    request: Request,
    x_telegram_bot_api_secret_token: Optional[str] = Header(None),
    db: Session = Depends(get_db)
):
    """Webhook handler for Telegram incoming updates."""
    # Strict secret token verification if configured
    if settings.TELEGRAM_WEBHOOK_SECRET:
        if not x_telegram_bot_api_secret_token or x_telegram_bot_api_secret_token != settings.TELEGRAM_WEBHOOK_SECRET:
            raise HTTPException(status_code=403, detail="Invalid or missing webhook secret token.")

    try:
        data = await request.json()
    except Exception as e:
        logger.error(f"Failed to parse Telegram webhook JSON: {e}")
        raise HTTPException(status_code=400, detail="Invalid JSON body.")

    logger.info(f"Incoming Telegram webhook update: {data}")
    return await process_update_data(data, db)


@router.post("/simulate-link")
def simulate_link(code: str, username: Optional[str] = None, db: Session = Depends(get_db)):
    """
    Simulates Telegram link for local development and testing without a live phone/bot.
    In production, real users should link via the official Telegram bot (/start <CODE>).
    """
    account = db.query(TelegramAccount).filter(
        TelegramAccount.link_code == code,
        TelegramAccount.link_code_expires_at > datetime.utcnow()
    ).first()
    if not account:
        raise HTTPException(status_code=404, detail="Link code not found or expired.")

    clean_user = username.strip().lstrip("@") if username and username.strip() else f"job_hunter_{account.user_id}"
    account.chat_id = 100000000 + account.user_id
    account.telegram_user_id = 200000000 + account.user_id
    account.username = clean_user
    account.first_name = clean_user.capitalize()
    account.last_name = "User"
    account.is_active = True
    account.linked_at = datetime.utcnow()
    account.link_code = None
    db.commit()

    logger.info(f"Simulated Telegram link completed for user_id={account.user_id} (@{clean_user})")
    return {"status": "success", "message": f"Telegram account linked successfully as @{clean_user}!"}
