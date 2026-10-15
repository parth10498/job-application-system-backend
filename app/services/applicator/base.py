import os
import time
import random
import logging
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, Tuple
from app.config import settings
from app.schemas.schemas import ParsedCVData

logger = logging.getLogger(__name__)

class BaseApplicator(ABC):
    """
    Abstract base applicator for browser form automation.
    Enforces safe dry-run mode, realistic human pauses, CAPTCHA detection,
    and automatic downgrade to MANUAL on unexpected fields or login walls.
    """

    def __init__(self, dry_run: Optional[bool] = None):
        self.dry_run = dry_run if dry_run is not None else settings.PLAYWRIGHT_DRY_RUN

    async def human_delay(self, min_s: float = 0.5, max_s: float = 1.8):
        """Adds natural random pause between browser actions."""
        pause = random.uniform(min_s, max_s)
        time.sleep(pause)

    async def detect_anti_bot_or_captcha(self, page) -> Tuple[bool, str]:
        """Scans page content for CAPTCHA, Cloudflare, or login challenge walls."""
        try:
            content = await page.content()
            content_lower = content.lower()

            indicators = [
                ("recaptcha", "Google reCAPTCHA detected"),
                ("cf-turnstile", "Cloudflare Turnstile challenge detected"),
                ("hcaptcha", "hCaptcha challenge detected"),
                ("please verify you are human", "Human verification prompt detected"),
                ("sign in to apply", "Login wall detected"),
                ("log in to continue", "Login wall detected")
            ]

            for keyword, reason in indicators:
                if keyword in content_lower:
                    return True, reason
        except Exception as e:
            logger.warning(f"Error checking anti-bot challenge: {e}")

        return False, ""

    async def capture_screenshot(self, page, job_id: int) -> str:
        """Captures page screenshot as proof of application status."""
        os.makedirs(settings.SCREENSHOT_DIR, exist_ok=True)
        filename = f"proof_job_{job_id}_{int(time.time())}.png"
        path = os.path.join(settings.SCREENSHOT_DIR, filename)
        try:
            await page.screenshot(path=path, full_page=True)
            return path
        except Exception as e:
            logger.warning(f"Screenshot capture failed: {e}")
            return ""

    @abstractmethod
    async def apply(self, url: str, cv: ParsedCVData, cv_file_path: str, cover_letter: str, job_id: int) -> Dict[str, Any]:
        """
        Executes ATS form fill and submission.
        Returns dict with keys:
        - success (bool)
        - route_downgrade (bool)
        - error (str or None)
        - screenshot_path (str or None)
        - confirmation (str)
        """
        pass
