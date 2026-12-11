import logging
from typing import Dict, Any, List, Optional
import json
import hashlib
import time
import os

#  W1156 - a block is appended when it carries the four fields this ledger writes into it. That is a check of
#  the ledger's own shape and of nothing else: no standard is read or met here. A 'compliance' class stood
#  here, whose report stated VALIDATED as a constant for a standard nobody read; it is archived.
#  W1764 (FU-1297) - schema 2: a block holds what its mutation changed (changed), never the genome; the genome is the
#  blocks replayed in order.
#  Review 1 of M15: each block also holds its own hash (block_hash), so the newest block, which no later block's
#  previous_hash covers yet, is checked when the ledger is read as well.
_LEDGER_FIELDS = ("timestamp", "changed", "previous_hash", "zkp_proof", "schema", "block_hash")
SCHEMA = 2
#  said wherever a ledger of the old shape is read: its last block is taken as the genesis of the new ledger
LEGACY_SENTENCE = ("migrated from the old ledger; earlier blocks did not record the genome as it stood")
LEGACY_UNCHECKED = ("the old ledger's blocks are not chain-checked: each held the genome as one dictionary shared "
                    "with every later block, so their recorded hashes cannot match what is written; the old file is "
                    "kept as it was, beside the new ledger, and is never rewritten")


class LedgerBroken(ValueError):
    """W1764 - a ledger whose chain does not hold when it is read. It is refused, never repaired."""

logger = logging.getLogger(__name__)


def _default_ledger_path() -> str:
    """W1158 (FU-1294) - the ledger lives under the data root, as everything else the platform writes does (W1138's
    rule). It lived at meta/genome_ledger.json under the working directory: in the release image that is the
    application's folder, which a release replaces; the suite, whose working directory is the checkout, wrote its
    spawns there, and each process that imports the VSB routes read the whole of it back. A ledger left under a
    working directory is not read."""
    from agentic_core.config import data_path
    return str(data_path("meta", "genome_ledger.json"))

