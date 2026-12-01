"""UVM FoundationStore — store réel pour la fusion XRF, fail-closed.
Statut cible : UNIT_TEST. Remplace tout fixture."""
from __future__ import annotations
import hashlib, json, sqlite3, time
from dataclasses import dataclass

MATURITY_LEVELS = (
    "DECLARED", "IMPLEMENTED", "COMPILED", "EXECUTED",
    "OBSERVED", "REPRODUCIBLE", "ADVERSARIAL_TESTED", "INDEPENDENTLY_REPRODUCED",
)
MAX_ALLOWED_MATURITY = "ADVERSARIAL_TESTED"
_RISK_ORDER = ("READ", "REVERSIBLE", "SENSITIVE", "HIGH_IMPACT")

DDL = """
CREATE TABLE IF NOT EXISTS capabilities(
  id TEXT PRIMARY KEY,
  spec TEXT NOT NULL,
  sha256 TEXT NOT NULL,
  maturity TEXT NOT NULL CHECK(maturity IN ('DECLARED','IMPLEMENTED','COMPILED','EXECUTED','OBSERVED','REPRODUCIBLE','ADVERSARIAL_TESTED','INDEPENDENTLY_REPRODUCED')),
  risk_level TEXT NOT NULL CHECK(risk_level IN ('READ','REVERSIBLE','SENSITIVE','HIGH_IMPACT'))
);
CREATE TABLE IF NOT EXISTS dependencies(
  from_id TEXT NOT NULL REFERENCES capabilities(id),
  to_id   TEXT NOT NULL REFERENCES capabilities(id),
  interface_tag TEXT,
  PRIMARY KEY (from_id, to_id)
);
CREATE TABLE IF NOT EXISTS evidence(
  capability_id TEXT NOT NULL REFERENCES capabilities(id),
  source TEXT NOT NULL,
  sha256 TEXT NOT NULL,
  observed_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS seals(
  sealed_at TEXT PRIMARY KEY,
  digest TEXT NOT NULL,
  n_capabilities INTEGER NOT NULL
);
"""


class FoundationStoreError(Exception):
    pass


@dataclass(frozen=True)
class Capability:
    id: str
    spec: dict
    maturity: str
    risk_level: str


class FoundationStore:
    def __init__(self, path: str = ":memory:"):
        self.conn = sqlite3.connect(path)
        self.conn.executescript(DDL)

    def register(self, cap_id: str, spec: dict, maturity: str, risk_level: str) -> str:
        if maturity not in MATURITY_LEVELS:
            raise FoundationStoreError(f"maturité inconnue: {maturity}")
        if MATURITY_LEVELS.index(maturity) > MATURITY_LEVELS.index(MAX_ALLOWED_MATURITY):
            raise FoundationStoreError(
                "plafond doctrine: INDEPENDENTLY_REPRODUCED exige un vérificateur tiers externe"
            )
        if risk_level not in _RISK_ORDER:
            raise FoundationStoreError(f"niveau de risque inconnu: {risk_level}")
        canonical = json.dumps(spec, sort_keys=True, separators=(",", ":")).encode()
        sha = hashlib.sha256(canonical).hexdigest()
        self.conn.execute(
            "INSERT INTO capabilities(id, spec, sha256, maturity, risk_level) VALUES(?,?,?,?,?)",
            (cap_id, canonical.decode(), sha, maturity, risk_level),
        )
        return sha

    def link(self, from_id: str, to_id: str, interface_tag=None) -> None:
        for cid in (from_id, to_id):
            row = self.conn.execute("SELECT 1 FROM capabilities WHERE id=?", (cid,)).fetchone()
            if not row:
                raise FoundationStoreError(f"capabilité inconnue: {cid}")
        self.conn.execute(
            "INSERT OR REPLACE INTO dependencies(from_id, to_id, interface_tag) VALUES(?,?,?)",
            (from_id, to_id, interface_tag),
        )

    def add_evidence(self, capability_id: str, source: str, blob_sha256: str) -> int:
        self.conn.execute(
            "INSERT INTO evidence(capability_id, source, sha256, observed_at) VALUES(?,?,?,?)",
            (capability_id, source, blob_sha256, time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())),
        )
        return self.evidence_chains(capability_id)

    def evidence_chains(self, capability_id: str) -> int:
        row = self.conn.execute(
            "SELECT COUNT(DISTINCT source) FROM evidence WHERE capability_id=?",
            (capability_id,),
        ).fetchone()
        return row[0]

    def promotion_blocked(self, capability_id: str) -> list:
        blockers = []
        chains = self.evidence_chains(capability_id)
        if chains < 5:
            blockers.append(f"chaînes de preuve insuffisantes: {chains}/5")
        third_party = self.conn.execute(
            "SELECT COUNT(*) FROM evidence WHERE capability_id=? AND source LIKE 'third_party:%'",
            (capability_id,),
        ).fetchone()[0]
        if third_party < 1:
            blockers.append("aucun vérificateur tiers enregistré")
        return blockers

    def seal(self) -> str:
        h = hashlib.sha256()
        for cid, spec, sha, mat, risk in self.conn.execute(
            "SELECT id, spec, sha256, maturity, risk_level FROM capabilities ORDER BY id"
        ):
            h.update(f"{cid}|{spec}|{sha}|{mat}|{risk}\n".encode())
        for a, b, tag in self.conn.execute(
            "SELECT from_id, to_id, interface_tag FROM dependencies ORDER BY from_id, to_id"
        ):
            h.update(f"{a}->{b}|{tag}\n".encode())
        digest = h.hexdigest()
        self.conn.execute(
            "INSERT INTO seals(sealed_at, digest, n_capabilities) VALUES(?,?,?)",
            (time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), digest,
             self.conn.execute("SELECT COUNT(*) FROM capabilities").fetchone()[0]),
        )
        self.conn.commit()
        return digest

    def topological_order(self) -> list:
        indeg = {r[0]: 0 for r in self.conn.execute("SELECT id FROM capabilities")}
        edges = {}
        for a, b in self.conn.execute("SELECT from_id, to_id FROM dependencies"):
            edges.setdefault(a, []).append(b)
            indeg[b] = indeg.get(b, 0) + 1
        queue = sorted(k for k, v in indeg.items() if v == 0)
        order = []
        while queue:
            n = queue.pop(0)
            order.append(n)
            for m in edges.get(n, []):
                indeg[m] -= 1
                if indeg[m] == 0:
                    queue.append(m)
                    queue.sort()
        if len(order) != len(indeg):
            raise FoundationStoreError("cycle détecté dans le graphe de dépendances — refus")
        return order
