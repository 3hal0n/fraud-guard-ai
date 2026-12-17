import { useId } from "react";

type Props = {
  className?: string;
  tone?: "safe" | "blocked";
  last4?: string;
  holder?: string;
};

const tones = {
  safe: {
    surface:
      "bg-[radial-gradient(130%_150%_at_0%_0%,#02080b_0%,#062a35_30%,#0e7490_58%,#22d3ee_84%,#a5f3fc_100%)]",
    label: "Approved",
    badge: "border-cyan-200/40 text-cyan-100",
  },
  blocked: {
    surface:
      "bg-[radial-gradient(130%_150%_at_0%_0%,#0b0202_0%,#3b0a0a_30%,#991b1b_58%,#ef4444_84%,#fca5a5_100%)]",
    label: "Blocked",
    badge: "border-red-200/40 text-red-100",
  },
};

const embossed = "[text-shadow:0_1px_0_rgba(255,255,255,0.18),0_-1px_0_rgba(0,0,0,0.55),0_2px_3px_rgba(0,0,0,0.45)]";

function Chip() {
  const id = useId();
  return (
    <svg aria-hidden className="w-[13cqw] drop-shadow-[0_1px_2px_rgba(0,0,0,0.5)]" viewBox="0 0 52 40">
      <defs>
        <linearGradient id={id} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#f7e7b0" />
          <stop offset="0.35" stopColor="#c9a54e" />
          <stop offset="0.6" stopColor="#efd98f" />
          <stop offset="1" stopColor="#9c7a2d" />
        </linearGradient>
      </defs>
      <rect x="0.5" y="0.5" width="51" height="39" rx="7" fill={`url(#${id})`} stroke="#7d6123" />
      <g fill="none" stroke="#6f551c" strokeWidth="1.1" opacity="0.8">
        <rect x="17" y="10" width="18" height="20" rx="5" />
        <path d="M0 13h17M0 27h17M35 13h17M35 27h17M26 0v10M26 30v10M0 20h17M35 20h17" />
      </g>
    </svg>
  );
}

export default function TransactionCard({
  className = "",
  tone = "safe",
  last4 = "2508",
  holder = "Alex Morgan",
}: Props) {
  const t = tones[tone];
  return (
    <div
      role="img"
      aria-label={`Illustrative payment card ending ${last4}, transaction ${t.label.toLowerCase()}`}
      className={`@container relative aspect-[1.586] w-full ${className}`}
    >
      <div
        className={`absolute inset-0 flex flex-col justify-between overflow-hidden rounded-[4.6cqw] p-[6.5cqw] text-white shadow-[0_2.5cqw_7cqw_rgba(0,0,0,0.65),inset_0_1px_0_rgba(255,255,255,0.3),inset_0_0_0_1px_rgba(255,255,255,0.14)] ${t.surface}`}
      >
        {/* fine security-print lines + glossy laminate reflection */}
        <div aria-hidden className="pointer-events-none absolute inset-0 bg-[repeating-radial-gradient(circle_at_115%_120%,rgba(255,255,255,0.055)_0_1px,transparent_1px_2.6cqw)]" />
        <div aria-hidden className="pointer-events-none absolute inset-0 bg-[linear-gradient(115deg,transparent_28%,rgba(255,255,255,0.13)_42%,rgba(255,255,255,0.03)_52%,transparent_64%)]" />

        <div className="relative flex items-center justify-between">
          <span className="text-[4.8cqw] font-semibold tracking-tight">
            FraudGuard <span className="font-light opacity-80">AI</span>
          </span>
          <span className={`rounded-full border bg-black/40 px-[3cqw] py-[1.1cqw] text-[3.1cqw] font-medium ${t.badge}`}>
            {t.label}
          </span>
        </div>

        <div className="relative flex items-center gap-[3.5cqw]">
          <Chip />
          <svg aria-hidden className="w-[7.5cqw] text-white/85" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round">
            <path d="M5 9.5a4 4 0 010 5M9 7a8 8 0 010 10M13 4.5a12 12 0 010 15M17 2.5a16 16 0 010 19" />
          </svg>
        </div>

        <div aria-hidden className={`relative flex justify-between font-mono text-[6.4cqw] tracking-[0.1em] text-white/95 ${embossed}`}>
          <span>••••</span>
          <span>••••</span>
          <span>••••</span>
          <span>{last4}</span>
        </div>

        <div aria-hidden className="relative flex items-end justify-between">
          <div className="flex gap-[7cqw] uppercase">
            <div>
              <div className="text-[2.3cqw] tracking-[0.16em] text-white/65">Card holder</div>
              <div className={`mt-[0.6cqw] font-mono text-[3.6cqw] tracking-[0.08em] ${embossed}`}>{holder}</div>
            </div>
            <div>
              <div className="text-[2.3cqw] tracking-[0.16em] text-white/65">Valid thru</div>
              <div className={`mt-[0.6cqw] font-mono text-[3.6cqw] tracking-[0.08em] ${embossed}`}>09/29</div>
            </div>
          </div>
          <div className="flex">
            <span className="h-[10cqw] w-[10cqw] rounded-full bg-white/55" />
            <span className="-ml-[4cqw] h-[10cqw] w-[10cqw] rounded-full bg-white/30 ring-1 ring-inset ring-white/25" />
          </div>
        </div>
      </div>
    </div>
  );
}
