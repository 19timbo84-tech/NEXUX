// Execution Spine : file d'actions passant toutes par attest() avant exécution.
// Statut cible : UNIT_TEST.
import { attest, ExecutionRequest, Verdict } from "./truth-client";

export type SpineState = "IDLE" | "RUNNING" | "SEALED";

export interface SpineRecord {
  seq: number;
  request: ExecutionRequest;
  verdict: Verdict;
  executedAt?: string;
  result?: { ok: boolean; output: unknown };
}

export class ExecutionSpine {
  private seq = 0;
  private records: SpineRecord[] = [];
  state: SpineState = "IDLE";

  constructor(private executors: Partial<Record<string, (target: string) => Promise<unknown>>> = {}) {}

  async submit(req: ExecutionRequest): Promise<SpineRecord> {
    this.state = "RUNNING";
    const { executed, verdict } = await attest(req);
    const record: SpineRecord = { seq: ++this.seq, request: req, verdict };
    if (executed) {
      const executor = this.executors[req.capabilityId];
      if (!executor) {
        verdict.status = "BLOCKED";
        verdict.reasons.push(`aucun exécuteur enregistré pour ${req.capabilityId}`);
      } else {
        try {
          const output = await executor(req.target);
          record.executedAt = new Date().toISOString();
          record.result = { ok: true, output };
        } catch (err) {
          record.result = { ok: false, output: (err as Error).message };
          verdict.reasons.push(`exécution échouée: ${(err as Error).message}`);
        }
      }
    }
    this.records.push(record);
    return record;
  }

  async seal(): Promise<{ digest: string; records: SpineRecord[] }> {
    const canonical = this.records
      .map((r) => JSON.stringify({ seq: r.seq, id: r.request.capabilityId, v: r.verdict, out: r.result ?? null }))
      .sort()
      .join("\n");
    const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(canonical))
      .then((buf) => Array.from(new Uint8Array(buf)).map((b) => b.toString(16).padStart(2, "0")).join(""));
    this.state = "SEALED";
    return { digest, records: this.records };
  }

  refusalRate(): number {
    if (!this.records.length) return 0;
    return this.records.filter((r) => r.verdict.status !== "VERIFIED").length / this.records.length;
  }
}
