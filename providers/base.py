"""
Base provider interface
=======================
All compliance providers must implement this interface.
Both AML screening and transaction/sanction checks return
normalized dataclasses so test scripts are provider-agnostic.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any


# ─── Normalized result models ─────────────────────────────────────────────────

@dataclass
class SanctionHit:
    name:      str
    list_name: str
    datasets:  List[str] = field(default_factory=list)
    details:   str = ""


@dataclass
class AMLResult:
    provider:       str
    status:         str          # "approved" | "in_review" | "declined"
    risk_score:     int          # 0–100
    risk_level:     str          # "low" | "medium" | "high" | "critical"
    total_hits:     int
    sanction_hits:  List[SanctionHit] = field(default_factory=list)
    pep_hits:       List[SanctionHit] = field(default_factory=list)
    warnings:       List[str]         = field(default_factory=list)
    raw:            Dict[str, Any]    = field(default_factory=dict)


@dataclass
class TransactionResult:
    provider:       str
    transaction_id: str
    status:         str          # "approved" | "in_review" | "declined" | "flagged"
    risk_score:     int          # 0–100
    risk_level:     str          # "low" | "medium" | "high" | "critical"
    flagged:        bool
    alerts:         List[str]         = field(default_factory=list)
    raw:            Dict[str, Any]    = field(default_factory=dict)


# ─── Abstract base ────────────────────────────────────────────────────────────

class BaseComplianceProvider(ABC):
    """
    Every provider adapter must implement these two methods.
    Internal provider-specific fields go into result.raw.
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Short name of the provider, e.g. 'didit' or 'circlescheck'."""

    @abstractmethod
    def screen_person(
        self,
        full_name:            str,
        entity_type:          str = "person",   # "person" | "company"
        date_of_birth:        Optional[str] = None,   # YYYY-MM-DD
        nationality:          Optional[str] = None,   # ISO alpha-2
        include_adverse_media: bool = False,
        vendor_data:          Optional[str] = None,
    ) -> AMLResult:
        """
        Screen a person or company against PEP, sanctions, and watchlists.
        Returns a normalized AMLResult.
        """

    @abstractmethod
    def screen_transaction(
        self,
        transaction_id: str,
        amount:         float,
        currency:       str,
        direction:      str,            # "INBOUND" | "OUTBOUND"
        subject_name:   str,
        subject_id:     Optional[str] = None,
        counterparty_name: Optional[str] = None,
        action_type:    str = "transfer",
        extra:          Optional[Dict[str, Any]] = None,
    ) -> TransactionResult:
        """
        Submit a transaction for AML / sanctions risk scoring.
        Returns a normalized TransactionResult.
        """
