"use client";

import Image from "next/image";
import Link from "next/link";
import HeroRibbon from "@/components/marketing/HeroRibbon";

interface AuthShellProps {
  title: string;
  subtitle?: string;
  /** Plain-text prompt and link shown in the strip under the card. */
  switchPrompt: string;
  switchLabel: string;
  switchHref: string;
  badge?: string;
  children: React.ReactNode;
}

/**
 * Stripe-style auth page: hairline top bar with the wordmark, a gradient ribbon
 * behind a centered black card, and a "new here?" strip at the bottom of the card.
 */
export default function AuthShell({
  title,
  subtitle,
  switchPrompt,
  switchLabel,
  switchHref,
  badge,
  children,
}: AuthShellProps) {
  return (
    <div className="relative min-h-screen overflow-hidden bg-black text-white selection:bg-cyan-500/30">
      <HeroRibbon className="pointer-events-none absolute inset-0 opacity-90 [mask-image:linear-gradient(to_right,transparent_8%,black_55%)]" />

      <header className="relative z-10 border-b border-white/10 bg-black/70 backdrop-blur-md">
        <div className="mx-auto flex h-[72px] max-w-6xl items-center px-6">
          <Link href="/" className="flex items-center gap-2.5">
            <Image src="/logo.svg" alt="" width={28} height={28} className="rounded-md" />
            <span className="text-lg font-semibold tracking-tight">
              FraudGuard <span className="text-cyan-400">AI</span>
            </span>
          </Link>
        </div>
      </header>

      <main className="relative z-10 flex justify-center px-4 py-12 sm:py-16">
        <div className="w-full max-w-[675px] overflow-hidden rounded-2xl border border-white/10 bg-[#0A0A0A]/95 shadow-[0_30px_80px_rgba(0,0,0,0.65)] backdrop-blur-xl">
          <div className="px-6 pb-10 pt-12 sm:px-[4.5rem]">
            {badge && (
              <span className="mb-5 inline-flex rounded-full border border-cyan-400/30 bg-cyan-400/10 px-3 py-1 text-xs font-medium text-cyan-300">
                {badge}
              </span>
            )}
            <h1 className="text-[1.65rem] font-medium tracking-tight text-slate-50">{title}</h1>
            {subtitle && <p className="mt-2 text-sm text-slate-400">{subtitle}</p>}
            <div className="mt-8">{children}</div>
          </div>

          <div className="m-2 rounded-xl border border-white/5 bg-gradient-to-r from-white/[0.02] via-white/[0.03] to-fuchsia-500/10 py-6 text-center text-sm text-slate-300">
            {switchPrompt}{" "}
            <Link href={switchHref} className="font-medium text-cyan-400 hover:text-cyan-300">
              {switchLabel}
            </Link>
          </div>
        </div>
      </main>
    </div>
  );
}
