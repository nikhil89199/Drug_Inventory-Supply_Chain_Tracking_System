"""
app.py — Flask REST API for RxChain drug supply chain tracker.

Run:
    pip install flask flask-cors
    python app.py
    → http://127.0.0.1:5000
"""

import uuid
from flask import Flask, request, jsonify
from flask_cors import CORS

from blockchain import Blockchain, DrugBatch, DrugStatus

app = Flask(__name__)
CORS(app)

# ── Singleton blockchain ───────────────────────────────────────────────────────
bc = Blockchain()


# ── Demo seed ─────────────────────────────────────────────────────────────────

def _seed():
    batches = [
        DrugBatch("DRG-001", "Amoxicillin 500mg",  "PharmaCorp Ltd",     "B2024-001",
                  "2024-01-15", "2027-01-15", 5000, "capsules",
                  "Amoxicillin Trihydrate", "15–25 °C"),
        DrugBatch("DRG-002", "Metformin 850mg",    "BioMed Industries",  "B2024-042",
                  "2024-03-01", "2027-03-01", 10000, "tablets",
                  "Metformin Hydrochloride", "15–30 °C"),
        DrugBatch("DRG-003", "Atorvastatin 20mg",  "GlobalPharma Inc",   "B2024-089",
                  "2024-06-10", "2026-06-10", 8000, "tablets",
                  "Atorvastatin Calcium", "20–25 °C"),
        DrugBatch("DRG-004", "Paracetamol 500mg",  "MedixLabs",          "B2024-201",
                  "2024-09-01", "2026-09-01", 20000, "tablets",
                  "Paracetamol", "Below 30 °C"),
    ]
    for b in batches:
        bc.register_drug(b)

    # DRG-001 — complete journey
    for action, actor, role, loc, note, temp in [
        (DrugStatus.QUALITY_CHECKED, "QA Labs India",    "QA Inspector",  "Mumbai QA Lab",     "All parameters within spec", 22.4),
        (DrugStatus.IN_TRANSIT,      "LogiTrans Pvt",    "Logistics",     "Mumbai → Delhi",    "Cold-chain truck dispatched", 19.8),
        (DrugStatus.AT_WAREHOUSE,    "NorthStore Delhi", "Warehouse Mgr", "Delhi Warehouse",   "Received and stored correctly", 21.0),
        (DrugStatus.DISPATCHED,      "NorthStore Delhi", "Distributor",   "Delhi → Bangalore", "Local delivery initiated", 23.1),
        (DrugStatus.DELIVERED,       "Apollo Pharmacy",  "Pharmacist",    "Bangalore, MG Rd",  "Delivered to retail shelf", 22.5),
    ]:
        bc.add_transaction("DRG-001", action, actor, role, loc, note, temp)

    # DRG-002 — in transit
    bc.add_transaction("DRG-002", DrugStatus.QUALITY_CHECKED, "QA Labs India", "QA Inspector", "Hyderabad Lab", "QC passed — batch certified", 20.1)
    bc.add_transaction("DRG-002", DrugStatus.IN_TRANSIT,      "FastShip Ltd",  "Logistics",    "Hyderabad → Chennai", "En route, ETA 2 days", 21.3)

    # DRG-003 — recalled
    bc.add_transaction("DRG-003", DrugStatus.QUALITY_CHECKED, "QA Labs India",   "QA Inspector", "Pune Lab",   "QC passed", 22.0)
    bc.add_transaction("DRG-003", DrugStatus.RECALLED,        "GlobalPharma Inc","Manufacturer", "Nationwide", "Voluntary recall — packaging defect detected", None)

    # DRG-004 — at warehouse
    bc.add_transaction("DRG-004", DrugStatus.QUALITY_CHECKED, "CertLab Mumbai",  "QA Inspector", "Mumbai Lab",      "Certified — no issues", 24.0)
    bc.add_transaction("DRG-004", DrugStatus.IN_TRANSIT,      "SafeShip Co",     "Logistics",    "Mumbai → Pune",   "Dispatched via refrigerated van", 22.0)
    bc.add_transaction("DRG-004", DrugStatus.AT_WAREHOUSE,    "PuneStore Hub",   "Warehouse Mgr","Pune Warehouse",  "In storage, inventory updated", 23.5)

