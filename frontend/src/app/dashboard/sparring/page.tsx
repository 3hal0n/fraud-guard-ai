"use client";
/* eslint-disable react-hooks/rules-of-hooks */

import AppLayout from "@/components/AppLayout";
import { useCallback, useEffect, useState } from "react";
import { useUser } from "@clerk/nextjs";
import {
  SparringState,
  decideSparringProposal,
  getSparringState,
  runSparring,
} from "@/lib/api";
import { motion } from "framer-motion";

export default function SparringPage() {
  const clerkEnabled = Boolean(process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY);
  let user: { id?: string } | null = null;
  if (clerkEnabled) {
    const u = useUser();
    user = u?.user ?? null;
  }
  const [state, setState] = useState<SparringState>({ holes: [], proposals: [] });
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [summary, setSummary] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async (id: string) => {
    try {
      setState(await getSparringState(id));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (user?.id) refresh(user.id);
  }, [user?.id, refresh]);

  async function run() {
    if (!user?.id) return;
    setRunning(true);
    setError(null);
    try {
      const res = await runSparring(user.id);
      setSummary(`Attacked your configuration ${res.attempts} times with ${res.seeds} known-fraud patterns. ${res.holes} hole(s) found.`);
      await refresh(user.id);
    } catch (e) {
      setError((e as { detail?: string })?.detail || "Sparring run failed.");
    } finally {
      setRunning(false);
    }
  }

  async function decide(id: number, decision: "approve" | "reject" | "shadow") {
    if (!user?.id) return;
    setError(null);
    try {
      await decideSparringProposal(user.id, id, decision);
      await refresh(user.id);
    } catch (e) {
      setError((e as { detail?: string })?.detail || "Could not save the decision.");
    }
  }

  const open = state.proposals.filter((p) => p.status === "proposed");
  const decided = state.proposals.filter((p) => p.status !== "proposed");

  return (
    <AppLayout>
      <div className="max-w-5xl mx-auto space-y-8">
        <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h1 className="text-3xl font-medium text-white mb-2 tracking-tight">Sparring</h1>
            <p className="text-slate-400 max-w-xl">
              We attack your own fraud configuration with known fraud patterns, replay every claimed bypass in code,
              and propose backtested rules. Nothing changes until you approve it.
            </p>
          </div>
          <button
            onClick={run}
            disabled={running || !user?.id}
            className="px-5 py-2.5 bg-cyan-500/10 border border-cyan-500/20 text-cyan-400 rounded-xl text-sm font-medium hover:bg-cyan-500/20 disabled:opacity-50 w-fit"
          >
            {running ? "Attacking..." : "Run sparring"}
          </button>
        </motion.div>

        {summary && <p className="text-sm text-slate-400">{summary}</p>}
        {error && <p className="text-sm text-red-400">{error}</p>}

        <section className="space-y-4">
          <h2 className="text-xs text-slate-500 uppercase tracking-widest">Holes found</h2>
          {loading ? (
            <p className="text-slate-500 text-sm">Loading...</p>
          ) : state.holes.length === 0 ? (
            <div className="bg-[#0A0A0A] border border-white/5 rounded-3xl p-6 text-sm text-slate-400">
              No open holes. Run sparring to attack your current rules.
            </div>
          ) : (
            state.holes.map((h) => {
              const proposal = open.find((p) => p.hole_key === h.key);
              return (
                <div key={h.id} className="bg-[#0A0A0A] border border-white/5 rounded-3xl p-6 space-y-4">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <p className="text-white font-medium">{h.title}</p>
                      <p className="text-sm text-slate-400 mt-1">
                        {h.bypasses} of {h.attempts} test attacks got through · ${h.exposure.toLocaleString("en-US")} test exposure
                      </p>
                    </div>
                    <span className="inline-flex px-2.5 py-1 rounded text-[10px] font-bold tracking-widest uppercase border bg-red-500/10 border-red-500/20 text-red-400">
                      Open
                    </span>
                  </div>

                  {proposal ? (
                    <div className="border-t border-white/5 pt-4 space-y-3">
                      <p className="text-xs text-slate-500 uppercase tracking-widest">Proposed fix</p>
                      <p className="text-sm text-slate-200">{proposal.description}</p>
                      {proposal.backtest && (
                        <p className="text-sm text-slate-400">
                          Backtest: closes {proposal.backtest.closed}/{proposal.backtest.of} bypasses and newly holds{" "}
                          {(proposal.backtest.extra_hold_rate * 100).toFixed(2)}% of {proposal.backtest.benign_total} good transactions.
                        </p>
                      )}
                      <div className="flex flex-wrap gap-2">
                        <button onClick={() => decide(proposal.id, "approve")} className="px-3 py-1.5 rounded-lg border border-cyan-500/30 text-cyan-400 text-xs hover:bg-cyan-500/10">Approve</button>
                        <button onClick={() => decide(proposal.id, "shadow")} className="px-3 py-1.5 rounded-lg border border-white/10 text-slate-300 text-xs hover:bg-white/5">Run in shadow</button>
                        <button onClick={() => decide(proposal.id, "reject")} className="px-3 py-1.5 rounded-lg border border-white/10 text-slate-300 text-xs hover:bg-white/5">Reject</button>
                      </div>
                    </div>
                  ) : (
                    <p className="text-sm text-slate-500 border-t border-white/5 pt-4">
                      No fix passed the false-hold budget. Review this pattern manually.
                    </p>
                  )}
                </div>
              );
            })
          )}
        </section>

        {decided.length > 0 && (
          <section className="space-y-3">
            <h2 className="text-xs text-slate-500 uppercase tracking-widest">Decided rules</h2>
            {decided.map((p) => (
              <div key={p.id} className="bg-[#0A0A0A] border border-white/5 rounded-3xl p-4 flex items-center justify-between gap-4">
                <p className="text-sm text-slate-300">{p.description}</p>
                <span className={`text-[10px] font-bold tracking-widest uppercase ${p.status === "approved" ? "text-cyan-400" : "text-slate-500"}`}>
                  {p.status}
                </span>
              </div>
            ))}
          </section>
        )}
      </div>
    </AppLayout>
  );
}
