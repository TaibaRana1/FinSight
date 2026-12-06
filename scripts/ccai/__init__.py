"""CCAI Phase 1–2 — read-only research artefact access and derived registry.

Phase 2 exposes a Python service boundary for future HTTP APIs.
It does not register routes, regenerate findings, or mutate Phase 13–19 artefacts.
"""

from .readonly_guard import (
    ReadOnlyResearchArtefactError,
    assert_path_is_writable_target,
    open_research_bytes,
    open_research_text,
)
from .registry_facade import CompanyAvailability, RegistryFacade
from .service_boundary import CcaiDataAccess, get_data_access, reset_data_access

__all__ = [
    "ReadOnlyResearchArtefactError",
    "assert_path_is_writable_target",
    "open_research_text",
    "open_research_bytes",
    "RegistryFacade",
    "CompanyAvailability",
    "CcaiDataAccess",
    "get_data_access",
    "reset_data_access",
]
