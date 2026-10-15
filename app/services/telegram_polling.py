import asyncio
import logging
import httpx
from app.config import settings
from app.db import SessionLocal
from app.api.telegram_webhook import process_update_data

logger = logging.getLogger(__name__)

async def start_telegram_polling():
    """
    Background polling loop to receive incoming Telegram messages and inline callbacks
    without requiring a public HTTPS domain / ngrok tunnel.
    """
    token = settings.TELEGRAM_BOT_TOKEN
    if not token:
        logger.info("Telegram bot token not configured. Polling disabled.")
        return

    logger.info("Initializing Telegram long-polling worker...")

    # Clear any existing webhook so Telegram routes updates to getUpdates
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(f"https://api.telegram.org/bot{token}/deleteWebhook", json={"drop_pending_updates": False})
            if resp.status_code == 200:
                logger.info("Cleared Telegram webhook for polling mode.")
            else:
                logger.warning(f"deleteWebhook returned {resp.status_code}: {resp.text}")
    except Exception as e:
        logger.warning(f"Could not reset Telegram webhook: {e}")

    offset = 0
    while True:
        try:
            url = f"https://api.telegram.org/bot{token}/getUpdates"
            params = {"offset": offset, "timeout": 20}
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.get(url, params=params)

            if resp.status_code == 200:
                data = resp.json()
                updates = data.get("result", [])
                for update in updates:
                    offset = update["update_id"] + 1
                    try:
                        db = SessionLocal()
                        try:
                            await process_update_data(update, db)
                        finally:
                            db.close()
                    except Exception as inner_e:
                        logger.error(f"Error processing update {update.get('update_id')}: {inner_e}")
            elif resp.status_code in (401, 404):
                logger.error(f"Telegram Bot API auth error ({resp.status_code}). Polling paused.")
                await asyncio.sleep(60)
            else:
                logger.warning(f"getUpdates returned {resp.status_code}: {resp.text}")
                await asyncio.sleep(5)

        except asyncio.CancelledError:
            logger.info("Telegram polling cancelled.")
            break
        except Exception as e:
            logger.error(f"Telegram polling exception: {e}")
            await asyncio.sleep(5)
