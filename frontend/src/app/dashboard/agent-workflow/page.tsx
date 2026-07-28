"use client";

import AppLayout from "@/components/AppLayout";
import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import {
  getAgentRuns,
  getRiskBreakdown,
  getRoiLedger,
  PipelineRun,
  RiskBreakdownPoint,
  RoiLedgerEntry,
} from "@/lib/api";
import { PipelineTimeline } from "@/components/agent-workflow/PipelineTimeline";
import { RiskBreakdownChart } from "@/components/agent-workflow/RiskBreakdownChart";
import { RoiLedgerTiles } from "@/components/agent-workflow/RoiLedgerTiles";

export default function AgentWorkflowPage() {
  const [runs, setRuns] = useState<PipelineRun[]>([]);
  const [breakdown, setBreakdown] = useState<RiskBreakdownPoint[]>([]);
  const [ledger, setLedger] = useState<RoiLedgerEntry[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([getAgentRuns(), getRiskBreakdown(), getRoiLedger()])
      .then(([r, b, l]) => {
        setRuns(r);
        setBreakdown(b);
        setLedger(l);
      })
      .catch(() => null)
      .finally(() => setLoading(false));
  }, []);

  const latestRun = runs[0];

  return (
    <AppLayout>
      <div className="max-w-7xl mx-auto space-y-6 pb-12">
        <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }}>
          <h1 className="text-2xl sm:text-3xl font-medium text-white mb-1 tracking-tight">
            Agent <span className="text-cyan-400">Workflow</span>
          </h1>
          <p className="text-sm text-slate-400">
            Ingest → Reason → Decide → Act → Learn, run autonomously by the CoCo CLI pipeline against Snowflake.
          </p>
        </motion.div>

        {loading ? (
          <div className="bg-[#0A0A0A] border border-white/5 rounded-3xl p-12 text-center text-slate-500 text-sm">
            Loading pipeline data...
          </div>
        ) : !latestRun ? (
          <div className="bg-[#0A0A0A] border border-white/5 rounded-3xl p-12 text-center">
            <p className="text-white text-base font-medium mb-2">No pipeline runs yet</p>
            <p className="text-slate-400 text-sm mb-4">
              Trigger a run from a <code className="text-cyan-400">cortex</code> session:
            </p>
            <code className="inline-block bg-[#111114] border border-white/10 rounded-lg px-4 py-2 text-cyan-400 text-sm">
              $fraud-audit-pipeline audit scripts/fraud_test.csv
            </code>
          </div>
        ) : (
          <>
            <motion.div initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.05 }}>
              <PipelineTimeline run={latestRun} />
            </motion.div>

            <motion.div initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.1 }}>
              <RoiLedgerTiles entries={ledger} />
            </motion.div>

            <motion.div initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.15 }}>
              <RiskBreakdownChart data={breakdown} />
            </motion.div>
          </>
        )}
      </div>
    </AppLayout>
  );
}
