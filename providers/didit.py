"""
Didit Provider Adapter
======================
Docs: https://docs.didit.me
Auth: x-api-key header
Env : DIDIT_API_KEY
"""

import os
import requests
from typing import Optional, Dict, Any

from providers.base import (
    BaseComplianceProvider,
    AMLResult,
    TransactionResult,
    SanctionHit,
)

_BASE = "https://verification.didit.me/v3"


class DiditProvider(BaseComplianceProvider):

    def __init__(self):
        self.api_key = os.getenv("DIDIT_API_KEY", "")
        if not self.api_key:
            raise EnvironmentError("DIDIT_API_KEY is not set in .env")

    @property
    def name(self) -> str:
        return "didit"

    def _headers(self) -> Dict[str, str]:
        return {
            "x-api-key":    self.api_key,
            "Content-Type": "application/json",
        }

    # ── AML screening ─────────────────────────────────────────────────────────
    def screen_person(
        self,
        full_name:             str,
        entity_type:           str = "person",
        date_of_birth:         Optional[str] = None,
        nationality:           Optional[str] = None,
        include_adverse_media: bool = False,
        vendor_data:           Optional[str] = None,
    ) -> AMLResult:

        payload: Dict[str, Any] = {
            "full_name":   full_name,
            "entity_type": entity_type,
            "include_adverse_media": include_adverse_media,
        }
        if date_of_birth:
            payload["date_of_birth"] = date_of_birth
        if nationality:
            payload["nationality"] = nationality
        if vendor_data:
            payload["vendor_data"] = vendor_data

        timeout = 60 if include_adverse_media else 20
        resp = requests.post(
            f"{_BASE}/aml/",
            headers=self._headers(),
            json=payload,
            timeout=timeout,
        )
        resp.raise_for_status()
        raw = resp.json()

        aml    = raw.get("aml", {})
        hits   = aml.get("hits", [])
        score  = aml.get("score", 0)
        status = aml.get("status", "Unknown").lower().replace(" ", "_")

        sanctions: list[SanctionHit] = []
        peps:      list[SanctionHit] = []

        for hit in hits:
            caption  = hit.get("caption", "")
            datasets = hit.get("datasets", [])
            for sm in hit.get("sanction_matches", []):
                sanctions.append(SanctionHit(
                    name=sm.get("matched_name", caption),
                    list_name=sm.get("list_name", ""),
                    datasets=datasets,
                ))
            for pm in hit.get("pep_matches", []):
                peps.append(SanctionHit(
                    name=pm.get("matched_name", caption),
                    list_name=pm.get("list_name", ""),
                    datasets=datasets,
                    details=pm.get("pep_position", ""),
                ))

        warnings = [
            w.get("short_description", "")
            for w in aml.get("warnings", [])
        ]

        return AMLResult(
            provider=self.name,
            status=status,
            risk_score=int(score),
            risk_level=_score_to_level(score),
            total_hits=aml.get("total_hits", len(hits)),
            sanction_hits=sanctions,
            pep_hits=peps,
            warnings=warnings,
            raw=raw,
        )

    # ── Transaction monitoring ────────────────────────────────────────────────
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

        payload: Dict[str, Any] = {
            "transaction_id":       transaction_id,
            "transaction_category": "finance",
            "transaction_details": {
                "direction":   direction.upper(),
                "amount":      amount,
                "currency":    currency,
                "action_type": action_type,
            },
            "subject": {
                "entity_type": "individual",
                "full_name":   subject_name,
            },
        }
        if subject_id:
            payload["subject"]["vendor_data"] = subject_id
        if counterparty_name:
            payload["counterparty"] = {
                "entity_type": "individual",
                "full_name":   counterparty_name,
            }
        if extra:
            payload.update(extra)

        resp = requests.post(
            f"{_BASE}/transactions/",
            headers=self._headers(),
            json=payload,
            timeout=30,
        )
        resp.raise_for_status()
        raw = resp.json()

        score    = raw.get("score", 0)
        severity = raw.get("severity", "LOW")
        status   = raw.get("status", "UNKNOWN").lower()
        alerts   = [a.get("rule_name", "") for a in raw.get("alerts", [])]

        return TransactionResult(
            provider=self.name,
            transaction_id=raw.get("txn_id", transaction_id),
            status=status,
            risk_score=int(score),
            risk_level=severity.lower(),
            flagged=status in ("in_review", "declined"),
            alerts=alerts,
            raw=raw,
        )


# ── Utility ───────────────────────────────────────────────────────────────────
def _score_to_level(score) -> str:
    s = int(score)
    if s >= 75:
        return "critical"
    if s >= 50:
        return "high"
    if s >= 25:
        return "medium"
    return "low"
