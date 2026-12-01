"""Run X-OEF : exécute self-tests, atteste via le kernel, scelle et émet un rapport.
Statut cible : EXECUTED (avec logs horodatés). À lancer quotidiennement."""
import hashlib, json, subprocess, sys, time, urllib.request

KERNEL = "http://127.0.0.1:8741"
TIMESTAMP = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def run(cmd) -> dict:
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    return {"cmd": cmd, "exit_code": p.returncode, "stdout_tail": p.stdout[-2000:], "stderr_tail": p.stderr[-2000:]}


def attest(capability_id: str, evidence: list) -> dict:
    req = urllib.request.Request(
        f"{KERNEL}/kernel/attest",
        data=json.dumps({"capabilityId": capability_id, "evidence": evidence}).encode(),
        headers={"content-type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return json.loads(r.read())
    except Exception as e:
        return {"status": "REFUSED", "reasons": [f"kernel injoignable: {e}"]}  # fail-closed


def main() -> int:
    report = {"run_id": f"XOEF-{TIMESTAMP}", "timestamp": TIMESTAMP, "stages": []}

    for stage in (["python", "-m", "pytest", "-q", "kernel/test_foundation_store.py"],):
        res = run(stage)
        res["stage"] = "self_test"
        report["stages"].append(res)
        if res["exit_code"] != 0:
            report["verdict"] = "BLOCKED_NOT_EXECUTED"
            print(json.dumps(report, indent=2))
            return 1

    verdict = attest("xoef.daily-run", [
        {"source": "self_test:pytest:foundation_store",
         "sha256": sha(json.dumps(report).encode()), "observedAt": TIMESTAMP}
    ])
    report["attestation"] = verdict
    report["seal"] = sha(json.dumps(report, sort_keys=True).encode())
    report["verdict"] = "EXECUTED" if verdict.get("status") == "VERIFIED" else "TESTED_NOT_VERIFIED"

    print(json.dumps(report, indent=2))
    return 0 if report["verdict"] == "EXECUTED" else 2


if __name__ == "__main__":
    sys.exit(main())
