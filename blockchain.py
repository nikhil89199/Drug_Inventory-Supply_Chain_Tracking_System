"""
blockchain.py — Core blockchain engine for drug supply chain tracking.
No external dependencies required.
"""

import hashlib
import json
import time
import uuid
from dataclasses import dataclass, field, asdict
from typing import List, Optional, Dict, Any
from enum import Enum


# ── Status Enum ───────────────────────────────────────────────────────────────

class DrugStatus(str, Enum):
    MANUFACTURED    = "MANUFACTURED"
    QUALITY_CHECKED = "QUALITY_CHECKED"
    IN_TRANSIT      = "IN_TRANSIT"
    AT_WAREHOUSE    = "AT_WAREHOUSE"
    DISPATCHED      = "DISPATCHED"
    DELIVERED       = "DELIVERED"
    RECALLED        = "RECALLED"


# ── Data Models ───────────────────────────────────────────────────────────────

@dataclass
class DrugBatch:
    drug_id:          str
    drug_name:        str
    manufacturer:     str
    batch_number:     str
    manufacture_date: str
    expiry_date:      str
    quantity:         int
    unit:             str = "units"
    composition:      str = ""
    storage_temp:     str = "15–25 °C"


@dataclass
class Transaction:
    tx_id:           str
    drug_id:         str
    action:          DrugStatus
    actor:           str
    actor_role:      str
    location:        str
    timestamp:       float
    notes:           str           = ""
    temperature_log: Optional[float] = None
    previous_tx_id:  Optional[str]   = None
    metadata:        Dict[str, Any]  = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Block:
    index:          int
    timestamp:      float
    transactions:   List[Transaction]
    previous_hash:  str
    nonce:          int  = 0
    hash:           str  = ""

    def compute_hash(self) -> str:
        payload = json.dumps({
            "index":         self.index,
            "timestamp":     self.timestamp,
            "transactions":  [tx.to_dict() for tx in self.transactions],
            "previous_hash": self.previous_hash,
            "nonce":         self.nonce,
        }, sort_keys=True)
        return hashlib.sha256(payload.encode()).hexdigest()

    def mine(self, difficulty: int = 3) -> str:
        target = "0" * difficulty
        while True:
            h = self.compute_hash()
            if h.startswith(target):
                self.hash = h
                return h
            self.nonce += 1


# ── Blockchain ────────────────────────────────────────────────────────────────

class Blockchain:
    DIFFICULTY = 3

    def __init__(self):
        self.chain:                List[Block]         = []
        self.pending_transactions: List[Transaction]   = []
        self.drug_registry:        Dict[str, DrugBatch] = {}
        self._create_genesis_block()

    # ── genesis ───────────────────────────────────────────────────────────────

    def _create_genesis_block(self):
        genesis = Block(index=0, timestamp=time.time(),
                        transactions=[], previous_hash="0" * 64)
        genesis.mine(self.DIFFICULTY)
        self.chain.append(genesis)

    @property
    def last_block(self) -> Block:
        return self.chain[-1]

    # ── drug registration ─────────────────────────────────────────────────────

    def register_drug(self, batch: DrugBatch) -> str:
        if batch.drug_id in self.drug_registry:
            raise ValueError(f"Drug ID {batch.drug_id!r} is already registered.")
        self.drug_registry[batch.drug_id] = batch
        tx = Transaction(
            tx_id=str(uuid.uuid4()), drug_id=batch.drug_id,
            action=DrugStatus.MANUFACTURED, actor=batch.manufacturer,
            actor_role="Manufacturer", location="Manufacturing Plant",
            timestamp=time.time(),
            notes=f"Batch {batch.batch_number} registered — {batch.quantity} {batch.unit}",
            metadata=asdict(batch),
        )
        self.pending_transactions.append(tx)
        self._mine_pending()
        return batch.drug_id

    # ── supply chain transaction ───────────────────────────────────────────────

    def add_transaction(
        self,
        drug_id:         str,
        action:          DrugStatus,
        actor:           str,
        actor_role:      str,
        location:        str,
        notes:           str            = "",
        temperature_log: Optional[float] = None,
        metadata:        Optional[dict]  = None,
    ) -> str:
        if drug_id not in self.drug_registry:
            raise ValueError(f"Drug ID {drug_id!r} not found.")
        history       = self.get_drug_history(drug_id)
        prev_tx_id    = history[-1].tx_id if history else None
        tx = Transaction(
            tx_id=str(uuid.uuid4()), drug_id=drug_id,
            action=action, actor=actor, actor_role=actor_role,
            location=location, timestamp=time.time(),
            notes=notes, temperature_log=temperature_log,
            previous_tx_id=prev_tx_id, metadata=metadata or {},
        )
        self.pending_transactions.append(tx)
        self._mine_pending()
        return tx.tx_id

    # ── mining ────────────────────────────────────────────────────────────────

    def _mine_pending(self) -> Optional[Block]:
        if not self.pending_transactions:
            return None
        block = Block(
            index=len(self.chain),
            timestamp=time.time(),
            transactions=self.pending_transactions.copy(),
            previous_hash=self.last_block.hash,
        )
        block.mine(self.DIFFICULTY)
        self.chain.append(block)
        self.pending_transactions.clear()
        return block

    # ── query helpers ─────────────────────────────────────────────────────────

    def get_drug_history(self, drug_id: str) -> List[Transaction]:
        txs = [tx for block in self.chain for tx in block.transactions
               if tx.drug_id == drug_id]
        return sorted(txs, key=lambda t: t.timestamp)

    def get_drug_status(self, drug_id: str) -> Optional[DrugStatus]:
        h = self.get_drug_history(drug_id)
        return h[-1].action if h else None

    def verify_chain(self) -> bool:
        for i in range(1, len(self.chain)):
            curr, prev = self.chain[i], self.chain[i - 1]
            if curr.hash != curr.compute_hash():
                return False
            if curr.previous_hash != prev.hash:
                return False
        return True

    def search_drugs(self, query: str) -> List[DrugBatch]:
        q = query.lower()
        return [b for b in self.drug_registry.values()
                if q in b.drug_name.lower() or q in b.drug_id.lower()
                or q in b.batch_number.lower() or q in b.manufacturer.lower()]

    def get_stats(self) -> Dict[str, Any]:
        all_txs = [tx for block in self.chain for tx in block.transactions]
        dist: Dict[str, int] = {}
        for tx in all_txs:
            dist[tx.action] = dist.get(tx.action, 0) + 1
        return {
            "total_blocks":       len(self.chain),
            "total_drugs":        len(self.drug_registry),
            "total_transactions": len(all_txs),
            "chain_valid":        self.verify_chain(),
            "status_distribution": dist,
        }
