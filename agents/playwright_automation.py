"""
agents/playwright_automation.py
--------------------------------
Playwright Automation Agent

Responsibility: Open a job application page, intelligently locate common
form fields, and autofill them with the candidate's information.

IMPORTANT: This agent will NEVER auto-submit a form.  Human review is
required before submission.

Dependencies (install separately):
    pip install playwright
    playwright install chromium

Usage pattern (called from main.py):
    agent = PlaywrightAutomationAgent(candidate_info)
    agent.autofill(job_link, cover_letter, answers)
"""

from __future__ import annotations

import logging
from typing import Any

import config

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Candidate field-name patterns – extend as needed for specific portals
# ---------------------------------------------------------------------------

_NAME_SELECTORS = [
    'input[name*="name" i]',
    'input[placeholder*="name" i]',
    'input[id*="name" i]',
    'input[aria-label*="name" i]',
]
_EMAIL_SELECTORS = [
    'input[type="email"]',
    'input[name*="email" i]',
    'input[placeholder*="email" i]',
    'input[id*="email" i]',
]
_PHONE_SELECTORS = [
    'input[type="tel"]',
    'input[name*="phone" i]',
    'input[placeholder*="phone" i]',
    'input[id*="phone" i]',
]
_COVER_LETTER_SELECTORS = [
    'textarea[name*="cover" i]',
    'textarea[id*="cover" i]',
    'textarea[placeholder*="cover" i]',
    'textarea[aria-label*="cover" i]',
]
_WHY_ROLE_SELECTORS = [
    'textarea[name*="why" i]',
    'textarea[id*="why" i]',
    'textarea[placeholder*="why" i]',
]


class PlaywrightAutomationAgent:
    """
    Autofills a job application form using Playwright.
    Stops short of submitting – the user must review and click submit.
    """

    def __init__(self, candidate_info: dict[str, str]) -> None:
        """
        Args:
            candidate_info: Dict with keys: name, email, phone, linkedin_url,
                            resume_path (absolute path to PDF/DOCX).
        """
        self._log = logging.getLogger(self.__class__.__name__)
        self.candidate_info = candidate_info
        self._browser = None
        self._page = None

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def autofill(
        self,
        job_link: str,
        cover_letter: str,
        answers: dict[str, str],
    ) -> bool:
        """
        Open *job_link* and autofill any recognised fields.

        Args:
            job_link:     URL of the application page.
            cover_letter: Generated cover letter text.
            answers:      Output from ApplicationAssistantAgent.

        Returns:
            True if the page was opened successfully, False on error.
        """
        try:
            from playwright.sync_api import sync_playwright  # noqa: PLC0415
        except ImportError:
            self._log.error(
                "Playwright is not installed. Run: pip install playwright && "
                "playwright install chromium"
            )
            return False

        self._log.info("Opening job link: %s", job_link)

        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(
                    headless=config.PLAYWRIGHT_HEADLESS,
                    slow_mo=config.PLAYWRIGHT_SLOW_MO,
                )
                context = browser.new_context()
                page = context.new_page()
                page.set_default_timeout(config.PLAYWRIGHT_TIMEOUT)

                page.goto(job_link, wait_until="domcontentloaded")
                self._log.info("Page loaded: %s", page.title())

                # Attempt to fill known field patterns
                self._fill_text_fields(page, _NAME_SELECTORS, self.candidate_info.get("name", ""))
                self._fill_text_fields(page, _EMAIL_SELECTORS, self.candidate_info.get("email", ""))
                self._fill_text_fields(page, _PHONE_SELECTORS, self.candidate_info.get("phone", ""))
                self._fill_text_fields(page, _COVER_LETTER_SELECTORS, cover_letter)
                self._fill_text_fields(
                    page,
                    _WHY_ROLE_SELECTORS,
                    answers.get("why_this_role", ""),
                )

                # Attempt resume upload if a path was provided
                resume_path = self.candidate_info.get("resume_path", "")
                if resume_path:
                    self._upload_resume(page, resume_path)

                self._log.info(
                    "Autofill complete. Browser remains open for human review. "
                    "DO NOT auto-submit."
                )
                # Keep the browser open for human review
                input("\n[PLAYWRIGHT] Review the form and press ENTER to close the browser…\n")
                browser.close()
                return True

        except Exception as exc:  # pylint: disable=broad-except
            self._log.error("Playwright error: %s", exc)
            return False

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _fill_text_fields(
        self, page: Any, selectors: list[str], value: str
    ) -> None:
        """Try each selector; fill the first visible, enabled match."""
        if not value:
            return
        for selector in selectors:
            try:
                locator = page.locator(selector).first
                if locator.is_visible() and locator.is_enabled():
                    locator.fill(value)
                    self._log.debug("Filled field '%s'", selector)
                    return
            except Exception:  # noqa: BLE001
                continue
        self._log.debug("No visible field found for selectors: %s", selectors[:1])

    def _upload_resume(self, page: Any, resume_path: str) -> None:
        """Attempt to set a file input to *resume_path*."""
        file_input_selectors = [
            'input[type="file"]',
            'input[name*="resume" i]',
            'input[name*="cv" i]',
            'input[id*="resume" i]',
        ]
        for selector in file_input_selectors:
            try:
                locator = page.locator(selector).first
                if locator.count() > 0:
                    locator.set_input_files(resume_path)
                    self._log.info("Resume uploaded via selector '%s'", selector)
                    return
            except Exception:  # noqa: BLE001
                continue
        self._log.debug("No file input found for resume upload.")
