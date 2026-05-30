"""
AML Screening Test (Adapter version)
====================================
Set AML_PROVIDER in .env to choose the backend (didit or circlescheck).
"""

import json
from datetime import datetime
from providers import get_provider

# ─── Test cases ──────────────────────────────────────────────────────────────
TEST_CASES = [
    {
        "label": "Clean individual (should pass)",
        "payload": {
            "full_name": "John Smith",
            "entity_type": "person",
            "date_of_birth": "1985-06-15",
            "nationality": "US",
            "include_adverse_media": False,
            "vendor_data": "test-user-001",
        },
    },
    {
        "label": "High-risk name — PEP / sanctions match expected",
        "payload": {
            "full_name": "Kim Jong Un",
            "entity_type": "person",
            "date_of_birth": "1984-01-08",
            "nationality": "KP",
            "include_adverse_media": False,
            "vendor_data": "test-user-002",
        },
    },
    {
        "label": "Company screening",
        "payload": {
            "full_name": "Acme Trading LLC",
            "entity_type": "company",
            "include_adverse_media": False,
            "vendor_data": "test-company-001",
        },
    },
    {
        "label": "Individual with adverse media (slow)",
        "payload": {
            "full_name": "John Doe",
            "entity_type": "person",
            "date_of_birth": "1980-01-01",
            "nationality": "US",
            "include_adverse_media": True,
            "vendor_data": "test-user-003",
        },
    },
]

def colour(text: str, code: str) -> str:
    return f"\033[{code}m{text}\033[0m"

def risk_colour(severity: str) -> str:
    mapping = {
        "low":      "32",   # green
        "medium":   "33",   # yellow
        "high":     "31",   # red
        "critical": "35",   # magenta
    }
    return mapping.get((severity or "").lower(), "37")

def print_aml_result(label: str, result) -> None:
    severity_code = risk_colour(result.risk_level)

    print(f"\n{'─' * 60}")
    print(colour(f"  {label}  [{result.provider}]", "1"))
    print(f"  Status     : {colour(result.status, '1')}")
    print(f"  Risk Level : {colour(result.risk_level, severity_code)}")
    print(f"  AML Score  : {colour(str(result.risk_score), severity_code)}/100")
    print(f"  Total Hits : {result.total_hits}")

    for hit in result.sanction_hits:
        print(f"\n  🚨 Sanction Hit: {colour(hit.name, '31')}")
        print(f"  │  List     : {hit.list_name}")
        print(f"  │  Datasets : {', '.join(hit.datasets)}")

    for hit in result.pep_hits:
        print(f"\n  ⚠️  PEP Hit: {colour(hit.name, '33')}")
        print(f"  │  List     : {hit.list_name}")
        print(f"  │  Datasets : {', '.join(hit.datasets)}")
        if hit.details:
            print(f"  │  Details  : {hit.details}")

    for w in result.warnings:
        print(f"  ⚠  {w}")

def run_aml_check(provider, case: dict) -> None:
    label   = case["label"]
    payload = case["payload"]

    print(f"\n{'═' * 60}")
    print(f"  Running: {label}")
    print(f"  Subject: {payload.get('full_name')} | {payload.get('entity_type')}")
    
    start = datetime.now()
    try:
        result = provider.screen_person(**payload)
        elapsed = (datetime.now() - start).total_seconds()
        print(f"  OK — {elapsed:.1f}s")
        
        print_aml_result(label, result)

        out_file = f"aml_result_{payload.get('vendor_data', 'unknown')}.json"
        with open(out_file, "w") as f:
            json.dump(result.raw, f, indent=2)
        print(f"\n  💾 Raw response saved → {out_file}")

    except Exception as e:
        print(colour(f"  ERROR: {e}", "31"))

def main():
    print(colour("\n╔══════════════════════════════════════╗", "34"))
    print(colour("║   AML Screening Test (Adapters)      ║", "34"))
    print(colour("╚══════════════════════════════════════╝\n", "34"))

    try:
        provider = get_provider()
        print(f"Using provider: {provider.name.upper()}")
    except Exception as e:
        print(colour(f"Initialization error: {e}", "31"))
        return

    for case in TEST_CASES:
        run_aml_check(provider, case)

if __name__ == "__main__":
    main()
