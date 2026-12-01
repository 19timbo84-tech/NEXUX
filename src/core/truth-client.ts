// Pont vérité : toute décision du swarm OODA passe par le kernel avant exécution.
// Statut cible : UNIT_TEST. Doctrine : pas de verdict VERIFIED = pas d'exécution.

export interface EvidenceRef {
  source: string;
  sha256: string;
  observedAt: string;
}

export interface ExecutionRequest {
  actorId: string;
  capabilityId: string;
  action: string;
  target: string;
  riskLevel: "READ" | "REVERSIBLE" | "SENSITIVE" | "HIGH_IMPACT";
  evidence: EvidenceRef[];
}

export interface Verdict {
  status: "VERIFIED" | "TESTED" | "REFUSED" | "BLOCKED";
  truthScore?: number;
  uncertainty?: number;
  reasons: string[];
}

const KERNEL_URL = process.env.UVM_KERNEL_URL ?? "http://127.0.0.1:8741";

const RISK_MIN_SCORE: Record<ExecutionRequest["riskLevel"], number> = {
  READ: 0.0,
  REVERSIBLE: 0.40,
  SENSITIVE: 0.70,
  HIGH_IMPACT: 0.90,
};

export async function attest(req: ExecutionRequest): Promise<{ executed: boolean; verdict: Verdict }> {
  const reasons: string[] = [];
  if (req.evidence.length < 2) reasons.push("moins de 2 sources de preuve");
  const threshold = RISK_MIN_SCORE[req.riskLevel];

  let kernelVerdict: Verdict | null = null;
  try {
    const res = await fetch(`${KERNEL_URL}/kernel/attest`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(req),
      signal: AbortSignal.timeout(3000),
    });
    if (!res.ok) {
      reasons.push(`kernel a refusé: HTTP ${res.status}`);
    } else {
      kernelVerdict = (await res.json()) as Verdict;
    }
  } catch (err) {
    reasons.push(`kernel injoignable: ${(err as Error).message}`);
  }

  if (!kernelVerdict) {
    return { executed: false, verdict: { status: "REFUSED", reasons } };
  }

  const score = kernelVerdict.truthScore ?? 0;
  if (score < threshold) reasons.push(`score ${score} < seuil ${threshold} pour ${req.riskLevel}`);
  if (kernelVerdict.status !== "VERIFIED") reasons.push(`statut kernel: ${kernelVerdict.status}`);

  const ok = reasons.length === 0;
  return {
    executed: ok,
    verdict: ok
      ? { status: "VERIFIED", truthScore: score, uncertainty: kernelVerdict.uncertainty, reasons: [] }
      : { status: "REFUSED", truthScore: score, reasons },
  };
}