_seed()


# ── Routes ────────────────────────────────────────────────────────────────────

@app.route("/api/stats")
def get_stats():
    return jsonify(bc.get_stats())


@app.route("/api/drugs", methods=["GET"])
def list_drugs():
    q     = request.args.get("q", "").strip()
    drugs = bc.search_drugs(q) if q else list(bc.drug_registry.values())
    return jsonify([{**d.__dict__, "current_status": bc.get_drug_status(d.drug_id)}
                    for d in drugs])


@app.route("/api/drugs", methods=["POST"])
def register_drug():
    data = request.json or {}
    for f in ("drug_name", "manufacturer", "batch_number",
              "manufacture_date", "expiry_date", "quantity"):
        if f not in data:
            return jsonify({"error": f"Missing required field: {f}"}), 400

    drug_id = "DRG-" + str(uuid.uuid4())[:6].upper()
    batch   = DrugBatch(
        drug_id=drug_id,
        drug_name=data["drug_name"],
        manufacturer=data["manufacturer"],
        batch_number=data["batch_number"],
        manufacture_date=data["manufacture_date"],
        expiry_date=data["expiry_date"],
        quantity=int(data["quantity"]),
        unit=data.get("unit", "units"),
        composition=data.get("composition", ""),
        storage_temp=data.get("storage_temp", "15–25 °C"),
    )
    try:
        bc.register_drug(batch)
        return jsonify({"drug_id": drug_id,
                        "message": "Drug batch registered and mined to blockchain."}), 201
    except ValueError as e:
        return jsonify({"error": str(e)}), 409


@app.route("/api/drugs/<drug_id>", methods=["GET"])
def get_drug(drug_id):
    if drug_id not in bc.drug_registry:
        return jsonify({"error": "Drug not found."}), 404
    history = bc.get_drug_history(drug_id)
    return jsonify({
        "batch":          bc.drug_registry[drug_id].__dict__,
        "current_status": bc.get_drug_status(drug_id),
        "history":        [tx.to_dict() for tx in history],
    })


@app.route("/api/drugs/<drug_id>/transaction", methods=["POST"])
def add_transaction(drug_id):
    data = request.json or {}
    for f in ("action", "actor", "actor_role", "location"):
        if f not in data:
            return jsonify({"error": f"Missing required field: {f}"}), 400
    try:
        action = DrugStatus(data["action"])
    except ValueError:
        return jsonify({"error": f"Invalid action. Valid: {[s.value for s in DrugStatus]}"}), 400

    try:
        tx_id = bc.add_transaction(
            drug_id=drug_id, action=action,
            actor=data["actor"], actor_role=data["actor_role"],
            location=data["location"], notes=data.get("notes", ""),
            temperature_log=data.get("temperature_log"),
            metadata=data.get("metadata", {}),
        )
        return jsonify({"tx_id": tx_id, "message": "Transaction recorded and mined."})
    except ValueError as e:
        return jsonify({"error": str(e)}), 404


@app.route("/api/chain", methods=["GET"])
def get_chain():
    return jsonify({
        "length": len(bc.chain),
        "chain": [{
            "index":         b.index,
            "timestamp":     b.timestamp,
            "hash":          b.hash,
            "previous_hash": b.previous_hash,
            "nonce":         b.nonce,
            "tx_count":      len(b.transactions),
            "transactions":  [tx.to_dict() for tx in b.transactions],
        } for b in bc.chain],
    })


@app.route("/api/verify", methods=["GET"])
def verify():
    valid = bc.verify_chain()
    return jsonify({"valid": valid,
                    "message": "Chain integrity confirmed." if valid
                               else "⚠ Chain has been tampered with!"})


@app.route("/api/statuses", methods=["GET"])
def get_statuses():
    return jsonify([s.value for s in DrugStatus])


# ── Entry ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("\n" + "═" * 52)
    print("  RxChain — Drug Blockchain Supply Chain API")
    print("  http://127.0.0.1:5000")
    print("  Open index.html in your browser to use the UI")
    print("═" * 52 + "\n")
    app.run(debug=True, port=5000)
