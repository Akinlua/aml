# Compliance Provider Tests

Tests for compliance APIs — two scripts covering:

| Script | What it tests |
|---|---|
| `test_aml_screening.py` | PEP / Sanctions / Adverse Media (Standalone AML API) |
| `test_bank_sanction.py` | Bank transaction risk scoring + sanction screening (Transaction Monitoring API) |

## Setup

### 1. Install dependencies
```bash
pip install requests python-dotenv
```

### 2. Configure Providers in `.env`
In the project root (`/Users/user/Documents/Mt5boomcrash/.env`), set:

```env
# ── Didit Compliance API ──────────────────────────────────────────────────────
DIDIT_API_KEY=your_didit_key_here

# ── CirclesCheck API ──────────────────────────────────────────────────────────
CIRCLESCHECK_API_KEY=cc_test_your_circlescheck_key_here

# Set to 'didit' or 'circlescheck' to switch active provider
AML_PROVIDER=circlescheck
```

## Running Tests

The scripts automatically load the adapter specified by `AML_PROVIDER` in `.env`.

```bash
cd /Users/user/Documents/Mt5boomcrash/test_aml

# Run AML person/company screening
python test_aml_screening.py

# Run Bank transaction sanction list check
python test_bank_sanction.py
```

## Supported Providers

### 1. CirclesCheck (`circlescheck`)
- **API**: https://api.circlescheck.com/api/v1
- **Keys**: Starts with `cc_test_` (free mock data) or `cc_live_` (production).
- Supports both `screenings` (person/business) and `transactions`.

### 2. Didit (`didit`)
- **API**: https://verification.didit.me/v3
- **Keys**: Available from [business.didit.me](https://business.didit.me).
- Free tier: 500 checks/month.

## Output
Each run outputs a formatted console summary and saves the raw JSON responses from the provider alongside the scripts:
- `aml_result_<vendor_data>.json`
- `sanction_result_<txn_id>.json`
