"""
CirclesCheck Provider Adapter
==============================
Docs: https://api.circlescheck.com (paste API docs provided)
Auth: Authorization: Bearer <key>   OR   X-API-Key: <key>
Env : CIRCLESCHECK_API_KEY

Test keys (prefixed cc_test_) return mock data — not billed.
Live keys (prefixed cc_live_) screen against real sanctions data.
"""

import os
import requests
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
from typing import Optional, Dict, Any

from providers.base import (
    BaseComplianceProvider,
    AMLResult,
    TransactionResult,
    SanctionHit,
)

_BASE = "https://api.circlescheck.com/api/v1"


class CirclesCheckProvider(BaseComplianceProvider):

    def __init__(self):
        self.api_key = os.getenv("CIRCLESCHECK_API_KEY", "")
        if not self.api_key:
            raise EnvironmentError("CIRCLESCHECK_API_KEY is not set in .env")

    @property
    def name(self) -> str:
        return "circlescheck"

    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type":  "application/json",
        }

    # ── AML / sanctions screening ─────────────────────────────────────────────
    def screen_person(
        self,
        full_name:             str,
        entity_type:           str = "person",
        date_of_birth:         Optional[str] = None,
        nationality:           Optional[str] = None,
        include_adverse_media: bool = False,      # not a CirclesCheck param — ignored
        vendor_data:           Optional[str] = None,
    ) -> AMLResult:

        # CirclesCheck uses "individual" / "business"
        cc_type = "business" if entity_type == "company" else "individual"

        payload: Dict[str, Any] = {
            "fullName":      full_name,
            "type":          cc_type,
            "screeningType": "combined",   # sanctions + PEP + watchlists
        }
        if date_of_birth:
            payload["dateOfBirth"] = date_of_birth
        if nationality:
            payload["country"] = nationality

        resp = requests.post(
            f"{_BASE}/screenings",
            headers=self._headers(),
            json=payload,
            timeout=30,
            verify=False,
        )
        resp.raise_for_status()
        raw = resp.json()

        score      = raw.get("riskScore", 0)
        risk_level = raw.get("riskLevel", "low").lower()
        matches    = raw.get("matches", [])
        match_count = raw.get("matchCount", len(matches))

        # Normalise matches into sanction / pep hits
        sanctions: list[SanctionHit] = []
        peps:      list[SanctionHit] = []

        for m in matches:
            datasets = m.get("datasets", m.get("types", []))
            name     = m.get("name", full_name)
            list_nm  = m.get("listName", m.get("source", ""))
            hit = SanctionHit(name=name, list_name=list_nm, datasets=datasets)

            cats = [d.lower() for d in datasets]
            if any("sanction" in c for c in cats):
                sanctions.append(hit)
            elif any("pep" in c for c in cats):
                peps.append(hit)
            else:
                sanctions.append(hit)   # default bucket

        # Map CirclesCheck risk level to normalised status
        status_map = {
            "low":      "approved",
            "medium":   "in_review",
            "high":     "in_review",
            "critical": "declined",
        }
        status = status_map.get(risk_level, "in_review")
        if match_count == 0:
            status = "approved"

        return AMLResult(
            provider=self.name,
            status=status,
            risk_score=int(score),
            risk_level=risk_level,
            total_hits=match_count,
            sanction_hits=sanctions,
            pep_hits=peps,
            warnings=[],
            raw=raw,
        )

    # ── Transaction sanction screening ────────────────────────────────────────
    def screen_transaction(
        self,
        transaction_id:    str,
        amount:            float,
        currency:          str,
        direction:         str,
        subject_name:      str,
        subject_id:        Optional[str] = None,
        counterparty_name: Optional[str] = None,
        action_type:       str = "transfer",
        extra:             Optional[Dict[str, Any]] = None,
    ) -> TransactionResult:

        # CirclesCheck requires a customerId — we create/reuse one per subject
        customer_id = self._ensure_customer(subject_name, subject_id)

        # Map direction to CirclesCheck transaction type
        txn_type = _direction_to_type(direction, action_type)

        payload: Dict[str, Any] = {
            "customerId": customer_id,
            "type":       txn_type,
            "amount":     amount,
            "currency":   currency,
            "externalId": transaction_id,
        }
        if extra:
            payload.update(extra)

        resp = requests.post(
            f"{_BASE}/transactions",
            headers=self._headers(),
            json=payload,
            timeout=30,
            verify=False,
        )
        resp.raise_for_status()
        raw = resp.json()

        score      = raw.get("riskScore", 0)
        flagged    = raw.get("flagged", False)
        status_raw = raw.get("status", "completed").lower()
        alerts     = raw.get("riskFactors", [])

        # Normalise status
        if flagged or status_raw == "flagged":
            status = "in_review"
        elif status_raw == "completed":
            status = "approved"
        else:
            status = status_raw

        return TransactionResult(
            provider=self.name,
            transaction_id=raw.get("externalId", transaction_id),
            status=status,
            risk_score=int(score),
            risk_level=_score_to_level(score),
            flagged=flagged,
            alerts=alerts,
            raw=raw,
        )

    # ── Internal helpers ──────────────────────────────────────────────────────
    def _ensure_customer(
        self,
        name:   str,
        ext_id: Optional[str] = None,
    ) -> str:
        """
        Creates a CirclesCheck customer and returns its ID.
        In production you'd cache these instead of creating on every call.
        """
        payload: Dict[str, Any] = {
            "name": name,
            "type": "individual",
        }
        if ext_id:
            payload["email"] = f"{ext_id}@test.local"  # placeholder

        resp = requests.post(
            f"{_BASE}/customers",
            headers=self._headers(),
            json=payload,
            timeout=15,
            verify=False,
        )
        resp.raise_for_status()
        return resp.json().get("id", "")


# ── Utilities ─────────────────────────────────────────────────────────────────
def _score_to_level(score) -> str:
    s = int(score)
    if s >= 75:
        return "critical"
    if s >= 50:
        return "high"
    if s >= 25:
        return "medium"
    return "low"


def _direction_to_type(direction: str, action_type: str) -> str:
    """Map direction+action to a CirclesCheck transaction type string."""
    d = direction.lower()
    a = action_type.lower()
    if "wire" in a or "transfer" in a:
        return "wire_transfer"
    if d == "inbound":
        return "bank_deposit"
    if "withdraw" in a:
        return "withdrawal"
    return "card_payment"
