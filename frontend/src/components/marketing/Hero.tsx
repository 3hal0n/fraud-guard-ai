"use client";

import Link from "next/link";
import { motion } from "framer-motion";
import HeroRibbon from "./HeroRibbon";

const ease = [0.16, 1, 0.3, 1] as const;

const rise = (delay: number) => ({
  initial: { opacity: 0, y: 20 },
  animate: { opacity: 1, y: 0 },
  transition: { duration: 0.8, delay, ease },
});

function Chevron() {
  return (
    <svg aria-hidden className="h-4 w-4 transition-transform group-hover:translate-x-0.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M9 6l6 6-6 6" />
    </svg>
  );
}

export default function Hero() {
  return (
    <section
      id="home"
      className="relative isolate flex min-h-[min(46rem,92svh)] w-full flex-col overflow-hidden bg-black lg:min-h-[min(54rem,90svh)] lg:justify-center"
    >
      <HeroRibbon className="pointer-events-none absolute inset-0 -z-10 [mask-image:linear-gradient(to_bottom,rgba(0,0,0,0.3),black_9rem,black_82%,transparent)]" />

      <div className="mx-auto w-full max-w-7xl px-5 pt-28 sm:px-6 sm:pt-32 lg:py-28">
        <div className="max-w-[52rem]">
          <motion.h1
            {...rise(0.05)}
            className="text-balance text-[2.5rem] font-medium leading-[1.08] tracking-[-0.025em] text-white sm:text-6xl xl:text-[4.25rem]"
          >
            Detect fraud in{" "}
            <span className="block">
              <span className="font-serif font-normal italic text-cyan-400">milliseconds</span>,
            </span>
            not after the chargeback.
          </motion.h1>

          <motion.p
            {...rise(0.15)}
            className="mt-5 max-w-[34rem] text-pretty text-base leading-relaxed text-slate-400 sm:mt-7 sm:text-xl"
          >
            Score every payment before you charge it, block the risky ones, and show your risk team exactly why.
          </motion.p>

          <motion.div {...rise(0.25)} className="mt-8 flex flex-col gap-3 sm:mt-10 sm:flex-row">
            <Link
              href="/signup"
              className="group inline-flex items-center justify-center gap-1.5 rounded-lg bg-cyan-600 px-6 py-3.5 text-[15px] font-medium text-white hover:bg-cyan-500 active:scale-[0.98] sm:py-3"
            >
              Start for free
              <Chevron />
            </Link>
            <Link
              href="/api-docs"
              className="group inline-flex items-center justify-center gap-1.5 rounded-lg border border-white/15 bg-black/40 px-6 py-3.5 text-[15px] font-medium text-white backdrop-blur-md hover:border-white/30 hover:bg-white/5 active:scale-[0.98] sm:py-3"
            >
              View documentation
              <Chevron />
            </Link>
          </motion.div>
        </div>
      </div>
    </section>
  );
}
