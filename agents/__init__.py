"""
agents/__init__.py
Convenience re-exports so callers can do:
    from agents import JobFinderAgent, ResumeMatcherAgent, ...
"""

from .job_finder import JobFinderAgent
from .resume_matcher import ResumeMatcherAgent
from .cover_letter_generator import CoverLetterAgent
from .application_assistant import ApplicationAssistantAgent
from .excel_tracker import ExcelTrackerAgent
from .smart_filter import SmartFilterAgent
from .playwright_automation import PlaywrightAutomationAgent

__all__ = [
    "JobFinderAgent",
    "ResumeMatcherAgent",
    "CoverLetterAgent",
    "ApplicationAssistantAgent",
    "ExcelTrackerAgent",
    "SmartFilterAgent",
    "PlaywrightAutomationAgent",
]
