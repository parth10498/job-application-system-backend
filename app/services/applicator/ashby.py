import os
import logging
from typing import Dict, Any
from app.services.applicator.base import BaseApplicator
from app.schemas.schemas import ParsedCVData

logger = logging.getLogger(__name__)

class AshbyApplicator(BaseApplicator):
    """Automates submission on Ashby job boards."""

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

                logger.info(f"Navigating to Ashby application: {url}")
                await page.goto(url, wait_until="networkidle", timeout=30000)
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

                # Name field
                if await page.locator("input[name*='name'], input[id*='name']").count() > 0:
                    await page.locator("input[name*='name'], input[id*='name']").first.fill(cv.full_name or "Applicant")
                    await self.human_delay()

                # Email field
                if await page.locator("input[type='email'], input[name*='email']").count() > 0 and cv.email:
                    await page.locator("input[type='email'], input[name*='email']").first.fill(cv.email)
                    await self.human_delay()

                # Phone field
                if await page.locator("input[type='tel'], input[name*='phone']").count() > 0 and cv.phone:
                    await page.locator("input[type='tel'], input[name*='phone']").first.fill(cv.phone)
                    await self.human_delay()

                # Resume file upload
                if cv_file_path and os.path.exists(cv_file_path):
                    resume_input = page.locator("input[type='file']")
                    if await resume_input.count() > 0:
                        await resume_input.first.set_input_files(cv_file_path)
                        await self.human_delay()

                screenshot = await self.capture_screenshot(page, job_id)

                if self.dry_run:
                    logger.info(f"[DRY-RUN] Ashby form filled for job {job_id}.")
                    await browser.close()
                    return {
                        "success": True,
                        "route_downgrade": False,
                        "error": None,
                        "screenshot_path": screenshot,
                        "confirmation": "Form filled successfully (DRY-RUN mode enabled - not submitted)"
                    }

                # Submit button
                submit_btn = page.locator("button[type='submit']")
                if await submit_btn.count() > 0:
                    await submit_btn.first.click()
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
            logger.error(f"Ashby applicator failed: {e}")
            return {**result, "route_downgrade": True, "error": str(e)}
