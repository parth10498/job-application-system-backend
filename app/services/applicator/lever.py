import os
import logging
from typing import Dict, Any
from app.services.applicator.base import BaseApplicator
from app.schemas.schemas import ParsedCVData

logger = logging.getLogger(__name__)

class LeverApplicator(BaseApplicator):
    """Automates submission on Lever job boards."""

    async def apply(self, url: str, cv: ParsedCVData, cv_file_path: str, cover_letter: str, job_id: int) -> Dict[str, Any]:
        result = {
            "success": False,
            "route_downgrade": False,
            "error": None,
            "screenshot_path": None,
            "confirmation": None
        }

        try:
            from playwright.async_api import async_playwright
        except ImportError:
            return {**result, "route_downgrade": True, "error": "Playwright unavailable."}

        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=True)
                page = await browser.new_page()

                # Lever URLs often have /apply or require clicking Apply
                apply_url = url if "/apply" in url else f"{url.rstrip('/')}/apply"
                logger.info(f"Navigating to Lever application: {apply_url}")
                await page.goto(apply_url, wait_until="networkidle", timeout=30000)
                await self.human_delay(1.0, 2.0)

                # Check anti-bot
                is_challenge, challenge_msg = await self.detect_anti_bot_or_captcha(page)
                if is_challenge:
                    screenshot = await self.capture_screenshot(page, job_id)
                    await browser.close()
                    return {
                        **result,
                        "route_downgrade": True,
                        "error": f"Downgraded to MANUAL: {challenge_msg}",
                        "screenshot_path": screenshot
                    }

                # Full name
                if await page.locator("input[name='name']").count() > 0:
                    await page.fill("input[name='name']", cv.full_name or "Applicant")
                    await self.human_delay()

                # Email
                if await page.locator("input[name='email']").count() > 0 and cv.email:
                    await page.fill("input[name='email']", cv.email)
                    await self.human_delay()

                # Phone
                if await page.locator("input[name='phone']").count() > 0 and cv.phone:
                    await page.fill("input[name='phone']", cv.phone)
                    await self.human_delay()

                # Resume file upload
                if cv_file_path and os.path.exists(cv_file_path):
                    resume_input = page.locator("input[type='file'][name='resume']")
                    if await resume_input.count() > 0:
                        await resume_input.set_input_files(cv_file_path)
                        await self.human_delay()

                # Comments / cover letter
                comments = page.locator("textarea[name='comments']")
                if await comments.count() > 0 and cover_letter:
                    await comments.fill(cover_letter)
                    await self.human_delay()

                screenshot = await self.capture_screenshot(page, job_id)

                if self.dry_run:
                    logger.info(f"[DRY-RUN] Lever form filled for job {job_id}.")
                    await browser.close()
                    return {
                        "success": True,
                        "route_downgrade": False,
                        "error": None,
                        "screenshot_path": screenshot,
                        "confirmation": "Form filled successfully (DRY-RUN mode enabled - not submitted)"
                    }

                # Live submit
                btn = page.locator("button#btn-submit, button[type='submit']")
                if await btn.count() > 0:
                    await btn.first.click()
                    await page.wait_for_load_state("networkidle", timeout=15000)
                    final_screenshot = await self.capture_screenshot(page, job_id)
                    await browser.close()
                    return {
                        "success": True,
                        "route_downgrade": False,
                        "error": None,
                        "screenshot_path": final_screenshot,
                        "confirmation": "Submitted successfully"
                    }
                else:
                    await browser.close()
                    return {**result, "route_downgrade": True, "error": "Submit button not found."}

        except Exception as e:
            logger.error(f"Lever applicator failed: {e}")
            return {**result, "route_downgrade": True, "error": str(e)}
