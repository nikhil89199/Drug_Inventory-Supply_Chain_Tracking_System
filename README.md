# RxChain — Drug Inventory & Blockchain Supply Chain Tracker

A self-contained drug supply chain tracking system built on a pure-Python
blockchain with a Flask REST API and a minimalist single-file HTML dashboard.

---

## File Structure

```
rxchain/
├── blockchain.py     Core blockchain engine (blocks, mining, transactions)
├── app.py            Flask REST API — 8 endpoints, demo data auto-seeded
├── index.html        Single-file frontend dashboard (no framework)
├── requirements.txt  Flask + flask-cors
└── README.md
```

---

## Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Start the API server
python app.py
#  → http://127.0.0.1:5000

# 3. Open the dashboard
#  Double-click index.html (or serve it with any static server)
```

---

## API Reference

| Method | Route                             | Description                          |
|--------|-----------------------------------|--------------------------------------|
| GET    | /api/stats                        | Chain stats & status distribution    |
| GET    | /api/drugs                        | List all drugs (`?q=` for search)    |
| POST   | /api/drugs                        | Register new drug batch              |
| GET    | /api/drugs/:id                    | Drug detail + full history           |
| POST   | /api/drugs/:id/transaction        | Add supply chain event               |
| GET    | /api/chain                        | Full blockchain                      |
| GET    | /api/verify                       | Verify chain integrity               |
| GET    | /api/statuses                     | Available DrugStatus values          |

---

## Supply Chain Flow

```
MANUFACTURED
     │
     ▼
QUALITY_CHECKED
     │
     ▼
IN_TRANSIT
     │
     ▼
AT_WAREHOUSE
     │
     ▼
DISPATCHED
     │
     ▼
DELIVERED

(RECALLED can be triggered from any stage)
```

---

## Blockchain Design

- **Hashing** — SHA-256
- **Proof of Work** — Difficulty 3 (hash must start with `000`)
- **Tamper detection** — `GET /api/verify` recomputes every block hash and
  checks the previous-hash chain
- **Transaction linkage** — each `Transaction` stores `previous_tx_id` so the
  per-drug history is itself a linked list

---

## Demo Data (Auto-Seeded on Startup)

| Drug ID | Name              | Status        |
|---------|-------------------|---------------|
| DRG-001 | Amoxicillin 500mg | DELIVERED ✓   |
| DRG-002 | Metformin 850mg   | IN_TRANSIT    |
| DRG-003 | Atorvastatin 20mg | RECALLED ⚠    |
| DRG-004 | Paracetamol 500mg | AT_WAREHOUSE  |
