"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  CaseFileResponse,
  TransactionRecord,
  getCaseFile,
  investigateTransaction,
  recordOutcome,
} from "@/lib/api";

interface Props {
  userId: string;
  txn: TransactionRecord;
  onClose: () => void;
  onLabelled: (label: "fraud" | "legit") => void;
}

const REC_STYLE: Record<string, string> = {
  block: "bg-red-500/10 border-red-500/20 text-red-400",
  review: "bg-white/5 border-white/10 text-slate-200",
  approve: "bg-cyan-500/10 border-cyan-500/20 text-cyan-400",
};

export default function CaseFilePanel({ userId, txn, onClose, onLabelled }: Props) {
  const [data, setData] = useState<CaseFileResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);

  const stopPolling = useCallback(() => {
    if (timer.current) clearInterval(timer.current);
    timer.current = null;
  }, []);

  const load = useCallback(async () => {
    try {
      const res = await getCaseFile(userId, txn.id);
      setData(res);
      if (res.status !== "pending") stopPolling();
    } catch {
      setError("Could not load the case file.");
      stopPolling();
    }
  }, [userId, txn.id, stopPolling]);

  const startPolling = useCallback(() => {
    stopPolling();
    timer.current = setInterval(load, 2500);
  }, [load, stopPolling]);

  useEffect(() => {
    load().then(() => undefined);
    return stopPolling;
  }, [load, stopPolling]);

  useEffect(() => {
    if (data?.status === "pending" && !timer.current) startPolling();
  }, [data?.status, startPolling]);

  async function run() {
    setBusy(true);
    setError(null);
    try {
      await investigateTransaction(userId, txn.id);
      setData({ status: "pending", case_file: null });
    } catch (e) {
      const detail = (e as { detail?: string })?.detail;
      setError(detail || "Could not start the investigation.");
    } finally {
      setBusy(false);
    }
  }

  async function label(value: "fraud" | "legit") {
    setError(null);
    try {
      await recordOutcome(userId, txn.id, value);
      onLabelled(value);
    } catch {
      setError("Could not save the label.");
    }
  }

  const body = data?.case_file ?? null;

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-black/60" onClick={onClose}>
      <aside
        className="w-full max-w-md h-full overflow-y-auto bg-[#0A0A0A] border-l border-white/5 p-6 space-y-5"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between">
          <div>
            <p className="text-xs text-slate-500 uppercase tracking-widest">Case file</p>
            <p className="text-white font-mono text-xs mt-1">{txn.id.substring(0, 18)}...</p>
          </div>
          <button onClick={onClose} className="text-slate-400 hover:text-white text-sm">Close</button>
        </div>

        <div className="rounded-3xl border border-white/5 p-4 text-sm text-slate-400">
          ${Number(txn.amount).toLocaleString("en-US", { minimumFractionDigits: 2 })} · risk{" "}
          {Math.round(txn.risk_score * 100)}%{txn.location ? ` · ${txn.location}` : ""}
        </div>

        {error && <p className="text-red-400 text-sm">{error}</p>}

        {(!data || data.status === "none" || data.status === "failed") && (
          <div className="space-y-3">
            {data?.status === "failed" && (
              <p className="text-slate-400 text-sm">The last investigation did not finish: {data.error || "unknown error"}. The transaction stays in the normal review queue.</p>
            )}
            <button
              onClick={run}
              disabled={busy}
              className="px-4 py-2 rounded-xl bg-cyan-500/10 border border-cyan-500/20 text-cyan-400 text-sm hover:bg-cyan-500/20 disabled:opacity-50"
            >
              {busy ? "Starting..." : "Run AI investigation"}
            </button>
          </div>
        )}

        {data?.status === "pending" && <p className="text-slate-400 text-sm">Investigating... gathering evidence.</p>}

        {data?.status === "ready" && body && (
          <div className="space-y-4">
            <span className={`inline-flex px-2.5 py-1 rounded text-[10px] font-bold tracking-widest uppercase border ${REC_STYLE[body.recommendation]}`}>
              Suggests: {body.recommendation}
            </span>
            <p className="text-white text-sm leading-relaxed">{body.summary}</p>

            <div>
              <p className="text-xs text-slate-500 uppercase tracking-widest mb-2">Evidence</p>
              <ul className="space-y-2">
                {body.evidence.map((ev, i) => (
                  <li key={i} className="text-sm text-slate-300">
                    {ev.claim}{" "}
                    <span className="text-slate-500 font-mono text-xs">[{ev.tool} · {ev.call_id}]</span>
                  </li>
                ))}
              </ul>
            </div>

            <div>
              <p className="text-xs text-slate-500 uppercase tracking-widest mb-2">Against</p>
              <ul className="list-disc pl-5 space-y-1 text-sm text-slate-300">
                {body.against.map((a, i) => <li key={i}>{a}</li>)}
              </ul>
            </div>

            <div>
              <p className="text-xs text-slate-500 uppercase tracking-widest mb-1">Would change this view</p>
              <p className="text-sm text-slate-300">{body.would_change_my_mind}</p>
            </div>

            <p className="text-xs text-slate-500">AI-generated and advisory. A person makes the decision.</p>
          </div>
        )}

        <div className="border-t border-white/5 pt-4 space-y-2">
          <p className="text-xs text-slate-500 uppercase tracking-widest">Was this fraud?</p>
          <div className="flex gap-2">
            <button onClick={() => label("fraud")} className={`px-3 py-1.5 rounded-lg border text-xs ${txn.outcome === "fraud" ? "border-red-500/40 text-red-400" : "border-white/10 text-slate-300 hover:bg-white/5"}`}>Fraud</button>
            <button onClick={() => label("legit")} className={`px-3 py-1.5 rounded-lg border text-xs ${txn.outcome === "legit" ? "border-cyan-500/40 text-cyan-400" : "border-white/10 text-slate-300 hover:bg-white/5"}`}>Legitimate</button>
          </div>
        </div>
      </aside>
    </div>
  );
}
