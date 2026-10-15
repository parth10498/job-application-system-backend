import os
import logging
from typing import Dict, Any
from app.services.applicator.base import BaseApplicator
from app.schemas.schemas import ParsedCVData

logger = logging.getLogger(__name__)

class GreenhouseApplicator(BaseApplicator):
    """Automates submission on public Greenhouse job boards."""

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
            return {
                **result,
                "route_downgrade": True,
                "error": "Playwright is not installed or available."
            }

        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=True)
                context = await browser.new_context(
                    user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
                )
                page = await context.new_page()

                logger.info(f"Navigating to Greenhouse application: {url}")
                await page.goto(url, wait_until="networkidle", timeout=30000)
                await self.human_delay(1.0, 2.0)

                # Check for CAPTCHA or Cloudflare protection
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

                # Names
                name_parts = (cv.full_name or "Applicant").split(" ", 1)
                first_name = name_parts[0]
                last_name = name_parts[1] if len(name_parts) > 1 else "Candidate"

                # Common Greenhouse selectors
                if await page.locator("#first_name").count() > 0:
                    await page.fill("#first_name", first_name)
                    await self.human_delay()

                if await page.locator("#last_name").count() > 0:
                    await page.fill("#last_name", last_name)
                    await self.human_delay()

                if await page.locator("#email").count() > 0 and cv.email:
                    await page.fill("#email", cv.email)
                    await self.human_delay()

                if await page.locator("#phone").count() > 0 and cv.phone:
                    await page.fill("#phone", cv.phone)
                    await self.human_delay()

                # Resume file upload if available
                if cv_file_path and os.path.exists(cv_file_path):
                    resume_input = page.locator("input[type='file'][name*='resume'], input[type='file'][id*='resume']")
                    if await resume_input.count() > 0:
                        await resume_input.first.set_input_files(cv_file_path)
                        await self.human_delay()

                # Cover letter field if available
                cover_letter_box = page.locator("#cover_letter_text, textarea[name*='cover_letter']")
                if await cover_letter_box.count() > 0 and cover_letter:
                    await cover_letter_box.first.fill(cover_letter)
                    await self.human_delay()

                screenshot = await self.capture_screenshot(page, job_id)

                if self.dry_run:
                    logger.info(f"[DRY-RUN] Greenhouse form filled successfully for job {job_id}. Skipping submit.")
                    await browser.close()
                    return {
                        "success": True,
                        "route_downgrade": False,
                        "error": None,
                        "screenshot_path": screenshot,
                        "confirmation": "Form filled successfully (DRY-RUN mode enabled - not submitted)"
                    }

                # Live submit
                submit_button = page.locator("#submit_app, button[type='submit']")
                if await submit_button.count() > 0:
                    await submit_button.first.click()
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
                    return {
                        **result,
                        "route_downgrade": True,
                        "error": "Submit button not found or dynamic step required.",
                        "screenshot_path": screenshot
                    }

        except Exception as e:
            logger.error(f"Greenhouse application exception: {e}")
            return {
                **result,
                "route_downgrade": True,
                "error": f"Failed during form filling: {str(e)}"
            }
