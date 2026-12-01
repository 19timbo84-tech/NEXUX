import hashlib, pytest
from uvm_foundation_store import FoundationStore, FoundationStoreError

def test_register_and_sha():
    s = FoundationStore()
    sha = s.register("cap.a", {"x": 1}, "DECLARED", "READ")
    assert sha == hashlib.sha256(b'{"x":1}').hexdigest()

def test_maturity_cap_doctrine():
    s = FoundationStore()
    with pytest.raises(FoundationStoreError):
        s.register("cap.b", {}, "INDEPENDENTLY_REPRODUCED", "READ")

def test_link_unknown_fails():
    s = FoundationStore()
    s.register("cap.a", {}, "DECLARED", "READ")
    with pytest.raises(FoundationStoreError):
        s.link("cap.a", "cap.ghost")

def test_promotion_blocked_below_5_chains():
    s = FoundationStore()
    s.register("cap.c", {}, "EXECUTED", "SENSITIVE")
    s.add_evidence("cap.c", "unit_test:pytest", hashlib.sha256(b"e1").hexdigest())
    blockers = s.promotion_blocked("cap.c")
    assert any("insuffisantes" in b for b in blockers)

def test_topological_order_and_cycle():
    s = FoundationStore()
    for cid in ("a", "b", "c"):
        s.register(cid, {}, "DECLARED", "READ")
    s.link("a", "b"); s.link("b", "c")
    assert s.topological_order() == ["a", "b", "c"]
    s.link("c", "a")
    with pytest.raises(FoundationStoreError):
        s.topological_order()

def test_seal_deterministic():
    s1, s2 = FoundationStore(), FoundationStore()
    for st in (s1, s2):
        st.register("cap.z", {"k": "v"}, "COMPILED", "REVERSIBLE")
    assert s1.seal() == s2.seal()
