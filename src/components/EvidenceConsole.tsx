// Console de preuve : lit /capabilities du kernel + registres, affiche la maturité en direct.
// Statut cible : STATICALLY_OBSERVED jusqu'à premier run instrumenté.
import { useEffect, useState } from "react";

const KERNEL = import.meta.env.VITE_UVM_KERNEL_URL ?? "http://127.0.0.1:8741";

interface CapabilityRow {
  id: string;
  maturity: string;
  risk_level: string;
  evidence_chains: number;
  promotion_blockers: string[];
}

const MATURITY_COLOR: Record<string, string> = {
  DECLARED: "text-zinc-400",
  IMPLEMENTED: "text-sky-400",
  COMPILED: "text-cyan-400",
  EXECUTED: "text-emerald-400",
  OBSERVED: "text-emerald-300",
  REPRODUCIBLE: "text-amber-300",
  ADVERSARIAL_TESTED: "text-fuchsia-400",
  INDEPENDENTLY_REPRODUCED: "text-green-300",
};

export default function EvidenceConsole() {
  const [rows, setRows] = useState<CapabilityRow[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetch(`${KERNEL}/capabilities`)
      .then((r) => (r.ok ? r.json() : Promise.reject(`HTTP ${r.status}`)))
      .then((d) => setRows(d.capabilities ?? []))
      .catch((e) => setError(String(e)));
  }, []);

  if (error) return (
    <div className="p-4 rounded-lg border border-red-900 bg-red-950/40 text-red-300 font-mono text-sm">
      Kernel injoignable : {error} — aucun statut affiché (refus-par-défaut).
    </div>
  );
  if (!rows) return <div className="p-4 text-zinc-500 font-mono">Interrogation du kernel…</div>;

  return (
    <div className="p-4 rounded-lg border border-zinc-800 bg-zinc-950">
      <h2 className="text-zinc-100 font-mono mb-3">Console de preuve — registre des capacités</h2>
      <table className="w-full font-mono text-xs">
        <thead><tr className="text-zinc-500 text-left">
          <th className="py-1">Capacité</th><th>Maturité</th><th>Risque</th><th>Preuves</th><th>Blocages</th>
        </tr></thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.id} className="border-t border-zinc-900">
              <td className="py-1 text-zinc-300">{r.id}</td>
              <td className={MATURITY_COLOR[r.maturity] ?? "text-zinc-500"}>{r.maturity}</td>
              <td className="text-zinc-400">{r.risk_level}</td>
              <td className="text-zinc-400">{r.evidence_chains}/5</td>
              <td className="text-red-400/80">{r.promotion_blockers?.join("; ") ?? "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
