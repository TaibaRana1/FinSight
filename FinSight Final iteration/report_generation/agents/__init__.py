"""Specialized Mid-2 report-generation agents.

Each agent performs a distinct task. Numbers always come from Python-computed
evidence — agents interpret and organize, they do not invent calculations.
"""

from .orchestrator import generate_with_agents

__all__ = ["generate_with_agents"]
