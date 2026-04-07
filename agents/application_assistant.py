"""
agents/application_assistant.py
--------------------------------
Application Assistant Agent

Responsibility: Generate concise, role-specific answers to common job
application screening questions using the candidate's resume and job context.

Output contract (dict):
    {
        "why_this_role":      str,
        "tell_me_about_self": str,
        "strengths":          str,
    }
"""

from __future__ import annotations

import json
import logging
import time
from typing import Any

import anthropic

import config

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """\
You are a career coach who helps candidates craft concise, impactful answers to
job application questions. Your answers:
- Are grounded in the candidate's actual experience (never invented)
- Are specific to the target role and company
- Use concrete examples where possible (STAR format where appropriate)
- Stay under 120 words per answer
- Sound natural and confident, not scripted

Respond ONLY with valid JSON – no markdown, no extra commentary.
"""

_USER_PROMPT_TEMPLATE = """\
## Candidate Resume
{resume}

## Target Role
{role}

## Target Company
{company}

## Job Description
{job_description}

Generate concise, tailored answers to the following three questions.
Output this exact JSON:
{{
  "why_this_role": "<answer to: Why do you want this role?>",
  "tell_me_about_self": "<answer to: Tell me about yourself>",
  "strengths": "<answer to: What are your strengths?>"
}}

Use only information from the resume. Each answer must be relevant to the role.
"""


class ApplicationAssistantAgent:
    """
    Generates answers to common application screening questions using Claude.
    """

    def __init__(self) -> None:
        self._log = logging.getLogger(self.__class__.__name__)
        self._client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def generate_answers(
        self,
        resume: str,
        job_description: str,
        company: str,
        role: str,
    ) -> dict[str, str]:
        """
        Generate application Q&A answers.

        Args:
            resume:          Candidate's full resume text.
            job_description: Job posting text.
            company:         Company name.
            role:            Job title.

        Returns:
            Dict with keys: why_this_role, tell_me_about_self, strengths.
        """
        self._log.info(
            "Generating application answers for %s at %s …", role, company
        )
        prompt = _USER_PROMPT_TEMPLATE.format(
            resume=resume.strip(),
            job_description=job_description.strip(),
            company=company.strip(),
            role=role.strip(),
        )
        raw = self._call_claude_with_retry(prompt)
        answers = self._parse_response(raw)
        self._log.info("Application answers generated successfully.")
        return answers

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
                    max_tokens=768,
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
            f"Application answers generation failed after {config.MAX_RETRIES} attempts."
        ) from last_error

    def _parse_response(self, raw: str) -> dict[str, Any]:
        """Parse Claude's JSON response; return safe defaults on failure."""
        try:
            cleaned = raw.strip().strip("```json").strip("```").strip()
            data = json.loads(cleaned)
            return {
                "why_this_role": str(data.get("why_this_role", "")),
                "tell_me_about_self": str(data.get("tell_me_about_self", "")),
                "strengths": str(data.get("strengths", "")),
            }
        except (json.JSONDecodeError, ValueError, KeyError) as exc:
            self._log.error(
                "Failed to parse application answers: %s\nRaw: %s", exc, raw
            )
            return {
                "why_this_role": "Unable to generate – check logs.",
                "tell_me_about_self": "Unable to generate – check logs.",
                "strengths": "Unable to generate – check logs.",
            }
