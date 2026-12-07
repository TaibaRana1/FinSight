"""FinSight Intelligence Kernel (Milestone 1).

Shared metric dictionary, FindingEnvelope, identity, Mid-2 SYS Trust adapter,
and Financial Intelligence Dossier assembly.
"""

from .dossier.service import build_sys_trust_dossier
from .metrics_dictionary import list_metrics
from .validation import KernelValidationError, validate_finding

__all__ = [
    "build_sys_trust_dossier",
    "list_metrics",
    "validate_finding",
    "KernelValidationError",
]
