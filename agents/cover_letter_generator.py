"""
agents/cover_letter_generator.py
---------------------------------
Cover Letter Generator Agent

Responsibility: Use Claude to write a tailored, professional cover letter for
a specific job opening, grounded in the candidate's actual resume.

Output contract: str (plain-text cover letter, ready to copy-paste or file)
"""

from __future__ import annotations

import logging
import time

import anthropic

import config

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """\
You are an expert career coach who writes compelling, personalised cover letters.
Your letters:
- Open with a strong, role-specific hook (never "I am writing to apply for…")
- Reference 2-3 concrete achievements from the resume
- Tie the candidate's background directly to the company's stated needs
- Use confident, active voice with no filler phrases
- Stay under 350 words
- End with a clear call-to-action
- Sound human – never robotic or overly formal

Output ONLY the cover letter text. No subject line, no "Dear Hiring Manager"
unless you have a real name, no meta-commentary.
"""

_USER_PROMPT_TEMPLATE = """\
## Candidate Resume
{resume}

## Job Description
{job_description}

## Target Role
{role}

## Target Company
{company}

Write a tailored cover letter for this specific role and company.
Use only information present in the resume – do not invent achievements.
Avoid generic phrases like "team player", "passionate about", "results-driven".
"""


class CoverLetterAgent:
    """
    Generates a tailored cover letter using Claude.
    """

    def __init__(self) -> None:
        self._log = logging.getLogger(self.__class__.__name__)
        self._client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def generate(
        self,
        resume: str,
        job_description: str,
        company: str,
        role: str,
    ) -> str:
        """
        Generate a cover letter.

        Args:
            resume:          Candidate's full resume text.
            job_description: Job posting text.
            company:         Company name.
            role:            Job title.

        Returns:
            A tailored cover letter as a plain string.
        """
        self._log.info("Generating cover letter for %s at %s …", role, company)
        prompt = _USER_PROMPT_TEMPLATE.format(
            resume=resume.strip(),
            job_description=job_description.strip(),
            company=company.strip(),
            role=role.strip(),
        )
        letter = self._call_claude_with_retry(prompt)
        self._log.info("Cover letter generated (%d chars).", len(letter))
        return letter.strip()

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _call_claude_with_retry(self, user_prompt: str) -> str:
        """Call Claude with exponential back-off retries."""
        last_error: Exception | None = None

        for attempt in range(1, config.MAX_RETRIES + 1):
            try:
                response = self._client.messages.create(
                    model=config.CLAUDE_MODEL,
                    max_tokens=1024,
                    system=_SYSTEM_PROMPT,
                    messages=[{"role": "user", "content": user_prompt}],
                )
                return response.content[0].text
            except (anthropic.APIStatusError, anthropic.APIConnectionError) as exc:
                self._log.warning(
                    "API error on attempt %d/%d: %s", attempt, config.MAX_RETRIES, exc
                )
                last_error = exc
            except Exception as exc:  # pylint: disable=broad-except
                self._log.error("Unexpected error: %s", exc)
                last_error = exc
                break

            if attempt < config.MAX_RETRIES:
                delay = config.RETRY_BASE_DELAY ** attempt
                self._log.info("Retrying in %.1f s …", delay)
                time.sleep(delay)

        raise RuntimeError(
            f"Cover letter generation failed after {config.MAX_RETRIES} attempts."
        ) from last_error
