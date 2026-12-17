"use client";

import { motion } from "framer-motion";
import { Button, Frame, Heading } from "@/components/marketing/ui";

const node =
  "relative rounded-xl border border-cyan-400/25 bg-[#0A0A0A] px-5 py-4 text-center shadow-[0_12px_40px_rgba(6,182,212,0.10)]";

function Wire() {
  return (
    <div aria-hidden className="relative mx-auto h-9 w-px overflow-hidden bg-cyan-400/20 lg:h-px lg:w-full">
      <motion.span
        className="absolute inset-0 hidden bg-gradient-to-r from-transparent via-cyan-300 to-transparent lg:block"
        animate={{ x: ["-100%", "100%"] }}
        transition={{ duration: 2.4, repeat: Infinity, ease: "linear" }}
      />
      <motion.span
        className="absolute inset-0 bg-gradient-to-b from-transparent via-cyan-300 to-transparent lg:hidden"
        animate={{ y: ["-100%", "100%"] }}
        transition={{ duration: 2.4, repeat: Infinity, ease: "linear" }}
      />
    </div>
  );
}

const points = [
  {
    title: "Score in the request path.",
    body: "Amount, merchant, location and time go in. A risk score from 0 to 100 comes back in the same call.",
  },
  {
    title: "Explain every flag.",
    body: "Each flagged payment carries its top SHAP drivers, so an analyst can defend the decision to a customer or an auditor.",
  },
  {
    title: "Act on your terms.",
    body: "Approve, or block and fire a webhook. Pro teams set the thresholds themselves in the Rules Engine.",
  },
];

export default function HowItWorks() {
  return (
    <section id="how-it-works" className="relative scroll-mt-20 overflow-hidden border-t border-white/[0.07] bg-[#03080b]">
      <Frame className="py-20 sm:py-28">
        <Heading
          lead="One decision engine for every payment."
          rest="Send a transaction over the REST API or upload a batch. FraudGuard scores it, explains it and tells you what to do."
        />
        <Button href="/api-docs" className="mt-7">View developer docs</Button>

        <div className="relative mt-12 rounded-xl border border-white/[0.07] bg-[radial-gradient(circle,rgba(148,163,184,0.10)_1px,transparent_1px)] [background-size:22px_22px] px-5 py-10 sm:mt-16 sm:px-10 sm:py-16">
          <div aria-hidden className="pointer-events-none absolute inset-0 bg-[radial-gradient(60%_70%_at_50%_50%,rgba(34,211,238,0.12),transparent_75%)]" />
          <div className="relative grid items-center lg:grid-cols-[1fr_3.5rem_1.15fr_3.5rem_1fr]">
            <div className="space-y-3">
              <div className={node}>
                <div className="text-sm font-medium text-white">REST API</div>
                <div className="mt-1 font-mono text-[11px] text-slate-400">POST /api/v1/analyze</div>
              </div>
              <div className={node}>
                <div className="text-sm font-medium text-white">Bulk CSV audit</div>
                <div className="mt-1 font-mono text-[11px] text-slate-400">up to 100 rows</div>
              </div>
            </div>
            <Wire />
            <div className={`${node} !bg-[linear-gradient(160deg,#0e7490,#083344_60%,#0A0A0A)] !py-7`}>
              <div className="text-base font-medium text-white">XGBoost risk model</div>
              <div className="mt-1 text-xs text-cyan-100/70">Score from 0 to 100</div>
              <div className="mx-auto mt-5 w-fit rounded-lg border border-white/15 bg-black/40 px-4 py-2 text-xs text-slate-200">
                SHAP explanation
              </div>
            </div>
            <Wire />
            <div className="space-y-3">
              <div className={`${node} !border-cyan-400/40`}>
                <div className="text-sm font-medium text-cyan-400">Approve</div>
                <div className="mt-1 text-[11px] text-slate-400">Proceed to the payment processor</div>
              </div>
              <div className={`${node} !border-red-500/40`}>
                <div className="text-sm font-medium text-red-400">Block</div>
                <div className="mt-1 text-[11px] text-slate-400">Stop the charge, trigger a webhook</div>
              </div>
            </div>
          </div>
        </div>

        <ul className="mt-10 grid gap-7 md:grid-cols-3 md:gap-8">
          {points.map((p) => (
            <li key={p.title} className="text-sm leading-relaxed text-slate-400">
              <strong className="font-medium text-white">{p.title}</strong> {p.body}
            </li>
          ))}
        </ul>
      </Frame>
    </section>
  );
}
