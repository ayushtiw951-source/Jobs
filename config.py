"""
config.py - Central configuration for the Job Application Automation System.
All environment variables, thresholds, and shared constants live here.
"""

import os
import logging
from dotenv import load_dotenv

load_dotenv()

# ---------------------------------------------------------------------------
# Claude / Anthropic API
# ---------------------------------------------------------------------------
ANTHROPIC_API_KEY: str = os.getenv("ANTHROPIC_API_KEY", "")
CLAUDE_MODEL: str = os.getenv("CLAUDE_MODEL", "claude-sonnet-4-6")

# ---------------------------------------------------------------------------
# Application behaviour
# ---------------------------------------------------------------------------
# Only process jobs whose match score is >= this value
MATCH_SCORE_THRESHOLD: int = int(os.getenv("MATCH_SCORE_THRESHOLD", "60"))

# Path to the applicant's resume (plain text)
RESUME_FILE_PATH: str = os.getenv("RESUME_FILE_PATH", "resume.txt")

# Path to the Excel tracker workbook
EXCEL_FILE_PATH: str = os.getenv("EXCEL_FILE_PATH", "applications.xlsx")

# Directory where per-run log files are stored
LOG_DIR: str = os.getenv("LOG_DIR", "logs")

# ---------------------------------------------------------------------------
# Smart Filter – preferred locations and role keywords
# ---------------------------------------------------------------------------
TARGET_LOCATIONS: list[str] = [
    "Germany", "Berlin", "Munich", "Hamburg", "Frankfurt",
    "Cologne", "Stuttgart", "Remote", "Hybrid",
]

TARGET_ROLE_KEYWORDS: list[str] = [
    "Business", "Marketing", "Analytics", "Data", "Product",
    "Strategy", "Growth", "Operations", "Consulting", "Research",
]

# Boost applied to match_score when location / role keyword is found
LOCATION_BOOST: int = int(os.getenv("LOCATION_BOOST", "5"))
ROLE_KEYWORD_BOOST: int = int(os.getenv("ROLE_KEYWORD_BOOST", "5"))

# ---------------------------------------------------------------------------
# API retry / back-off
# ---------------------------------------------------------------------------
MAX_RETRIES: int = int(os.getenv("MAX_RETRIES", "3"))
RETRY_BASE_DELAY: float = float(os.getenv("RETRY_BASE_DELAY", "2.0"))  # seconds

# ---------------------------------------------------------------------------
# Playwright settings
# ---------------------------------------------------------------------------
PLAYWRIGHT_HEADLESS: bool = os.getenv("PLAYWRIGHT_HEADLESS", "false").lower() == "true"
PLAYWRIGHT_TIMEOUT: int = int(os.getenv("PLAYWRIGHT_TIMEOUT", "30000"))  # ms
PLAYWRIGHT_SLOW_MO: int = int(os.getenv("PLAYWRIGHT_SLOW_MO", "100"))   # ms between actions

# ---------------------------------------------------------------------------
# Logging helper – call once from main.py
# ---------------------------------------------------------------------------

def setup_logging(run_id: str) -> logging.Logger:
    """
    Configure root logger to write to both the console and a dated log file.

    Args:
        run_id: A short identifier for this run (e.g. timestamp string).

    Returns:
        The configured root logger.
    """
    os.makedirs(LOG_DIR, exist_ok=True)
    log_file = os.path.join(LOG_DIR, f"run_{run_id}.log")

    fmt = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
    datefmt = "%Y-%m-%d %H:%M:%S"

    logging.basicConfig(
        level=logging.INFO,
        format=fmt,
        datefmt=datefmt,
        handlers=[
            logging.FileHandler(log_file, encoding="utf-8"),
            logging.StreamHandler(),
        ],
    )
    logger = logging.getLogger("JobAutomation")
    logger.info("Logging initialised. Log file: %s", log_file)
    return logger
