"""
agents/smart_filter.py
----------------------
Smart Filter Agent

Responsibility: Re-rank and filter a list of job dicts returned by
JobFinderAgent so that the most relevant opportunities surface first.

Scoring additions on top of the base match_score from ResumeMatcherAgent:
  +LOCATION_BOOST   if the job's location matches any TARGET_LOCATIONS entry
  +ROLE_KEYWORD_BOOST per TARGET_ROLE_KEYWORDS keyword found in title/description
  (capped at max +15 from keyword boosts to avoid runaway inflation)

Output: Sorted list of (job, adjusted_score) tuples, highest score first.
"""

from __future__ import annotations

import logging
from typing import Any

import config

logger = logging.getLogger(__name__)


class SmartFilterAgent:
    """
    Prioritises jobs using location relevance and role keyword matching
    on top of the base resume match score.
    """

    def __init__(self) -> None:
        self._log = logging.getLogger(self.__class__.__name__)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def rank_and_filter(
        self,
        jobs: list[dict[str, Any]],
        match_results: dict[str, dict[str, Any]],
        threshold: int = config.MATCH_SCORE_THRESHOLD,
    ) -> list[dict[str, Any]]:
        """
        Rank jobs by adjusted score and drop those below *threshold*.

        Args:
            jobs:          List of job dicts (from JobFinderAgent).
            match_results: Mapping of job link → match result dict.
                           (Built in main.py after calling ResumeMatcherAgent)
            threshold:     Minimum adjusted score to keep a job.

        Returns:
            Sorted list of job dicts enriched with:
              "base_score"     – original match_score
              "adjusted_score" – score after boosts
              "score_breakdown"– dict explaining the boosts applied
        """
        scored: list[tuple[int, dict[str, Any]]] = []

        for job in jobs:
            link = job.get("link", "")
            match = match_results.get(link, {})
            base_score: int = match.get("match_score", 0)

            location_boost, role_boost = self._compute_boosts(job)
            adjusted = min(100, base_score + location_boost + role_boost)

            job_enriched = dict(job)  # shallow copy – don't mutate original
            job_enriched["base_score"] = base_score
            job_enriched["adjusted_score"] = adjusted
            job_enriched["score_breakdown"] = {
                "base_score": base_score,
                "location_boost": location_boost,
                "role_keyword_boost": role_boost,
                "final_score": adjusted,
            }

            self._log.debug(
                "Job '%s' @ '%s': base=%d loc_boost=%d role_boost=%d final=%d",
                job.get("title"),
                job.get("company"),
                base_score,
                location_boost,
                role_boost,
                adjusted,
            )

            if adjusted >= threshold:
                scored.append((adjusted, job_enriched))
            else:
                self._log.info(
                    "Skipping '%s' @ '%s' – adjusted score %d < threshold %d",
                    job.get("title"),
                    job.get("company"),
                    adjusted,
                    threshold,
                )

        # Sort descending by adjusted score
        scored.sort(key=lambda t: t[0], reverse=True)
        ranked = [job for _, job in scored]

        self._log.info(
            "Smart filter: %d/%d jobs pass threshold %d",
            len(ranked),
            len(jobs),
            threshold,
        )
        return ranked

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _compute_boosts(
        self, job: dict[str, Any]
    ) -> tuple[int, int]:
        """
        Compute location and role-keyword boosts for a job.

        Returns:
            (location_boost, role_keyword_boost) both as ints.
        """
        location: str = job.get("location", "").lower()
        title: str = job.get("title", "").lower()
        description: str = job.get("description", "").lower()
        searchable = f"{title} {description} {location}"

        # Location boost – applied once if any target location is mentioned
        location_boost = 0
        for loc in config.TARGET_LOCATIONS:
            if loc.lower() in location:
                location_boost = config.LOCATION_BOOST
                break  # Only apply once

        # Role keyword boost – count distinct keyword hits, cap at 3
        role_hits = sum(
            1
            for kw in config.TARGET_ROLE_KEYWORDS
            if kw.lower() in searchable
        )
        role_boost = min(role_hits, 3) * config.ROLE_KEYWORD_BOOST

        return location_boost, role_boost
