import logging
import datetime
import uuid
import hashlib
import json
import os
from pathlib import Path
from typing import Dict, Any, List, Optional
from enum import Enum
from cryptography.hazmat.primitives.asymmetric import ed25519
from cryptography.hazmat.primitives import serialization

logger = logging.getLogger(__name__)


def key_for(name: str, user: Any = None, ledgers: Optional[Dict[str, Any]] = None) -> str:
    """Review 2 of W2707 - THE LEDGER IS KEPT PER NAME, AND A WALLET IS ITS ACCOUNT'S. An account given a name removed
    before the names' history was kept (W1711) was answered the earlier person's balance and spent it. The key a
    signed-in person's own wallet is kept under: the name, while no ledger is kept under it or the one kept was opened
    by their account (auth/owner_ids.py's rule over the name and the ledger's created_at); else the name with a digest
    of their account's id (owner_ids.name_keyed_suffix): the earlier ledger is kept, answered to no one but an
    administrator, never spent. Anyone else (sign-in off, an administrator naming another's wallet): the name, as
    before. While the stores cannot be read whole: 503, nothing read or spent."""
    from agentic_core.auth.core import auth_enabled
    if not auth_enabled() or not isinstance(user, dict) or user.get("username") != name:
        return name
    from agentic_core.auth import owner_ids as _oi
    uid = _oi.account_id_of(user)
    if not uid:
        return name
    held = ledgers if isinstance(ledgers, dict) else {}
    if name + _oi.acct_key(uid) in held:
        return name + _oi.acct_key(uid)
    kept = held.get(name)
    try:
        return name + _oi.name_keyed_suffix(name, uid, kept, kept.get("created_at") if isinstance(kept, dict) else None)
    except _oi.Unread:
        from fastapi import HTTPException
        raise HTTPException(status_code=503, detail=(
            "The users store or the names' history could not be read whole, so whose this wallet is was not decided: "
            "nothing was read or spent.")) from None

class UserTier(Enum):
    FREE = "FREE"
    PRO = "PRO"
    ENTERPRISE = "ENTERPRISE"

