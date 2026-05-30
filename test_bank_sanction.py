"""
Bank Sanction List / Transaction Monitoring Test (Adapter version)
==================================================================
Set AML_PROVIDER in .env to choose the backend (didit or circlescheck).
"""
import uuid
import json
from datetime import datetime
from providers import get_provider

def make_txn_id(prefix: str) -> str:
    ts = datetime.utcnow().strftime("%Y%m%d%H%M%S")
    return f"{prefix}-{ts}-{uuid.uuid4().hex[:6]}"

TRANSACTION_CASES = [
    {
        "label": "Normal small outbound transfer (should pass)",
        "payload": {
            "transaction_id": make_txn_id("test-normal"),
            "amount": 250.00,
            "currency": "USD",
            "direction": "OUTBOUND",
            "subject_name": "Alice Johnson",
            "subject_id": "bank-user-001",
            "counterparty_name": "Bob Williams",
            "action_type": "transfer",
        },
    },
    {
        "label": "Large outbound transfer > $10k",
        "payload": {
            "transaction_id": make_txn_id("test-large"),
            "amount": 15000.00,
            "currency": "USD",
            "direction": "OUTBOUND",
            "subject_name": "Carlos Mendez",
            "subject_id": "bank-user-002",
            "counterparty_name": "Unknown Receiver",
            "action_type": "withdrawal",
        },
    },
    {
        "label": "High-risk counterparty name",
        "payload": {
            "transaction_id": make_txn_id("test-sanctions"),
            "amount": 5000.00,
            "currency": "EUR",
            "direction": "OUTBOUND",
            "subject_name": "Maria Garcia",
            "subject_id": "bank-user-003",
            "counterparty_name": "Kim Jong Un",
            "action_type": "transfer",
        },
    },
    {
        "label": "Inbound wire",
        "payload": {
            "transaction_id": make_txn_id("test-inbound"),
            "amount": 3200.00,
            "currency": "GBP",
            "direction": "INBOUND",
            "subject_name": "Sophie Turner",
            "subject_id": "bank-user-004",
            "counterparty_name": "James Wilson",
            "action_type": "deposit",
        },
    },
]

def colour(text: str, code: str) -> str:
    return f"\033[{code}m{text}\033[0m"

STATUS_COLOURS = {
    "approved":       "32",
    "in_review":      "33",
    "declined":       "31",
    "flagged":        "33",
}

SEVERITY_COLOURS = {
    "low":      "32",
    "medium":   "33",
    "high":     "31",
    "critical": "35",
}

def print_txn_result(label: str, result) -> None:
    sc = STATUS_COLOURS.get(result.status, "37")
    ec = SEVERITY_COLOURS.get(result.risk_level, "37")

    print(f"\n{'─' * 60}")
    print(colour(f"  {label}  [{result.provider}]", "1"))
    print(f"  Txn ID     : {result.transaction_id}")
    print(f"  Status     : {colour(result.status, sc)}")
    print(f"  Risk Score : {colour(str(result.risk_score), ec)}/100   Severity: {colour(result.risk_level, ec)}")
    
    if result.alerts:
        print(f"\n  ⚠  Alerts ({len(result.alerts)}):")
        for a in result.alerts:
            print(f"    - {a}")
    else:
        print(f"\n  ✅ No alerts triggered")

def run_sanction_check(provider, case: dict) -> None:
    label   = case["label"]
    payload = case["payload"]

    print(f"\n{'═' * 60}")
    print(f"  Running : {label}")
    print(f"  Subject : {payload.get('subject_name')} | {payload.get('direction')} "
          f"{payload.get('amount')} {payload.get('currency')}")

    start = datetime.now()
    try:
        result = provider.screen_transaction(**payload)
        elapsed = (datetime.now() - start).total_seconds()
        print(f"  OK — {elapsed:.1f}s")

        print_txn_result(label, result)

        safe_id = payload["transaction_id"].replace("-", "_")[:40]
        out_file = f"sanction_result_{safe_id}.json"
        with open(out_file, "w") as f:
            json.dump(result.raw, f, indent=2)
        print(f"  💾 Saved raw response → {out_file}")

    except Exception as e:
        print(colour(f"  ERROR: {e}", "31"))

def main():
    print(colour("\n╔═════════════════════════════════════════════╗", "34"))
    print(colour("║  Bank Sanction Monitor (Adapters)           ║", "34"))
    print(colour("╚═════════════════════════════════════════════╝\n", "34"))

    try:
        provider = get_provider()
        print(f"Using provider: {provider.name.upper()}")
    except Exception as e:
        print(colour(f"Initialization error: {e}", "31"))
        return

    for case in TRANSACTION_CASES:
        run_sanction_check(provider, case)

if __name__ == "__main__":
    main()
