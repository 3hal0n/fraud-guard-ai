import type { RoiLedgerEntry } from "@/lib/api";

function fmtUsd(n: number) {
  return new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 }).format(n);
}

export function RoiLedgerTiles({ entries }: { entries: RoiLedgerEntry[] }) {
  const totalBlocked = entries.reduce((s, e) => s + e.dollars_blocked, 0);
  const totalHeld = entries.reduce((s, e) => s + e.dollars_held, 0);
  const minutesSaved = entries.reduce((s, e) => s + e.analyst_minutes_saved, 0);
  const latestFpRate = entries.at(-1)?.false_positive_rate ?? null;

  const tiles = [
    { label: "Dollars auto-blocked", value: fmtUsd(totalBlocked), accent: "red" as const },
    { label: "Dollars held for review", value: fmtUsd(totalHeld), accent: "amber" as const },
    { label: "Analyst hours saved", value: `${Math.round(minutesSaved / 60)}h`, accent: "cyan" as const },
    {
      label: "False-positive rate",
      value: latestFpRate === null ? "—" : `${(latestFpRate * 100).toFixed(1)}%`,
      accent: "cyan" as const,
    },
  ];

  const accentTextClass = {
    cyan: "text-cyan-400",
    red: "text-red-400",
    amber: "text-amber-400",
  };

  return (
    <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
      {tiles.map((t) => (
        <div key={t.label} className="bg-[#0A0A0A] border border-white/5 rounded-3xl p-5 shadow-xl">
          <p className="text-[10px] text-slate-500 uppercase tracking-widest mb-2">{t.label}</p>
          <p className={`text-2xl font-light tracking-tight ${accentTextClass[t.accent]}`}>{t.value}</p>
        </div>
      ))}
    </div>
  );
}
