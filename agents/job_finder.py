"""
agents/job_finder.py
--------------------
Job Finder Agent

Responsibility: Return a structured list of job postings for a given role
and location.  Currently uses mock data; swap _fetch_real_jobs() for a
scraper / API call when ready.

Output contract (list of dicts):
    [
      {
        "title":       str,
        "company":     str,
        "link":        str,
        "description": str,
        "location":    str,   # added for smart-filter use
        "date_posted": str,   # ISO-8601 or human string
      },
      ...
    ]
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Mock data store – replace / extend as needed
# ---------------------------------------------------------------------------

_MOCK_JOBS: list[dict[str, Any]] = [
    {
        "title": "Business Analyst",
        "company": "TechCorp GmbH",
        "link": "https://careers.techcorp.de/ba-2024",
        "location": "Berlin, Germany",
        "date_posted": "2026-04-01",
        "description": (
            "We are looking for a Business Analyst to join our Berlin team. "
            "You will work closely with product managers and engineers to translate "
            "business requirements into technical specifications. "
            "Required skills: SQL, Excel, Tableau, stakeholder management, Agile. "
            "Nice to have: Python, Power BI, experience in FinTech."
        ),
    },
    {
        "title": "Marketing Analytics Manager",
        "company": "GrowthHub AG",
        "link": "https://jobs.growthhub.de/marketing-analytics",
        "location": "Munich, Germany",
        "date_posted": "2026-04-02",
        "description": (
            "GrowthHub AG seeks a Marketing Analytics Manager to drive data-driven "
            "campaign decisions. You will own our attribution modelling, A/B testing "
            "framework, and weekly KPI reporting. "
            "Required: Google Analytics, SQL, Python or R, strong communication. "
            "Bonus: experience with programmatic advertising and CRM systems."
        ),
    },
    {
        "title": "Product Strategy Consultant",
        "company": "Consult & Co",
        "link": "https://www.consultco.com/careers/product-strategy",
        "location": "Frankfurt, Germany (Hybrid)",
        "date_posted": "2026-04-03",
        "description": (
            "Join Consult & Co as a Product Strategy Consultant advising Fortune-500 "
            "clients on digital transformation. You will conduct market research, "
            "develop go-to-market strategies, and present to C-suite stakeholders. "
            "Must have: 3+ years consulting, MBA preferred, excellent PowerPoint & "
            "storytelling skills, fluent German and English."
        ),
    },
    {
        "title": "Data Analyst",
        "company": "HealthAI Solutions",
        "link": "https://healthai.io/jobs/data-analyst",
        "location": "Remote (Europe)",
        "date_posted": "2026-04-04",
        "description": (
            "HealthAI Solutions needs a Data Analyst to help derive insights from "
            "clinical trial data. Responsibilities include data cleaning, statistical "
            "analysis, and building dashboards for medical teams. "
            "Required: Python (pandas, matplotlib), SQL, statistics fundamentals. "
            "Experience in healthcare or life-sciences is a plus."
        ),
    },
    {
        "title": "Junior Software Engineer",
        "company": "StartupXYZ",
        "link": "https://startupxyz.io/jobs/swe",
        "location": "Hamburg, Germany",
        "date_posted": "2026-04-05",
        "description": (
            "StartupXYZ is hiring a Junior Software Engineer. "
            "You will build microservices in Go and React front-ends. "
            "Required: Go or TypeScript, Docker, Kubernetes, CI/CD pipelines. "
            "This role is NOT suitable for candidates without engineering background."
        ),
    },
    {
        "title": "Growth Marketing Specialist",
        "company": "ScaleUp GmbH",
        "link": "https://scaleup.de/careers/growth",
        "location": "Cologne, Germany",
        "date_posted": "2026-04-06",
        "description": (
            "ScaleUp GmbH is looking for a Growth Marketing Specialist to own "
            "acquisition channels: SEO, SEM, email, and affiliate. "
            "You will run experiments, analyse funnels, and iterate quickly. "
            "Required: Google Ads, HubSpot, basic SQL, data-driven mindset. "
            "Startup experience preferred."
        ),
    },
]


# ---------------------------------------------------------------------------
# Agent class
# ---------------------------------------------------------------------------

class JobFinderAgent:
    """
    Finds job postings for a given role and location.

    In production replace _fetch_real_jobs() with Playwright scraping,
    a jobs API (LinkedIn, Indeed, etc.) or any other source.
    """

    def __init__(self) -> None:
        self._log = logging.getLogger(self.__class__.__name__)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def find_jobs(self, role: str, location: str) -> list[dict[str, Any]]:
        """
        Return a list of job dicts matching *role* and *location*.

        Args:
            role:     Target job title / keyword (e.g. "Business Analyst").
            location: Preferred location (e.g. "Germany").

        Returns:
            List of job dicts conforming to the output contract above.
        """
        self._log.info("Searching jobs for role='%s' location='%s'", role, location)

        jobs = self._fetch_mock_jobs(role, location)

        self._log.info("Found %d job(s).", len(jobs))
        return jobs

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _fetch_mock_jobs(
        self, role: str, location: str
    ) -> list[dict[str, Any]]:
        """
        Return mock jobs, optionally filtered by role / location keyword.
        Matching is case-insensitive substring search.
        """
        role_lower = role.lower()
        location_lower = location.lower()

        results = []
        for job in _MOCK_JOBS:
            title_match = role_lower in job["title"].lower()
            loc_match = (
                location_lower in job["location"].lower()
                or location_lower == ""
            )
            desc_match = role_lower in job["description"].lower()

            # Include job if title or description matches the role keyword
            # AND location is either unspecified or loosely matches
            if (title_match or desc_match) and loc_match:
                results.append(job)

        # If no strict match, return all mock jobs (useful during development)
        if not results:
            self._log.warning(
                "No filtered matches found – returning all mock jobs for development."
            )
            results = list(_MOCK_JOBS)

        return results

    # ------------------------------------------------------------------
    # Placeholder for future real scraping
    # ------------------------------------------------------------------

    def _fetch_real_jobs(
        self, role: str, location: str
    ) -> list[dict[str, Any]]:  # pragma: no cover
        """
        TODO: Replace mock logic with real scraping / API call.

        Ideas:
        - Use Playwright to scrape LinkedIn / Indeed / StepStone
        - Call a jobs aggregator API
        - Read from a local CSV / database
        """
        raise NotImplementedError("Real job fetching is not yet implemented.")
