"""
agents/excel_tracker.py
-----------------------
Excel Tracker Agent

Responsibility: Persist application data to an Excel workbook, appending new
rows without overwriting existing data.  Also writes the generated cover letter
and application answers to a dedicated sheet.

Workbook structure:
  Sheet "Applications":
    Company | Role | Link | Match Score | Missing Skills | Status | Date Applied

  Sheet "Cover Letters":
    Company | Role | Cover Letter | Why This Role | Tell Me About Yourself | Strengths
"""

from __future__ import annotations

import logging
import os
from datetime import date
from typing import Any

import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

import config

logger = logging.getLogger(__name__)

# Column definitions keep schema in one place
_APP_COLUMNS = [
    "Company",
    "Role",
    "Link",
    "Location",
    "Match Score",
    "Missing Skills",
    "Status",
    "Date Applied",
]

_CL_COLUMNS = [
    "Company",
    "Role",
    "Cover Letter",
    "Why This Role",
    "Tell Me About Yourself",
    "Strengths",
]


class ExcelTrackerAgent:
    """
    Append-only Excel workbook tracker.
    Creates the file and sheets if they don't yet exist.
    """

    def __init__(self, file_path: str = config.EXCEL_FILE_PATH) -> None:
        self._log = logging.getLogger(self.__class__.__name__)
        self.file_path = file_path
        self._ensure_workbook()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def save_application(
        self,
        job: dict[str, Any],
        match_result: dict[str, Any],
        cover_letter: str,
        answers: dict[str, str],
        status: str = "Applied",
    ) -> None:
        """
        Append one application record to the workbook.

        Args:
            job:          Job dict from JobFinderAgent.
            match_result: Output from ResumeMatcherAgent.match().
            cover_letter: Plain-text cover letter.
            answers:      Output from ApplicationAssistantAgent.generate_answers().
            status:       Initial application status (default "Applied").
        """
        company = job.get("company", "")
        role = job.get("title", "")

        # Avoid duplicate rows (same company + role)
        if self._is_duplicate(company, role):
            self._log.warning(
                "Skipping duplicate entry: %s @ %s", role, company
            )
            return

        today = date.today().isoformat()

        app_row = {
            "Company": company,
            "Role": role,
            "Link": job.get("link", ""),
            "Location": job.get("location", ""),
            "Match Score": match_result.get("match_score", 0),
            "Missing Skills": ", ".join(match_result.get("missing_skills", [])),
            "Status": status,
            "Date Applied": today,
        }

        cl_row = {
            "Company": company,
            "Role": role,
            "Cover Letter": cover_letter,
            "Why This Role": answers.get("why_this_role", ""),
            "Tell Me About Yourself": answers.get("tell_me_about_self", ""),
            "Strengths": answers.get("strengths", ""),
        }

        self._append_row("Applications", app_row)
        self._append_row("Cover Letters", cl_row)
        self._log.info("Saved application: %s @ %s (score=%d)", role, company, app_row["Match Score"])

    def load_applications(self) -> pd.DataFrame:
        """Return the Applications sheet as a DataFrame."""
        try:
            return pd.read_excel(self.file_path, sheet_name="Applications", engine="openpyxl")
        except Exception as exc:  # pylint: disable=broad-except
            self._log.error("Failed to load applications: %s", exc)
            return pd.DataFrame(columns=_APP_COLUMNS)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _ensure_workbook(self) -> None:
        """Create the Excel file with properly formatted headers if it doesn't exist."""
        if os.path.exists(self.file_path):
            self._log.debug("Workbook already exists: %s", self.file_path)
            return

        self._log.info("Creating new workbook: %s", self.file_path)
        with pd.ExcelWriter(self.file_path, engine="openpyxl") as writer:
            # Write empty DataFrames with correct headers to create both sheets
            pd.DataFrame(columns=_APP_COLUMNS).to_excel(
                writer, sheet_name="Applications", index=False
            )
            pd.DataFrame(columns=_CL_COLUMNS).to_excel(
                writer, sheet_name="Cover Letters", index=False
            )

        # Apply header styling after creation
        self._style_headers()

    def _style_headers(self) -> None:
        """Bold + coloured headers for readability."""
        try:
            wb = load_workbook(self.file_path)
            header_fill = PatternFill("solid", fgColor="1F4E79")
            header_font = Font(bold=True, color="FFFFFF")

            for sheet_name in wb.sheetnames:
                ws = wb[sheet_name]
                for cell in ws[1]:  # First row = headers
                    cell.font = header_font
                    cell.fill = header_fill
                    cell.alignment = Alignment(horizontal="center", wrap_text=True)
                # Auto-width (approximate)
                for col_idx, col_cells in enumerate(ws.columns, start=1):
                    max_len = max(
                        (len(str(c.value)) for c in col_cells if c.value), default=10
                    )
                    ws.column_dimensions[get_column_letter(col_idx)].width = min(
                        max_len + 4, 50
                    )
            wb.save(self.file_path)
        except Exception as exc:  # pylint: disable=broad-except
            self._log.warning("Could not apply header styles: %s", exc)

    def _is_duplicate(self, company: str, role: str) -> bool:
        """Return True if an entry with the same company+role already exists."""
        df = self.load_applications()
        if df.empty:
            return False
        mask = (df["Company"].str.lower() == company.lower()) & (
            df["Role"].str.lower() == role.lower()
        )
        return bool(mask.any())

    def _append_row(self, sheet_name: str, row: dict[str, Any]) -> None:
        """
        Load the given sheet, append *row*, and save back to disk.
        Uses openpyxl directly to avoid re-writing unrelated sheets.
        """
        try:
            wb = load_workbook(self.file_path)
            ws = wb[sheet_name]
            # Determine column order from the existing header row
            headers = [cell.value for cell in ws[1]]
            new_row = [row.get(h, "") for h in headers]
            ws.append(new_row)
            # Wrap text in content rows for readability
            for cell in ws[ws.max_row]:
                cell.alignment = Alignment(wrap_text=True, vertical="top")
            wb.save(self.file_path)
        except Exception as exc:  # pylint: disable=broad-except
            self._log.error(
                "Failed to append row to sheet '%s': %s", sheet_name, exc
            )
            raise