class TokenLedger:
    """
    ARTICLE 591-595: Tokenisation & Tiered Pricing Infrastructure.
    Manages Workstation Tokens (WST) and usage tracking with a robust, cryptographically signed database ledger.
    Includes Merkle-tree style hashing for transaction history and non-repudiation.
    """
    def __init__(self):
        self.ledgers: Dict[str, Dict[str, Any]] = {}
        self.transactions: List[Dict[str, Any]] = []
        self._default_allowances = {
            UserTier.FREE: 1000,
            UserTier.PRO: 50000,
            UserTier.ENTERPRISE: 1000000
        }
        self._snapshot_path = Path(os.getenv("DATA_DIR", "data")) / "token_ledger_snapshot.json"
        # Generate a system private key for signing transactions (simulating a central mint/validator)
        self._system_private_key = ed25519.Ed25519PrivateKey.generate()
        self._system_public_key = self._system_private_key.public_key()
        self.last_tx_hash = hashlib.sha256(b"GENESIS").hexdigest()
        #  G156 (FU-3453) - THE SALES A DEBIT NAMED AND NO RECEIPT HAS CLOSED YET, by receipt id. A sale is written here in
        #  the SAME write as its debit (consume_tokens' `sale`) and taken out in the same write as its refund
        #  (credit_tokens' `closes`) or once its receipt is on disk (close_sale). So whatever kills the process, this
        #  file says whether the buyer was charged and for what; api/marketplace.py recover_sales settles each one once.
        self.open_sales: Dict[str, Dict[str, Any]] = {}
        #  G193 (FU-3554) - the finished sales whose charge a person's approval gave back, by receipt id
        self.reversed_sales: Dict[str, Dict[str, Any]] = {}
        self.load_error: Optional[str] = None
        self._load_snapshot()

    def _load_snapshot(self):
        """Restore balances/tiers from disk on boot."""
        try:
            if self._snapshot_path.exists():
                data = json.loads(self._snapshot_path.read_text())
                for uid, rec in data.get("ledgers", {}).items():
                    tier = UserTier(rec.get("tier", "FREE"))
                    self.ledgers[uid] = {
                        "balance": rec.get("balance", 0.0),
                        "tier": tier,
                        "total_consumed": rec.get("total_consumed", 0.0),
                        "last_refill": rec.get("last_refill", datetime.datetime.now().isoformat()),
                        "created_at": rec.get("created_at", datetime.datetime.now().isoformat()),
                        "public_key": rec.get("public_key", ""),
                        **({"wallet_id": rec["wallet_id"]} if rec.get("wallet_id") else {}),
                    }
                self.reversed_sales = {str(k): dict(v) for k, v in (data.get("reversed_sales") or {}).items()}
                self.last_tx_hash = data.get("last_tx_hash", self.last_tx_hash)
                self.open_sales = {str(k): dict(v) for k, v in (data.get("open_sales") or {}).items()}
        except Exception as exc:
            #  W3201 (review) - AN UNREADABLE WALLET STORE IS NOT AN EMPTY ONE. Read as empty, the next purchase gave
            #  the buyer a fresh allowance and the snapshot written after it held that one wallet alone, replacing
            #  every other balance. Now nothing is read as a balance and every write is refused (_save_snapshot).
            self.ledgers = {}
            self.open_sales = {}
            self.load_error = f"{type(exc).__name__}: {str(exc)[:160]}"
            logger.error("TokenLedger: could not load snapshot (every write refused): %s", exc)

    def repair_note(self) -> str:
        """W3201 (review 2) - THE WAY BACK from an unreadable wallet store, said wherever it is refused. Nothing in the
        app deletes, resets or rewrites the file: every write stays refused until a person repairs it (or puts back a
        good copy) at this path. No state is cached - the next request constructs a fresh TokenLedger and reads the
        file again, so a repaired store is used at once, with no restart."""
        return (f"The wallet store at {self._snapshot_path} was left exactly as it is: nothing was deleted, reset or "
                "written. Repair it (or put back a good copy) at that path; the next request reads it again, with no "
                "restart. Until then no balance is read and nothing is spent")

    def _save_snapshot(self):
        """Persist balances/tiers to disk after any mutation."""
        if self.load_error:
            from agentic_core.config import StoreUnavailable
            raise StoreUnavailable(self._snapshot_path, self.load_error)
        try:
            self._snapshot_path.parent.mkdir(parents=True, exist_ok=True)
            serializable = {
                uid: {
                    "balance": rec["balance"],
                    "tier": rec["tier"].value if isinstance(rec["tier"], UserTier) else rec["tier"],
                    "total_consumed": rec["total_consumed"],
                    "last_refill": rec["last_refill"],
                    "created_at": rec["created_at"],
                    "public_key": rec.get("public_key", ""),
                    **({"wallet_id": rec["wallet_id"]} if rec.get("wallet_id") else {}),
                }
                for uid, rec in self.ledgers.items()
            }
            # §12 (W348) — ATOMIC + LOUD: the balance snapshot is money-shaped (virtual WST) —
            # a torn write or a silently-swallowed failure loses charges (audit: 17 confirmed
            # sales, ONE charge persisted). atomic_write_json + re-raise; callers holding the
            # purchase lock decide how to surface it.
            from agentic_core.config import atomic_write_json
            atomic_write_json(self._snapshot_path,
                              {"ledgers": serializable, "last_tx_hash": self.last_tx_hash,
                               **({"open_sales": self.open_sales} if self.open_sales else {}),
                               **({"reversed_sales": self.reversed_sales} if self.reversed_sales else {})})
        except Exception as exc:
            logger.error("TokenLedger: snapshot persistence FAILED: %s", exc)
            raise

    def initialize_user(self, user_id: str, tier: UserTier = UserTier.FREE, airdrop_bonus: float = 100.0):
        if user_id not in self.ledgers:
            # In a real system, each user would have their own keypair
            user_private_key = ed25519.Ed25519PrivateKey.generate()
            user_public_key = user_private_key.public_key()

            initial_balance = self._default_allowances[tier] + airdrop_bonus

            self.ledgers[user_id] = {
                "balance": initial_balance,
                "tier": tier,
                "total_consumed": 0,
                "last_refill": datetime.datetime.now().isoformat(),
                "created_at": datetime.datetime.now().isoformat(),
                "public_key": user_public_key.public_bytes(
                    encoding=serialization.Encoding.Raw,
                    format=serialization.PublicFormat.Raw
                ).hex()
            }
            logger.info(f"TokenLedger: Initialized user {user_id} with {tier.value} tier and cryptographic identity.")
            self._save_snapshot()

    def wallet_id(self, user_id: str) -> str:
        """G193 (FU-3554) - the wallet's own id, made once at random: a receipt names it, and never the person by it. Kept by the next
        write (the debit it is asked for)."""
        return self.ledgers[user_id].setdefault("wallet_id", "w-" + uuid.uuid4().hex[:16])

    def reverse_sale(self, receipt_id: str, wallet_id: str, amount: float, cca_id: str) -> bool:
        """The charge of a finished sale given back once, in the same write as the row that says so. False: it was given back before.
        LookupError: no wallet bears that id now."""
        if str(receipt_id) in self.reversed_sales:
            return False
        key = next((k for k, v in self.ledgers.items() if v.get("wallet_id") == wallet_id), None) if wallet_id else None
        if key is None:
            raise LookupError("the wallet that was charged is not there now")
        self.reversed_sales[str(receipt_id)] = {"amount_wst": amount, "cca_id": cca_id, "books": False,
                                                "at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
        self.ledgers[key]["total_consumed"] = round(self.ledgers[key]["total_consumed"] - amount, 6)
        self.credit_now(key, amount, f"reversal of the sale {receipt_id}")
        return True

    def consume_tokens(self, user_id: str, amount: float, activity: str,
                       sale: Optional[Dict[str, Any]] = None) -> bool:
        """`sale` (G156): the sale this debit is for, {"receipt": {"receipt_id": ...}, ...}, kept as open in the same
        write as the debit until its receipt closes it or a refund does."""
        if user_id not in self.ledgers:
            self.initialize_user(user_id)

        ledger = self.ledgers[user_id]
        if ledger["balance"] < amount:
            logger.warning(f"TokenLedger: Insufficient balance for user {user_id}. Required: {amount}, Available: {ledger['balance']}")
            return False

        ledger["balance"] -= amount
        ledger["total_consumed"] += amount
        if sale is not None:
            self.open_sales[str(sale["receipt"]["receipt_id"])] = {**sale, "payer_key": user_id, "amount_wst": amount}

        tx_data = {
            "user_id": user_id,
            "amount": -amount,
            "activity": activity,
            "timestamp": datetime.datetime.now().isoformat(),
            "prev_hash": self.last_tx_hash
        }

        # Sign the transaction
        tx_json = json.dumps(tx_data, sort_keys=True).encode()
        signature = self._system_private_key.sign(tx_json)

        # Calculate new hash (Merkle-link)
        new_hash = hashlib.sha256(tx_json + signature).hexdigest()
        self.last_tx_hash = new_hash

        transaction = {
            "tx_id": str(uuid.uuid4()),
            "data": tx_data,
            "signature": signature.hex(),
            "hash": new_hash
        }

        self.transactions.append(transaction)
        logger.info(f"TokenLedger: User {user_id} consumed {amount} WST. TX Hash: {new_hash[:10]}...")
        self._save_snapshot()
        return True

    def mint(self, to_user: str, amount: float, reason: str = "Admin Minting") -> bool:
        """ARTICLE 591: Administrative minting of tokens."""
        if to_user not in self.ledgers:
            self.initialize_user(to_user)

        self.ledgers[to_user]["balance"] += amount

        tx_data = {
            "to": to_user,
            "amount": amount,
            "activity": reason,
            "timestamp": datetime.datetime.now().isoformat(),
            "prev_hash": self.last_tx_hash,
            "type": "mint"
        }

        tx_json = json.dumps(tx_data, sort_keys=True).encode()
        signature = self._system_private_key.sign(tx_json)
        new_hash = hashlib.sha256(tx_json + signature).hexdigest()
        self.last_tx_hash = new_hash

        self.transactions.append({
            "tx_id": str(uuid.uuid4()),
            "data": tx_data,
            "signature": signature.hex(),
            "hash": new_hash
        })
        logger.info(f"TokenLedger: Minted {amount} WST for {to_user}. Hash: {new_hash[:10]}...")
        self._save_snapshot()
        return True

    async def deduct_tokens(self, user_id: str, amount: float, reason: str) -> bool:
        """Alias for consume_tokens to match ReasoningGate expectations."""
        return self.consume_tokens(user_id, amount, reason)

    def close_sale(self, receipt_id: str) -> None:
        """G156 - the sale's receipt is on disk: it is open no longer. Moves nothing."""
        if self.open_sales.pop(str(receipt_id), None) is not None:
            self._save_snapshot()

    async def credit_tokens(self, user_id: str, amount: float, reason: str, closes: Optional[str] = None):
        """credit_now, for a caller that awaits it."""
        self.credit_now(user_id, amount, reason, closes=closes)

    def credit_now(self, user_id: str, amount: float, reason: str, closes: Optional[str] = None) -> None:
        """`closes` (G156): the open sale this credit refunds, taken out in the same write as the credit. A sale that is
        not open any more was settled already, so nothing is credited a second time."""
        if closes is not None and str(closes) not in self.open_sales:
            return
        if user_id not in self.ledgers:
            self.initialize_user(user_id)
        ledger = self.ledgers[user_id]
        ledger["balance"] += amount
        if closes is not None:
            del self.open_sales[str(closes)]
            #  second review of G156 - the sale did not happen, so the wallet has not consumed it: its balance and what it
            #  consumed sum to what it was given again (they summed to more by every such refund)
            ledger["total_consumed"] = round(ledger["total_consumed"] - amount, 6)

        tx_data = {
            "user_id": user_id,
            "amount": amount,
            "activity": reason,
            "timestamp": datetime.datetime.now().isoformat(),
            "prev_hash": self.last_tx_hash
        }

        tx_json = json.dumps(tx_data, sort_keys=True).encode()
        signature = self._system_private_key.sign(tx_json)
        new_hash = hashlib.sha256(tx_json + signature).hexdigest()
        self.last_tx_hash = new_hash

        self.transactions.append({
            "tx_id": str(uuid.uuid4()),
            "data": tx_data,
            "signature": signature.hex(),
            "hash": new_hash
        })
        self._save_snapshot()

    def transfer(self, from_user: str, to_user: str, amount: float, reason: str = "P2P Transfer") -> bool:
        """ARTICLE 626: Secure token transfer between users."""
        if from_user not in self.ledgers or to_user not in self.ledgers:
            return False

        if self.ledgers[from_user]["balance"] < amount:
            return False

        self.ledgers[from_user]["balance"] -= amount
        self.ledgers[to_user]["balance"] += amount

        tx_data = {
            "from": from_user,
            "to": to_user,
            "amount": amount,
            "activity": reason,
            "timestamp": datetime.datetime.now().isoformat(),
            "prev_hash": self.last_tx_hash
        }

        tx_json = json.dumps(tx_data, sort_keys=True).encode()
        signature = self._system_private_key.sign(tx_json)
        new_hash = hashlib.sha256(tx_json + signature).hexdigest()
        self.last_tx_hash = new_hash

        self.transactions.append({
            "tx_id": str(uuid.uuid4()),
            "data": tx_data,
            "signature": signature.hex(),
            "hash": new_hash
        })
        self._save_snapshot()
        return True

    def get_ledger_report(self, user_id: str) -> Dict[str, Any]:
        if user_id not in self.ledgers:
            return {"error": "User not found"}

        ledger = self.ledgers[user_id]
        # Transactions where user is sender or receiver
        user_txs = [
            tx for tx in self.transactions
            if tx["data"].get("user_id") == user_id or tx["data"].get("from") == user_id or tx["data"].get("to") == user_id
        ]

        return {
            "user_id": user_id,
            "balance": ledger["balance"],
            "tier": ledger["tier"].value,
            "total_consumed": ledger["total_consumed"],
            "public_key": ledger["public_key"],
            "transaction_count": len(user_txs),
            "recent_transactions": user_txs[-10:],
            "system_integrity_hash": self.last_tx_hash
        }

    def verify_transaction(self, tx: Dict[str, Any]) -> bool:
        """Verify the signature of a transaction."""
        try:
            tx_json = json.dumps(tx["data"], sort_keys=True).encode()
            signature = bytes.fromhex(tx["signature"])
            self._system_public_key.verify(signature, tx_json)
            return True
        except Exception:
            return False
