import Link from "next/link";

/** Stripe-style framed column: content lives between two hairlines. */
export function Frame({ children, className = "" }: { children: React.ReactNode; className?: string }) {
  return (
    <div className={`mx-auto w-full max-w-7xl border-white/[0.07] px-5 sm:px-6 xl:border-x ${className}`}>
      {children}
    </div>
  );
}

/** Two-tone heading: the statement in white, the continuation muted, same size. */
export function Heading({ lead, rest, className = "" }: { lead: string; rest: string; className?: string }) {
  return (
    <h2 className={`max-w-[46rem] text-pretty text-2xl font-medium leading-snug tracking-[-0.015em] sm:text-[2rem] sm:leading-[1.25] ${className}`}>
      <span className="text-white">{lead}</span> <span className="font-normal text-slate-400">{rest}</span>
    </h2>
  );
}

export function Chevron({ className = "h-4 w-4" }: { className?: string }) {
  return (
    <svg aria-hidden className={`${className} transition-transform group-hover:translate-x-0.5`} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M9 6l6 6-6 6" />
    </svg>
  );
}

const variants = {
  primary: "bg-cyan-600 text-white hover:bg-cyan-500",
  secondary: "border border-white/15 text-white hover:border-white/30 hover:bg-white/5",
};

export function Button({
  href,
  variant = "primary",
  className = "",
  children,
}: {
  href: string;
  variant?: keyof typeof variants;
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <Link
      href={href}
      className={`group inline-flex items-center justify-center gap-1.5 rounded-lg px-5 py-2.5 text-sm font-medium active:scale-[0.98] ${variants[variant]} ${className}`}
    >
      {children}
      <Chevron className="h-3.5 w-3.5" />
    </Link>
  );
}
