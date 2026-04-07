"""
agents/resume_matcher.py
------------------------
Resume Matcher Agent

Responsibility: Compare a resume against a job description using Claude and
return a structured match assessment.

Output contract (dict):
    {
        "match_score":    int,   # 0–100
        "missing_skills": list[str],
        "fit_summary":    str,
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

# System prompt kept separate for easy iteration
_SYSTEM_PROMPT = """\
You are an expert technical recruiter and career coach with deep knowledge of
matching candidates to job descriptions. Analyse the resume and job description
provided and respond ONLY with valid JSON – no markdown fences, no extra text.
"""

_USER_PROMPT_TEMPLATE = """\
## Resume
{resume}

## Job Description
{job_description}

## Task
Evaluate how well the resume matches the job description.

Respond with this exact JSON structure:
{{
  "match_score": <integer 0-100 reflecting overall fit>,
  "missing_skills": [<list of skills/qualifications the resume lacks>],
  "fit_summary": "<2-3 sentence plain-English summary of the candidate's fit>"
}}

Scoring guide:
- 80-100: Excellent match, candidate meets or exceeds all key requirements
- 60-79:  Good match, candidate meets most requirements with minor gaps
- 40-59:  Partial match, noticeable skill gaps but transferable experience
- 0-39:   Poor match, significant gaps in required skills or experience
"""


class ResumeMatcherAgent:
    """
    Uses Claude to score how well a resume fits a job description.
    Implements exponential back-off retry on API failures.
    """

    def __init__(self) -> None:
        self._log = logging.getLogger(self.__class__.__name__)
        self._client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def match(self, resume: str, job_description: str) -> dict[str, Any]:
        """
        Evaluate resume vs job description.

        Args:
            resume:          Full resume text.
            job_description: Job posting description text.

        Returns:
            Dict with keys: match_score, missing_skills, fit_summary.
            Falls back to a safe default dict on unrecoverable errors.
        """
        self._log.info("Running resume match analysis …")
        prompt = _USER_PROMPT_TEMPLATE.format(
            resume=resume.strip(),
            job_description=job_description.strip(),
        )

        raw = self._call_claude_with_retry(prompt)
        result = self._parse_response(raw)
        self._log.info(
            "Match result: score=%d, missing=%s",
            result["match_score"],
            result["missing_skills"],
        )
        return result

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _call_claude_with_retry(self, user_prompt: str) -> str:
        """
        Call the Claude Messages API with exponential back-off retries.

        Returns:
            The raw text content of the first content block.
        """
        last_error: Exception | None = None

        for attempt in range(1, config.MAX_RETRIES + 1):
            try:
                response = self._client.messages.create(
                    model=config.CLAUDE_MODEL,
                    max_tokens=512,
                    system=_SYSTEM_PROMPT,
                    messages=[{"role": "user", "content": user_prompt}],
                )
                return response.content[0].text
            except anthropic.APIStatusError as exc:
                self._log.warning(
                    "API status error on attempt %d/%d: %s",
                    attempt, config.MAX_RETRIES, exc,
                )
                last_error = exc
            except anthropic.APIConnectionError as exc:
                self._log.warning(
                    "API connection error on attempt %d/%d: %s",
                    attempt, config.MAX_RETRIES, exc,
                )
                last_error = exc
            except Exception as exc:  # pylint: disable=broad-except
                self._log.error("Unexpected error: %s", exc)
                last_error = exc
                break  # Don't retry on unexpected errors

            # Exponential back-off before next attempt
            if attempt < config.MAX_RETRIES:
                delay = config.RETRY_BASE_DELAY ** attempt
                self._log.info("Retrying in %.1f s …", delay)
                time.sleep(delay)

        raise RuntimeError(
            f"Claude API call failed after {config.MAX_RETRIES} attempts."
        ) from last_error

    def _parse_response(self, raw: str) -> dict[str, Any]:
        """
        Parse Claude's JSON response into a Python dict.
        Returns a safe fallback dict if parsing fails.
        """
        try:
            # Strip accidental markdown fences just in case
            cleaned = raw.strip().strip("```json").strip("```").strip()
            data = json.loads(cleaned)
            # Validate expected keys
            score = int(data.get("match_score", 0))
            missing = list(data.get("missing_skills", []))
            summary = str(data.get("fit_summary", ""))
            return {
                "match_score": max(0, min(100, score)),
                "missing_skills": missing,
                "fit_summary": summary,
            }
        except (json.JSONDecodeError, ValueError, KeyError) as exc:
            self._log.error("Failed to parse match response: %s\nRaw: %s", exc, raw)
            return {
                "match_score": 0,
                "missing_skills": ["Unable to parse – check logs"],
                "fit_summary": "Match analysis failed due to a parsing error.",
            }
