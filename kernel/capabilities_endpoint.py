# Endpoint à intégrer dans UVM_KERNEL_app.py — expose le registre pour EvidenceConsole et truth-client.
# Statut cible : UNIT_TEST après premier run.
import os
from fastapi import HTTPException
from uvm_foundation_store import FoundationStore

STORE_PATH = os.environ.get("UVM_FOUNDATION_STORE", "uvm_foundation.sqlite3")


@app.get("/capabilities")
def list_capabilities():
    """Statuts doctrine : refus-par-défaut si le store n'existe pas."""
    if not os.path.exists(STORE_PATH):
        raise HTTPException(503, "FoundationStore absent : aucun statut émis")
    store = FoundationStore(STORE_PATH)
    out = []
    for cid, spec, sha, mat, risk in store.conn.execute(
        "SELECT id, spec, sha256, maturity, risk_level FROM capabilities ORDER BY id"
    ):
        out.append({
            "id": cid,
            "maturity": mat,
            "risk_level": risk,
            "sha256": sha,
            "evidence_chains": store.evidence_chains(cid),
            "promotion_blockers": store.promotion_blocked(cid),
        })
    return {"capabilities": out, "seal": store.seal()}
