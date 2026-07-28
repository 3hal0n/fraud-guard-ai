"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  TooltipProps,
  XAxis,
  YAxis,
} from "recharts";
import type { RiskBreakdownPoint } from "@/lib/api";

// Cleared / held / blocked are states, not identity categories, so they use
// the app's existing status colors (cyan=safe, red=blocked, matching
// dashboard/page.tsx) plus amber for the new "held for review" state.
const CLEAR_COLOR = "#06b6d4";
const HOLD_COLOR = "#f59e0b";
const BLOCK_COLOR = "#ef4444";

type ChartTooltipEntry = { color?: string; name?: string; value?: number };

function BreakdownTooltip({ active, payload, label }: TooltipProps<number, string>) {
  if (!active || !payload || !payload.length) return null;
  return (
    <div className="bg-[#0A0A0C]/90 backdrop-blur-md border border-white/10 p-4 rounded-2xl shadow-[0_10px_40px_rgba(0,0,0,0.8)]">
      <p className="text-white font-medium mb-3 border-b border-white/10 pb-2">{label}</p>
      {payload.map((entry: ChartTooltipEntry, index: number) => (
        <div key={index} className="flex items-center justify-between gap-6 text-sm mb-1.5">
          <div className="flex items-center gap-2">
            <div className="w-2 h-2 rounded-full" style={{ backgroundColor: entry.color }} />
            <span className="text-slate-400">{entry.name}:</span>
          </div>
          <span className="text-white font-mono font-medium">{entry.value ?? 0}</span>
        </div>
      ))}
    </div>
  );
}

export function RiskBreakdownChart({ data }: { data: RiskBreakdownPoint[] }) {
  const rows = data.map((d) => ({
    name: new Date(d.started_at).toLocaleDateString(undefined, { month: "short", day: "numeric" }),
    Cleared: d.clear_count,
    "Held for review": d.hold_count,
    "Auto-blocked": d.block_count,
  }));

  return (
    <div className="bg-[#0A0A0A] border border-white/5 rounded-3xl p-6 sm:p-8 shadow-xl">
      <div className="mb-6">
        <h2 className="text-base sm:text-lg font-medium text-white mb-1">Decisions per audit run</h2>
        <p className="text-[10px] text-slate-500 uppercase tracking-widest">Block / hold / clear breakdown</p>
      </div>
      <div className="h-[260px]">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={rows} barGap={2}>
            <CartesianGrid stroke="#ffffff" strokeOpacity={0.03} vertical={false} strokeDasharray="3 3" />
            <XAxis dataKey="name" axisLine={false} tickLine={false} tick={{ fill: "#64748b", fontSize: 11 }} />
            <YAxis axisLine={false} tickLine={false} tick={{ fill: "#64748b", fontSize: 11 }} allowDecimals={false} />
            <Tooltip content={<BreakdownTooltip />} cursor={{ fill: "rgba(255,255,255,0.03)" }} />
            <Legend iconType="circle" wrapperStyle={{ fontSize: "11px", paddingTop: "16px" }} />
            <Bar dataKey="Cleared" stackId="a" fill={CLEAR_COLOR} radius={[0, 0, 4, 4]} />
            <Bar dataKey="Held for review" stackId="a" fill={HOLD_COLOR} />
            <Bar dataKey="Auto-blocked" stackId="a" fill={BLOCK_COLOR} radius={[4, 4, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