class GenomicRegistry:
    """
    ARTICLE DC / IV.C: Blockchain Genomic Registry & Epigenetic Memory.
    Persistent trait memory for the digital organism.
    v129.1: Implements Multi-layered Epigenetic Memory (Layer 0-2).
    """
    def __init__(self, persistence_path: Optional[str] = None):
        self.persistence_path = persistence_path or _default_ledger_path()
        self.blocks = []
        self.current_genome = {"traits": {}}
        #  W1764 - what is transcribed and not yet committed; a commit records only this, or what it is handed
        self._pending: Dict[str, Any] = {}
        #  W1764 - how the ledger was read: None, or where its chain broke (the load is refused and nothing written)
        self.refused: Optional[str] = None
        #  W1764 - set when the file at persistence_path holds the old shape: the new ledger is written beside it
        self.legacy: Optional[Dict[str, Any]] = None

        # v129.1 Epigenetic Layers
        self.epigenetic_layers = {
            "layer_0": [], # Short-term (<24h)
            "layer_1": {}, # Long-term (30-90 days)
            "layer_2": {}  # Permanent (Epigenetic/Constitutional)
        }

        self._load()

    def store_epigenetic_pattern(self, pattern_id: str, data: Dict[str, Any], layer: int = 0):
        """ARTICLE IV.C: Distillation of patterns into epigenetic layers."""
        if layer == 0:
            self.epigenetic_layers["layer_0"].append({"id": pattern_id, "data": data, "ts": time.time()})
        elif layer == 1:
            self.epigenetic_layers["layer_1"][pattern_id] = data
        elif layer == 2:
            # Permanent encoding (chromatin-state analog)
            self.epigenetic_layers["layer_2"][pattern_id] = data
            self.reverse_transcribe_trait(f"epigenetic_{pattern_id}", data)

        logger.info(f"GenomicRegistry: Pattern {pattern_id} stored in Layer {layer}")

    def ledger_path(self) -> str:
        """W1764 - where this registry writes its schema-2 ledger: the persistence path, or, where the file there holds
        the old shape, a file beside it (genome_ledger.schema2.json), so the old file is never rewritten."""
        if self.legacy is None:
            return self.persistence_path
        root, ext = os.path.splitext(self.persistence_path)
        return f"{root}.schema2{ext or '.json'}"

    @staticmethod
    def _read_locked(path):
        """PR 478 (Windows CI) - a ledger's bytes, read under the store lock its writers hold. A registry built while
        another process committed opened the file as that commit's os.replace put the new one in place: on Windows
        that open fails (PermissionError) where POSIX hands over the old file or the new, so the registry was refused
        as unreadable and every commit it made after was refused with it. The commit's own read was already under
        the lock (_on_disk); this read at load now is too."""
        from agentic_core.config import store_lock
        with store_lock(path):
            with open(path, 'rb') as f:
                return f.read()

    def _load(self):
        """Loads the genome ledger from persistence. W1764 (FU-1297): a schema-2 ledger is read with its chain checked
        (each block's hash against the next block's previous_hash, from the genesis block on) and the genome is the
        blocks' changes replayed; a break refuses the load, naming the block, and the registry then writes nothing
        (the ledger is not repaired). A ledger of the old shape is read as legacy: its last block's genome is taken as
        a schema-2 genesis block, said as migrated, and its own blocks are not chain-checked (LEGACY_UNCHECKED); the
        old file is kept as it was and the new ledger is written beside it."""
        try:
            if os.path.exists(self.persistence_path):
                raw = self._read_locked(self.persistence_path)
                old = json.loads(raw.decode("utf-8"))
                if not isinstance(old, list):
                    raise LedgerBroken(f"the genome ledger at {self.persistence_path} is not a list of blocks")
                if old and not all(isinstance(b, dict) and b.get("schema") == SCHEMA for b in old):
                    if any(isinstance(b, dict) and b.get("schema") == SCHEMA for b in old):
                        raise LedgerBroken("the genome ledger mixes blocks of the old shape and of schema 2")
                    self.legacy = self._legacy_genesis(old, raw)
            if self.legacy is not None and os.path.exists(self.ledger_path()):
                blocks = json.loads(self._read_locked(self.ledger_path()).decode("utf-8"))
            elif self.legacy is not None:
                blocks = [self.legacy["genesis"]]
            elif os.path.exists(self.persistence_path):
                blocks = old
            else:
                blocks = []
            self.current_genome = {"traits": self.replay(blocks)}
            self.blocks = blocks
        except LedgerBroken as e:
            self.refused = str(e)
            self.blocks = []
            self.current_genome = {"traits": {}}
            logger.error(f"GENOME: the ledger was refused: {e}")
        except Exception as e:
            self.refused = f"the genome ledger could not be read: {type(e).__name__}"
            self.blocks = []
            self.current_genome = {"traits": {}}
            logger.error(f"GENOME: Failed to load ledger: {e}")

    def _legacy_genesis(self, old: List[Any], raw: bytes) -> Dict[str, Any]:
        """W1764 - the old ledger's last block's genome, as the schema-2 genesis block, and what is said of it."""
        last = old[-1] if old else {}
        genotype = last.get("genotype") if isinstance(last, dict) else None
        traits = genotype.get("traits") if isinstance(genotype, dict) else None
        if not isinstance(traits, dict):
            raise LedgerBroken("the old genome ledger's last block holds no genome to migrate")
        genesis = {
            "index": 1,
            "timestamp": last.get("timestamp"),
            "changed": json.loads(json.dumps(traits)),
            "previous_hash": "0",
            "zkp_proof": "migrated",
            "schema": SCHEMA,
            "migrated": {"from": os.path.basename(self.persistence_path), "old_blocks": len(old),
                         "old_sha256": hashlib.sha256(raw).hexdigest(), "basis": LEGACY_SENTENCE},
        }
        genesis["block_hash"] = self._own_hash(genesis)
        return {"genesis": genesis, "old_blocks": len(old), "basis": LEGACY_SENTENCE, "unchecked": LEGACY_UNCHECKED}

    @classmethod
    def replay(cls, blocks: List[Any]) -> Dict[str, Any]:
        """W1764 - the genome as the blocks say it: each block's changes applied in order, the chain checked first
        (LedgerBroken names the block where it breaks)."""
        cls.check_chain(blocks)
        traits: Dict[str, Any] = {}
        for b in blocks:
            traits.update(json.loads(json.dumps(b["changed"])))
        return traits

    @classmethod
    def check_chain(cls, blocks: List[Any]) -> int:
        """W1764 - every block of schema 2, numbered in order, the first after "0" and each block's previous_hash the
        hash of the block before it as written. Answers how many blocks were checked; raises LedgerBroken naming the
        block where the chain breaks."""
        if not isinstance(blocks, list):
            raise LedgerBroken("the genome ledger is not a list of blocks")
        for i, b in enumerate(blocks):
            n = i + 1
            if not isinstance(b, dict) or b.get("schema") != SCHEMA or not all(k in b for k in _LEDGER_FIELDS):
                raise LedgerBroken(f"block {n} of the genome ledger is not a schema-2 block")
            if not isinstance(b.get("changed"), dict) or b.get("index") != n:
                raise LedgerBroken(f"block {n} of the genome ledger is out of order or holds no changes")
            want = "0" if i == 0 else cls._hash_block(blocks[i - 1])
            if b.get("previous_hash") != want:
                raise LedgerBroken(f"the genome ledger's chain breaks between block {n - 1} and block {n}: block "
                                   f"{n - 1} as written is not the block whose hash block {n} holds" if i else
                                   "block 1 of the genome ledger does not start the chain")
        #  review 1 of M15 - each block against its own hash: for every block but the newest, a change is already
        #  caught above by the next block's previous_hash; the newest is caught only here
        for i, b in enumerate(blocks):
            if b.get("block_hash") != cls._own_hash(b):
                raise LedgerBroken(f"block {i + 1} of the genome ledger is not as it was written: it does not match "
                                   f"its own hash (block_hash)" + (", and it is the newest block, which no later "
                                   "block's previous_hash covers" if i == len(blocks) - 1 else ""))
        return len(blocks)

    def reading(self) -> Dict[str, Any]:
        """W1764 - how this registry read its ledger, in words: the blocks, whether the chain was checked, and, for a
        legacy ledger, the sentence and that its blocks were not checked."""
        out: Dict[str, Any] = {"schema": SCHEMA, "path": self.ledger_path(), "blocks": len(self.blocks),
                               "refused": self.refused,
                               "chain_checked": self.refused is None,
                               "chain_basis": (self.refused or "each block's hash was compared with the next block's "
                                               "previous_hash, and each block with its own hash, when the ledger "
                                               "was read")}
        if self.legacy is not None:
            out.update(legacy=True, legacy_basis=self.legacy["basis"], legacy_unchecked=self.legacy["unchecked"],
                       old_ledger=self.persistence_path, old_blocks=self.legacy["old_blocks"])
        else:
            out["legacy"] = False
        return out

    def reverse_transcribe_trait(self, trait_id: str, data: Dict[str, Any]):
        """Transcribes an acquired trait into the current genome registry."""
        logger.info(f"GENOME: Transcribing trait {trait_id}")
        self.current_genome["traits"][trait_id] = data
        self._pending[trait_id] = data

    def commit_mutations(self, auth_proof: str) -> bool:
        """Commits all currently transcribed mutations to the ledger. W1764 - only what was transcribed since the last
        commit: the genome before it is in the blocks already."""
        logger.info(f"GENOME: Committing mutations via {auth_proof}")
        pending = dict(self._pending)
        ok = self.commit_mutation(pending, auth_proof)
        if ok:
            for k in pending:
                self._pending.pop(k, None)
        return ok

    def commit_mutation(self, acquired_traits: Dict[str, Any], zkp_proof: str) -> bool:
        """
        Lamarckian update: reverse-transcribe acquired traits into the genome ledger.
        W1764 (FU-1297) - the block records what this mutation changed (a copy, as it stood), never the genome; its
        previous_hash is the hash of the block before it as written. A ledger refused at its load is never written
        (False), and nothing is kept in memory unless the ledger was written.
        """
        if self.refused is not None:
            logger.error(f"GENOME: not committed, the ledger was refused when read: {self.refused}")
            return False
        try:
            changed = json.loads(json.dumps(acquired_traits))
        except (TypeError, ValueError) as e:
            logger.error(f"GENOME: not committed, the mutation cannot be written: {e}")
            return False
        #  review 1 of M15 - THE FILE IS THE ONE SOURCE. vsb.py and the grand synthesis engine each build a registry
        #  over the same ledger, and each kept its own blocks in memory: a commit from one, written whole, dropped a
        #  block the other had just written (the chain still held, so nothing said so). Each commit now reads the
        #  ledger afresh under its store lock (the W1766 idiom), checks its chain, and appends to what is on disk.
        from agentic_core.config import store_lock
        target = self.ledger_path()
        try:
            with store_lock(target):
                ok, on_disk = self._on_disk()
                if not ok:
                    return False
                block = {
                    "index": len(on_disk) + 1,
                    "timestamp": time.time(),
                    "changed": changed,
                    "previous_hash": self._hash_block(on_disk[-1]) if on_disk else "0",
                    "zkp_proof": zkp_proof,
                    "schema": SCHEMA,
                }
                try:
                    block["block_hash"] = self._own_hash(block)
                except (TypeError, ValueError) as e:     # a proof that cannot be written (W1158's object())
                    logger.error(f"GENOME: not committed, the block cannot be written: {e}")
                    return False
                if not all(field in block for field in _LEDGER_FIELDS):
                    return False
                #  W1158 - True only when the ledger was written: it said True whatever the write did, and the spawn
                #  stream said the genome was encoded on that answer
                if not self._save(on_disk + [block]):
                    return False
        except (OSError, TimeoutError) as e:
            logger.error(f"GENOME: not committed, the ledger's lock was not had: {type(e).__name__}")
            return False
        self.blocks = on_disk + [block]
        traits = self.replay(self.blocks)
        traits.update(json.loads(json.dumps(self._pending)))
        self.current_genome["traits"] = traits
        return True

    def _on_disk(self):
        """Review 1 of M15 - (may the ledger be written, its blocks as they are on disk now, chain checked). No file
        is the blocks this registry starts from (a legacy registry's migrated genesis, or none); a file that cannot be
        read or whose chain breaks is never written over (False), and the registry is refused from then on."""
        target = self.ledger_path()
        if not os.path.exists(target):
            return True, ([self.legacy["genesis"]] if self.legacy is not None else [])
        try:
            with open(target, 'rb') as f:
                blocks = json.loads(f.read().decode("utf-8"))
            self.check_chain(blocks)
            return True, blocks
        except LedgerBroken as e:
            self.refused = str(e)
        except (OSError, ValueError) as e:
            self.refused = f"the genome ledger could not be read: {type(e).__name__}"
        logger.error(f"GENOME: not committed, the ledger on disk was refused: {self.refused}")
        return False, []

    @staticmethod
    def _hash_block(block: Dict[str, Any]) -> str:
        s = json.dumps(block, sort_keys=True).encode()
        return hashlib.sha256(s).hexdigest()

    @classmethod
    def _own_hash(cls, block: Dict[str, Any]) -> str:
        """Review 1 of M15 - a block's hash of itself, every field but block_hash, as written."""
        return cls._hash_block({k: v for k, v in block.items() if k != "block_hash"})

    def _save(self, blocks: Optional[List[Dict[str, Any]]] = None) -> bool:
        """The ledger written whole, in its own folder; True when it was written. W1158 - it made a folder named meta
        in the working directory, outside the try, whatever path the ledger had, and wrote over the ledger in place,
        so a write that failed part-way left a ledger that could not be read. It writes a file beside the ledger and
        puts that in the ledger's place whole, so a failed write leaves the ledger as it stood. W1764 - the blocks
        hold each mutation alone, so the file grows with the commits, not their square; a ledger of the old shape is
        never written over (ledger_path is beside it)."""
        blocks = self.blocks if blocks is None else blocks
        target = self.ledger_path()
        writing = f"{target}.{os.getpid()}.writing"
        try:
            os.makedirs(os.path.dirname(os.path.abspath(target)), exist_ok=True)
            with open(writing, 'w') as f:
                json.dump(blocks, f, indent=2)
            os.replace(writing, target)
            return True
        except Exception as e:
            logger.error(f"GENOME: Failed to save ledger: {e}")
            try:
                os.remove(writing)
            except OSError:
                pass
            return False

    def get_genome_depth(self) -> int:
        return len(self.blocks)
