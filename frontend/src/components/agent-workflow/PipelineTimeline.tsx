import type { PipelineRun } from "@/lib/api";

const STEP_ORDER = ["ingested", "scored", "decided", "reported"] as const;
type Step = (typeof STEP_ORDER)[number];

const STEP_LABEL: Record<Step, string> = {
  ingested: "Ingest & Validate",
  scored: "Reason",
  decided: "Decide & Act",
  reported: "Learn & Report",
};

function stepIndex(status: PipelineRun["status"]): number {
  if (status === "ingesting") return -1;
  if (status === "failed") return -2;
  return STEP_ORDER.indexOf(status as Step);
}

export function PipelineTimeline({ run }: { run: PipelineRun }) {
  const currentIndex = stepIndex(run.status);
  const failed = run.status === "failed";

  return (
    <div className="bg-[#0A0A0A] border border-white/5 rounded-3xl p-6 sm:p-8 shadow-xl">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h2 className="text-base sm:text-lg font-medium text-white mb-1">Latest run</h2>
          <p className="text-[10px] text-slate-500 uppercase tracking-widest font-mono">{run.run_id}</p>
        </div>
        <span className="text-xs text-slate-500">
          {new Date(run.started_at).toLocaleString()}
        </span>
      </div>

      <ol className="flex items-center gap-2">
        {STEP_ORDER.map((step, i) => {
          const done = !failed && i <= currentIndex;
          const isFailurePoint = failed && i === Math.max(currentIndex, 0);
          return (
            <li key={step} className="flex-1">
              <div
                className={`h-1.5 rounded-full transition-colors duration-500 ${
                  isFailurePoint
                    ? "bg-red-500"
                    : done
                    ? "bg-cyan-400 shadow-[0_0_8px_rgba(6,182,212,0.6)]"
                    : "bg-white/10"
                }`}
              />
            </li>
          );
        })}
      </ol>
      <div className="flex justify-between mt-2">
        {STEP_ORDER.map((step) => (
          <span key={step} className="text-[10px] text-slate-500 uppercase tracking-wide">
            {STEP_LABEL[step]}
          </span>
        ))}
      </div>

      {failed && (
        <p className="mt-4 text-xs text-red-400 bg-red-500/5 border border-red-500/10 rounded-xl px-3 py-2">
          This run stopped early — check the reject rate or escalation guard in the CoCo session output.
        </p>
      )}
    </div>
  );
}
