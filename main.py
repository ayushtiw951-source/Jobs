"""
main.py
-------
Job Application Automation System – Orchestrator

Workflow:
  1. Load resume from file
  2. Fetch jobs using JobFinderAgent
  3. Run ResumeMatcherAgent on every job
  4. Apply SmartFilterAgent (location + role boosts + threshold)
  5. For each qualifying job:
       a. Generate cover letter
       b. Generate application Q&A answers
       c. Save everything to Excel
       d. (Optional) Autofill via Playwright
  6. Print a summary table to the console

Run:
    python main.py

Required environment variables (set in .env or shell):
    ANTHROPIC_API_KEY  – your Anthropic API key
    (see .env.example for all options)
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from datetime import datetime

# ---------------------------------------------------------------------------
# Bootstrap: ensure config (and .env loading) runs before anything else
# ---------------------------------------------------------------------------
import config  # noqa: E402  (must come before agents import)

# Set up logging early using a timestamp-based run ID
_run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
logger = config.setup_logging(_run_id)

# ---------------------------------------------------------------------------
# Agent imports (after config so API key is available)
# ---------------------------------------------------------------------------
from agents import (  # noqa: E402
    ApplicationAssistantAgent,
    CoverLetterAgent,
    ExcelTrackerAgent,
    JobFinderAgent,
    PlaywrightAutomationAgent,
    ResumeMatcherAgent,
    SmartFilterAgent,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def load_resume(path: str) -> str:
    """Read and return resume text from *path*."""
    if not os.path.exists(path):
        logger.error("Resume file not found: %s", path)
        sys.exit(1)
    with open(path, "r", encoding="utf-8") as fh:
        text = fh.read().strip()
    if not text:
        logger.error("Resume file is empty: %s", path)
        sys.exit(1)
    logger.info("Resume loaded from '%s' (%d chars).", path, len(text))
    return text


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Job Application Automation System",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--role",
        default="Business Analyst",
        help="Target job role / keyword to search for.",
    )
    parser.add_argument(
        "--location",
        default="Germany",
        help="Preferred job location.",
    )
    parser.add_argument(
        "--threshold",
        type=int,
        default=config.MATCH_SCORE_THRESHOLD,
        help="Minimum (adjusted) match score to process a job.",
    )
    parser.add_argument(
        "--resume",
        default=config.RESUME_FILE_PATH,
        help="Path to the plain-text resume file.",
    )
    parser.add_argument(
        "--playwright",
        action="store_true",
        default=False,
        help="Enable Playwright autofill (opens browser, never auto-submits).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=False,
        help="Run without calling Claude API or writing to Excel (mock output).",
    )
    return parser.parse_args()


def print_summary(results: list[dict]) -> None:
    """Print a formatted summary table to stdout."""
    if not results:
        print("\nNo applications processed.")
        return

    print("\n" + "=" * 80)
    print(f"  JOB APPLICATION SUMMARY  |  Run: {_run_id}")
    print("=" * 80)
    header = f"{'#':<4} {'Score':>6}  {'Company':<22} {'Role':<30} {'Status'}"
    print(header)
    print("-" * 80)
    for i, r in enumerate(results, start=1):
        print(
            f"{i:<4} {r['adjusted_score']:>5}%  "
            f"{r['company']:<22} {r['role']:<30} {r['status']}"
        )
    print("=" * 80)
    print(f"  Total processed: {len(results)}")
    print("=" * 80 + "\n")


# ---------------------------------------------------------------------------
# Main orchestration
# ---------------------------------------------------------------------------

def main() -> None:
    args = parse_args()

    # Validate API key early (unless dry-run)
    if not args.dry_run and not config.ANTHROPIC_API_KEY:
        logger.error(
            "ANTHROPIC_API_KEY is not set. "
            "Add it to your .env file or export it as an environment variable."
        )
        sys.exit(1)

    # ------------------------------------------------------------------
    # Step 1 – Load resume
    # ------------------------------------------------------------------
    resume = load_resume(args.resume)

    # ------------------------------------------------------------------
    # Step 2 – Find jobs
    # ------------------------------------------------------------------
    logger.info("=== Step 1/5: Finding jobs (role='%s', location='%s') ===",
                args.role, args.location)
    job_finder = JobFinderAgent()
    jobs = job_finder.find_jobs(role=args.role, location=args.location)
    logger.info("Found %d job(s) total.", len(jobs))

    if not jobs:
        logger.warning("No jobs found. Exiting.")
        return

    # ------------------------------------------------------------------
    # Step 3 – Run Resume Matcher on ALL jobs
    # ------------------------------------------------------------------
    logger.info("=== Step 2/5: Running resume matcher on %d job(s) ===", len(jobs))
    matcher = ResumeMatcherAgent() if not args.dry_run else None
    match_results: dict[str, dict] = {}

    for job in jobs:
        link = job["link"]
        if args.dry_run:
            # Mock result for dry-run mode
            match_results[link] = {
                "match_score": 75,
                "missing_skills": ["PowerBI"],
                "fit_summary": "DRY RUN – mocked match.",
            }
        else:
            try:
                match_results[link] = matcher.match(resume, job["description"])
            except RuntimeError as exc:
                logger.error("Match failed for '%s': %s", job["title"], exc)
                match_results[link] = {
                    "match_score": 0,
                    "missing_skills": [],
                    "fit_summary": "Match failed.",
                }

    # ------------------------------------------------------------------
    # Step 4 – Smart filter + rank
    # ------------------------------------------------------------------
    logger.info("=== Step 3/5: Applying smart filter (threshold=%d) ===", args.threshold)
    smart_filter = SmartFilterAgent()
    ranked_jobs = smart_filter.rank_and_filter(
        jobs=jobs,
        match_results=match_results,
        threshold=args.threshold,
    )
    logger.info("%d job(s) passed the smart filter.", len(ranked_jobs))

    if not ranked_jobs:
        logger.info("No jobs met the threshold. Try lowering --threshold.")
        return

    # ------------------------------------------------------------------
    # Step 5 – Process each qualifying job
    # ------------------------------------------------------------------
    logger.info("=== Step 4/5: Generating content for %d qualifying job(s) ===",
                len(ranked_jobs))

    cover_letter_agent = CoverLetterAgent() if not args.dry_run else None
    assistant_agent = ApplicationAssistantAgent() if not args.dry_run else None
    tracker = ExcelTrackerAgent()

    # Optional Playwright candidate info (pulled from env for privacy)
    candidate_info = {
        "name": os.getenv("CANDIDATE_NAME", "Your Name"),
        "email": os.getenv("CANDIDATE_EMAIL", "you@example.com"),
        "phone": os.getenv("CANDIDATE_PHONE", "+49 000 0000000"),
        "linkedin_url": os.getenv("CANDIDATE_LINKEDIN", ""),
        "resume_path": os.path.abspath(args.resume),
    }
    playwright_agent = PlaywrightAutomationAgent(candidate_info) if args.playwright else None

    processed_results = []

    for idx, job in enumerate(ranked_jobs, start=1):
        company = job["company"]
        role = job["title"]
        link = job["link"]
        adjusted_score = job["adjusted_score"]

        logger.info(
            "--- Processing %d/%d: '%s' @ '%s' (score=%d) ---",
            idx, len(ranked_jobs), role, company, adjusted_score,
        )

        match_result = match_results[link]

        # Generate cover letter
        if args.dry_run:
            cover_letter = f"[DRY RUN] Cover letter for {role} at {company}."
        else:
            try:
                cover_letter = cover_letter_agent.generate(
                    resume=resume,
                    job_description=job["description"],
                    company=company,
                    role=role,
                )
            except RuntimeError as exc:
                logger.error("Cover letter failed: %s", exc)
                cover_letter = "Cover letter generation failed."

        # Generate application answers
        if args.dry_run:
            answers = {
                "why_this_role": "[DRY RUN] Why this role.",
                "tell_me_about_self": "[DRY RUN] About me.",
                "strengths": "[DRY RUN] Strengths.",
            }
        else:
            try:
                answers = assistant_agent.generate_answers(
                    resume=resume,
                    job_description=job["description"],
                    company=company,
                    role=role,
                )
            except RuntimeError as exc:
                logger.error("Application answers failed: %s", exc)
                answers = {
                    "why_this_role": "Generation failed.",
                    "tell_me_about_self": "Generation failed.",
                    "strengths": "Generation failed.",
                }

        # Save to Excel
        try:
            tracker.save_application(
                job=job,
                match_result=match_result,
                cover_letter=cover_letter,
                answers=answers,
                status="Applied" if not args.dry_run else "Dry Run",
            )
        except Exception as exc:  # pylint: disable=broad-except
            logger.error("Excel save failed for '%s': %s", role, exc)

        # Optional Playwright autofill
        if playwright_agent:
            try:
                playwright_agent.autofill(
                    job_link=link,
                    cover_letter=cover_letter,
                    answers=answers,
                )
            except Exception as exc:  # pylint: disable=broad-except
                logger.error("Playwright autofill failed: %s", exc)

        processed_results.append(
            {
                "company": company,
                "role": role,
                "adjusted_score": adjusted_score,
                "status": "Applied" if not args.dry_run else "Dry Run",
            }
        )

    # ------------------------------------------------------------------
    # Step 6 – Summary
    # ------------------------------------------------------------------
    logger.info("=== Step 5/5: Done ===")
    print_summary(processed_results)
    logger.info(
        "Results saved to '%s'. Logs saved to '%s/'.",
        config.EXCEL_FILE_PATH,
        config.LOG_DIR,
    )


if __name__ == "__main__":
    main()
