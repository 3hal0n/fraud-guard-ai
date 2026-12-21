"use client";

import Image from "next/image";
import Link from "next/link";
import { useRef, useState } from "react";
import { motion } from "framer-motion";
import TransactionCard from "./TransactionCard";
import { Button, Chevron, Frame, Heading } from "./ui";

const reveal = {
  initial: { opacity: 0, y: 20 },
  whileInView: { opacity: 1, y: 0 },
  viewport: { once: true, margin: "-60px" },
  transition: { duration: 0.7, ease: [0.16, 1, 0.3, 1] as const },
};

const section = "border-t border-white/[0.07] bg-black";

const stack = ["Next.js", "FastAPI", "XGBoost", "SHAP", "PostgreSQL", "Stripe", "Groq"];

export function StackStrip() {
  return (
    <section className={section}>
      <Frame className="py-7">
        <p className="sr-only">Built with</p>
        <ul className="flex flex-wrap items-center justify-center gap-x-9 gap-y-3 lg:justify-between">
          {stack.map((name) => (
            <li key={name} className="text-sm font-semibold tracking-tight text-slate-500 hover:text-slate-200 sm:text-[17px]">
              {name}
            </li>
          ))}
        </ul>
      </Frame>
    </section>
  );
}

const drivers = [
  { label: "Geographic anomaly", value: 0.285 },
  { label: "Transaction amount", value: 0.237 },
  { label: "Cardholder behavior drift", value: 0.126 },
];

const panel = "rounded-xl border border-white/10 bg-[#0A0A0A]/95 shadow-[0_18px_50px_rgba(0,0,0,0.6)]";

function BentoCard({
  title,
  href,
  className = "",
  children,
}: {
  title: string;
  href: string;
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <motion.div {...reveal} className={className}>
      <Link
        href={href}
        className="group flex h-full flex-col overflow-hidden rounded-xl border border-white/[0.08] bg-[#0A0A0A] hover:border-cyan-400/30"
      >
        <div className="flex items-start justify-between gap-4 p-5 sm:p-6">
          <h3 className="max-w-[26ch] text-base font-medium leading-snug text-white sm:text-lg">{title}</h3>
          <span aria-hidden className="grid h-8 w-8 flex-shrink-0 place-items-center rounded-lg bg-cyan-400/10 text-cyan-400 group-hover:bg-cyan-600 group-hover:text-white">
            <svg className="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
              <path d="M14 5h5v5M19 5l-6 6M10 19H5v-5M5 19l6-6" />
            </svg>
          </span>
        </div>
        <div className="relative flex-1">
          <div aria-hidden className="absolute inset-0 bg-[radial-gradient(120%_90%_at_50%_110%,rgba(34,211,238,0.30),rgba(37,99,235,0.12)_45%,transparent_78%)]" />
          {children}
        </div>
      </Link>
    </motion.div>
  );
}

function Shot({ src, alt }: { src: string; alt: string }) {
  return (
    <div className="relative px-5 pb-7 sm:px-6">
      <div className={`${panel} relative aspect-[28/25] overflow-hidden`}>
        <Image src={src} alt={alt} fill sizes="(min-width: 1024px) 26vw, (min-width: 768px) 45vw, 90vw" className="object-cover" />
      </div>
    </div>
  );
}

export function Capabilities() {
  return (
    <section id="features" className={`scroll-mt-20 ${section}`}>
      <Frame className="py-20 sm:py-28">
        <Heading
          lead="Everything you need to stop fraud."
          rest="Score, explain and audit every payment from one platform, through the API or the dashboard."
        />

        <div className="mt-10 grid grid-cols-1 gap-3 sm:mt-14 md:grid-cols-2 lg:grid-cols-6">
          <BentoCard title="Score every payment before the processor is pinged" href="/api-docs" className="md:col-span-2 lg:col-span-4">
            <div className="relative grid items-center gap-5 px-5 pb-7 sm:grid-cols-[1.15fr_1fr] sm:px-8 sm:pb-10">
              <TransactionCard className="-rotate-3" />
              <div className={`${panel} overflow-hidden`}>
                <div className="border-b border-white/10 px-4 py-2.5 font-mono text-[11px] text-cyan-400">POST /api/v1/analyze</div>
                <dl className="space-y-2.5 p-4 text-xs">
                  {[
                    ["Amount", "$4,850.00"],
                    ["Merchant", "Crypto exchange"],
                    ["Location", "Moscow (VPN)"],
                    ["Time", "03:00"],
                  ].map(([k, v]) => (
                    <div key={k} className="flex justify-between gap-3">
                      <dt className="text-slate-500">{k}</dt>
                      <dd className="text-right text-slate-200">{v}</dd>
                    </div>
                  ))}
                </dl>
                <div className="flex items-center justify-between border-t border-white/10 bg-red-500/10 px-4 py-3">
                  <span className="text-xs font-medium text-red-400">Block transaction</span>
                  <span className="text-xs tabular-nums text-red-400">Risk 90</span>
                </div>
              </div>
            </div>
          </BentoCard>

          <BentoCard title="See exactly why it was flagged" href="/#demo" className="lg:col-span-2">
            <div className="relative flex h-full items-center px-5 pb-7 sm:px-6">
              <div className={`${panel} w-full p-5`}>
                <div className="text-xs text-slate-400">Top SHAP drivers</div>
                <ul className="mt-5 space-y-5">
                  {drivers.map((d) => (
                    <li key={d.label}>
                      <div className="flex justify-between gap-3 text-[11px]">
                        <span className="text-slate-300">{d.label}</span>
                        <span className="tabular-nums text-red-400">+{d.value.toFixed(3)}</span>
                      </div>
                      <div aria-hidden className="mt-2 h-1 rounded-full bg-red-500" style={{ width: `${(d.value / drivers[0].value) * 100}%` }} />
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          </BentoCard>

          <BentoCard title="Set your own risk thresholds" href="/#pricing" className="lg:col-span-2">
            <div className="relative flex h-full min-h-56 items-center px-5 pb-7 sm:px-6">
              <div className={`${panel} w-full p-5`}>
                <div className="flex items-center justify-between text-xs">
                  <span className="text-slate-400">Rules Engine</span>
                  <span className="rounded-full border border-cyan-400/30 bg-cyan-400/10 px-2 py-0.5 text-[10px] text-cyan-300">Pro</span>
                </div>
                <div className="mt-4 space-y-2 font-mono text-[11px]">
                  <div className="rounded-lg bg-white/5 px-3 py-2 text-slate-300"><span className="text-cyan-400">if</span> risk &gt; 85</div>
                  <div className="rounded-lg bg-white/5 px-3 py-2 text-slate-300"><span className="text-cyan-400">and</span> location = mismatch</div>
                  <div className="rounded-lg bg-red-500/10 px-3 py-2 text-red-400">then block</div>
                </div>
              </div>
            </div>
          </BentoCard>

          <BentoCard title="Spot attacks by location" href="/signup?plan=pro" className="lg:col-span-2">
            <Shot src="/marketing/tour-map.png" alt="Global Threat Map showing a blocked transaction in Nigeria" />
          </BentoCard>

          <BentoCard title="Backtest up to 100 transactions per CSV" href="/signup?plan=pro" className="lg:col-span-2">
            <Shot src="/marketing/tour-bulk.png" alt="Bulk CSV Audit upload screen with processed and invalid row counts" />
          </BentoCard>

          <BentoCard title="An AI investigator writes a cited case file for held payments" href="/docs#investigator" className="md:col-span-1 lg:col-span-3">
            <div className="relative flex h-full min-h-60 items-center px-5 pb-7 sm:px-6">
              <div className={`${panel} w-full p-5`}>
                <div className="flex items-center justify-between text-xs">
                  <span className="text-slate-400">Case file</span>
                  <span className="rounded-full border border-white/10 px-2 py-0.5 text-[10px] text-slate-300">Suggests: review</span>
                </div>
                <p className="mt-3 text-[13px] leading-relaxed text-slate-200">Third card-not-present payment in six minutes, first ever outside the home country.</p>
                <ul className="mt-3 space-y-1.5 font-mono text-[11px] text-slate-400">
                  <li>3 payments in 6 min <span className="text-cyan-400">[get_customer_history · c1]</span></li>
                  <li>Off-hours rule fired <span className="text-cyan-400">[get_model_explanation · c2]</span></li>
                </ul>
                <p className="mt-3 border-t border-white/10 pt-3 text-[11px] text-slate-500">Against: amount is within the customer&apos;s normal range.</p>
              </div>
            </div>
          </BentoCard>

          <BentoCard title="Sparring attacks your own rules and proposes backtested fixes" href="/docs#sparring" className="md:col-span-1 lg:col-span-3">
            <div className="relative flex h-full min-h-60 items-center px-5 pb-7 sm:px-6">
              <div className={`${panel} w-full p-5`}>
                <div className="flex items-center justify-between text-xs">
                  <span className="text-slate-400">Hole found</span>
                  <span className="rounded-full border border-red-400/30 bg-red-400/10 px-2 py-0.5 text-[10px] text-red-300">Open</span>
                </div>
                <p className="mt-3 text-[13px] leading-relaxed text-slate-200">Misspelled merchants (<span className="font-mono text-slate-400">Cryp7o</span>) slip past keyword rules.</p>
                <div className="mt-3 space-y-2 font-mono text-[11px]">
                  <div className="rounded-lg bg-white/5 px-3 py-2 text-slate-300"><span className="text-cyan-400">fix</span> decode obfuscated text first</div>
                  <div className="rounded-lg bg-cyan-400/10 px-3 py-2 text-cyan-300">closes 5/5 · holds 0.0% of good traffic</div>
                </div>
                <div className="mt-3 flex gap-2 text-[11px]">
                  <span className="rounded-md border border-cyan-400/30 px-2 py-1 text-cyan-300">Approve</span>
                  <span className="rounded-md border border-white/10 px-2 py-1 text-slate-300">Shadow</span>
                  <span className="rounded-md border border-white/10 px-2 py-1 text-slate-300">Reject</span>
                </div>
              </div>
            </div>
          </BentoCard>

          <BentoCard title="Give your risk team one dashboard for all of it" href="/signup" className="md:col-span-2 lg:col-span-6">
            <div className="relative px-5 pt-1 sm:px-12 lg:px-28">
              <div className="relative aspect-[1907/760] overflow-hidden rounded-t-xl border border-b-0 border-white/10 shadow-[0_18px_50px_rgba(0,0,0,0.6)]">
                <Image src="/marketing/dashboard.png" alt="FraudGuard AI dashboard with transaction volume and threat analysis" fill sizes="(min-width: 1024px) 1000px, 90vw" className="object-cover object-top" />
              </div>
            </div>
          </BentoCard>
        </div>
      </Frame>
    </section>
  );
}

const agentItems = [
  {
    id: "investigator",
    title: "Investigator",
    body: "For payments held for review, an LLM agent runs read-only checks (customer history, merchant stats, model explanation, what-if re-scoring) and writes a case file. Every claim must cite a tool call that really ran, and it must list what argues against its own recommendation. It only advises.",
    tag: "Advisory, never decides",
  },
  {
    id: "sparring",
    title: "Sparring Loop",
    body: "On demand or nightly, we attack your own configuration with known-fraud patterns: misspelled names, off-hours shifts, split payments. Plain code replays every bypass, proposes a fix in a closed rule format, and backtests it on good traffic. You approve, shadow or reject.",
    tag: "You approve every rule",
  },
  {
    id: "agent-payments",
    title: "Agent payments",
    body: "When an AI agent buys on someone's behalf, send its mandate with the payment. We flag spend over the limit, merchants outside the mandate, expired mandates and one agent fanning out across many customers.",
    tag: "Mandate-aware scoring",
  },
];

export function Agents() {
  return (
    <section id="agents" className={`scroll-mt-20 ${section}`}>
      <Frame className="py-20 sm:py-28">
        <Heading
          lead="Agents that work for your risk team."
          rest="The scoring path stays a fast model. Language models only investigate the uncertain cases and probe your rules, and a person makes every call."
        />
        <div className="mt-10 grid gap-3 sm:mt-14 md:grid-cols-3">
          {agentItems.map((a) => (
            <motion.div key={a.id} {...reveal} className="flex flex-col rounded-xl border border-white/[0.08] bg-[#0A0A0A] p-6 sm:p-7">
              <span className="w-fit rounded-full border border-cyan-400/30 bg-cyan-400/10 px-3 py-1 text-xs font-medium text-cyan-300">{a.tag}</span>
              <h3 className="mt-5 text-lg font-medium text-white">{a.title}</h3>
              <p className="mt-3 flex-1 text-sm leading-relaxed text-slate-400">{a.body}</p>
              <Link href={`/docs#${a.id}`} className="group mt-6 inline-flex items-center gap-1 text-sm font-medium text-cyan-400 hover:text-cyan-300">
                How it works <Chevron className="h-3.5 w-3.5" />
              </Link>
            </motion.div>
          ))}
        </div>

        <dl className="mt-10 grid gap-6 border-t border-white/[0.08] pt-8 sm:grid-cols-3">
          {[
            ["0.785 vs 0.006", "PR-AUC of the new model vs the previous pipeline, same 60,000-row test sample"],
            ["90% recall", "of fraud caught while reviewing 1% of traffic, on the same sample"],
            ["Simulated data", "Measured on the Sparkov benchmark. These are pipeline results, not a real-world catch-rate claim."],
          ].map(([v, l]) => (
            <div key={v} className="flex flex-col-reverse justify-end gap-1.5">
              <dt className="max-w-[40ch] text-sm leading-relaxed text-slate-400">{l}</dt>
              <dd className="text-xl font-medium tabular-nums text-white">{v}</dd>
            </div>
          ))}
        </dl>
      </Frame>
    </section>
  );
}

const stats = [
  { value: "19 ms", label: "median scoring time, SHAP included" },
  { value: "28 ms", label: "95th percentile scoring time" },
  { value: "0 - 100", label: "risk score on every payment" },
  { value: "100", label: "transactions per CSV audit" },
];

const rays = Array.from({ length: 73 }, (_, i) => {
  const a = Math.PI + (i / 72) * Math.PI;
  const len = 250 + ((i * 47) % 190);
  const f = (n: number) => n.toFixed(1);
  return {
    x1: f(600 + Math.cos(a) * 30), y1: f(470 + Math.sin(a) * 30),
    x2: f(600 + Math.cos(a) * len * 1.35), y2: f(470 + Math.sin(a) * len),
  };
});

export function Stats() {
  return (
    <section className={`relative overflow-hidden ${section}`}>
      <div aria-hidden className="pointer-events-none absolute inset-0 bg-[radial-gradient(75%_75%_at_50%_108%,rgba(34,211,238,0.28),rgba(8,145,178,0.10)_52%,transparent_80%)]" />
      <Frame className="relative !px-0 pt-20 sm:pt-28">
        <h2 className="mx-auto max-w-[18ch] px-5 text-center text-3xl font-medium leading-tight tracking-[-0.02em] text-white sm:text-[2.75rem]">
          Fast enough to sit in your checkout
        </h2>
        <dl className="mt-12 grid grid-cols-2 border-y border-white/[0.07] sm:mt-16 lg:grid-cols-4">
          {stats.map((s) => (
            <div key={s.label} className="flex flex-col-reverse justify-end gap-2 border-white/[0.07] px-4 py-7 text-center odd:border-r max-lg:[&:nth-child(-n+2)]:border-b lg:border-r lg:last:border-r-0">
              <dt className="mx-auto max-w-[22ch] text-xs leading-relaxed text-slate-400">{s.label}</dt>
              <dd className="whitespace-nowrap text-2xl font-medium tabular-nums tracking-tight text-white sm:text-4xl">{s.value}</dd>
            </div>
          ))}
        </dl>
        <p className="mt-4 px-5 text-center text-[11px] text-slate-500">
          Latency is server-side, measured in-process, and excludes network time.
        </p>
        <svg aria-hidden className="mx-auto mt-2 block h-48 w-full sm:h-72" viewBox="0 0 1200 470" preserveAspectRatio="xMidYMax slice">
          <defs>
            <radialGradient id="ray" gradientUnits="userSpaceOnUse" cx="600" cy="470" r="520">
              <stop offset="0" stopColor="#cffafe" stopOpacity="0.95" />
              <stop offset="0.35" stopColor="#22d3ee" stopOpacity="0.55" />
              <stop offset="1" stopColor="#2563eb" stopOpacity="0" />
            </radialGradient>
          </defs>
          {rays.map((r, i) => (
            <line key={i} {...r} stroke="url(#ray)" strokeWidth="1.1" />
          ))}
        </svg>
      </Frame>
    </section>
  );
}

const facts = [
  { value: "$4,850", label: "to a crypto exchange, from Moscow over a VPN, at 3 AM" },
  { value: "90 / 100", label: "risk score returned by the model" },
  { value: "Blocked", label: "with geographic anomaly as the top SHAP driver" },
];

export function Demo() {
  const video = useRef<HTMLVideoElement>(null);
  const [started, setStarted] = useState(false);

  const play = () => {
    const el = video.current;
    if (!el) return;
    setStarted(true);
    el.focus();
    el.play().catch(() => setStarted(false));
  };

  return (
    <section id="demo" className={`scroll-mt-20 ${section}`}>
      <Frame className="py-20 sm:py-28">
        <div className="flex flex-col items-start gap-7 md:flex-row md:items-end md:justify-between">
          <Heading
            lead="See it block a risky payment."
            rest="A case from our adversarial test run: scored, explained and stopped."
          />
          <Button href="/signup" className="flex-shrink-0">Run your own scan</Button>
        </div>

        <motion.div {...reveal} className="relative mt-10 aspect-video overflow-hidden rounded-xl border border-white/10 bg-black sm:mt-14">
          <video
            ref={video}
            className="h-full w-full object-cover"
            src="/marketing/brag.mp4"
            poster="/marketing/brag-poster.jpg"
            preload="none"
            playsInline
            controls={started}
            aria-label="FraudGuard AI product video"
            onPlay={() => setStarted(true)}
          />
          {!started && (
            <button
              type="button"
              onClick={play}
              aria-label="Play the FraudGuard AI product video"
              className="group absolute inset-0 grid place-items-center bg-black/25 hover:bg-black/10 focus-visible:outline-2 focus-visible:-outline-offset-4 focus-visible:outline-cyan-400"
            >
              <span className="grid h-16 w-16 place-items-center rounded-full border border-white/30 bg-black/60 text-white backdrop-blur-md transition-transform group-hover:scale-110 sm:h-20 sm:w-20">
                <svg aria-hidden className="ml-1 h-7 w-7" viewBox="0 0 24 24" fill="currentColor">
                  <path d="M8 5.5v13l11-6.5z" />
                </svg>
              </span>
            </button>
          )}
        </motion.div>

        <dl className="mt-6 grid gap-5 sm:grid-cols-3 sm:gap-8">
          {facts.map((f) => (
            <div key={f.value} className="flex flex-col-reverse justify-end gap-1.5">
              <dt className="max-w-[34ch] text-sm leading-relaxed text-slate-400">{f.label}</dt>
              <dd className="text-xl font-medium tabular-nums text-white">{f.value}</dd>
            </div>
          ))}
        </dl>
      </Frame>
    </section>
  );
}

const security = [
  {
    title: "Zero-Knowledge Architecture.",
    desc: "We never store raw PII or credit card numbers. Data is instantly converted into PCA-anonymized feature vectors before hitting our inference engine.",
    href: "/privacy",
    link: "Privacy policy",
    icon: "M12 15v2m-6 4h12a2 2 0 002-2v-6a2 2 0 00-2-2H6a2 2 0 00-2 2v6a2 2 0 002 2zm10-10V7a4 4 0 00-8 0v4h8z",
  },
  {
    title: "Global Compliance.",
    desc: "Built from the ground up to exceed GDPR, CCPA, and SOC 2 Type II standards. Your data sovereignty is guaranteed by isolated processing regions.",
    href: "/terms",
    link: "Terms of service",
    icon: "M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z",
  },
  {
    title: "Graceful Degradation.",
    desc: "Scoring degrades gracefully: if the database is unreachable, transactions are still scored so your checkout flow keeps moving.",
    href: "/status",
    link: "System status",
    icon: "M19.428 15.428a2 2 0 00-1.022-.547l-2.387-.477a6 6 0 00-3.86.517l-.318.158a6 6 0 01-3.86.517L6.05 15.21a2 2 0 00-1.806.547M8 4h8l-1 1v5.172a2 2 0 00.586 1.414l5 5c1.26 1.26.367 3.414-1.415 3.414H4.828c-1.782 0-2.674-2.154-1.414-3.414l5-5A2 2 0 009 10.172V5L8 4z",
  },
];

export function Security() {
  return (
    <section id="security" className={`scroll-mt-20 ${section}`}>
      <Frame className="py-20 sm:py-28">
        <Heading
          lead="Secure by default."
          rest="A privacy-first architecture that protects your transactions without compromising your users' sensitive data."
        />
        <ul className="mt-10 grid grid-cols-1 gap-10 sm:mt-14 md:grid-cols-3 md:gap-8">
          {security.map((item) => (
            <li key={item.title} className="flex flex-col">
              <span className="grid h-10 w-10 place-items-center rounded-lg border border-white/10 bg-cyan-400/10 text-cyan-400">
                <svg aria-hidden className="h-5 w-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d={item.icon} />
                </svg>
              </span>
              <p className="mt-5 flex-1 text-sm leading-relaxed text-slate-400">
                <strong className="font-medium text-white">{item.title}</strong> {item.desc}
              </p>
              <Link href={item.href} className="group mt-5 inline-flex w-fit items-center gap-1 text-sm font-medium text-cyan-400 hover:text-cyan-300">
                {item.link}
                <Chevron className="h-3.5 w-3.5" />
              </Link>
            </li>
          ))}
        </ul>
      </Frame>
    </section>
  );
}

const plans = [
  {
    name: "Developer",
    price: "$0",
    blurb: "For trying the model on your own transactions.",
    features: ["100 API Scans / month", "Standard ML Inference", "Dashboard Access"],
    href: "/signup",
    cta: "Sign up free",
    featured: false,
  },
  {
    name: "Pro Scale",
    price: "$29",
    blurb: "For teams running fraud checks in production.",
    features: ["10,000 API Scans / month", "SHAP Explainability Insights", "Bulk CSV Auditing", "Global Threat Map Access"],
    href: "/signup?plan=pro",
    cta: "Upgrade now",
    featured: true,
  },
];

export function Pricing() {
  return (
    <section id="pricing" className={`scroll-mt-20 ${section}`}>
      <Frame className="py-20 sm:py-28">
        <Heading lead="Transparent pricing." rest="Start free, scale as your volume grows." />
        <div className="mt-10 grid gap-3 sm:mt-14 md:grid-cols-2">
          {plans.map((plan) => (
            <div
              key={plan.name}
              className={`relative flex flex-col overflow-hidden rounded-xl border bg-[#0A0A0A] p-7 sm:p-9 ${plan.featured ? "border-cyan-400/30" : "border-white/[0.08]"}`}
            >
              {plan.featured && (
                <div aria-hidden className="pointer-events-none absolute inset-0 bg-[radial-gradient(110%_80%_at_100%_0%,rgba(34,211,238,0.22),rgba(37,99,235,0.08)_48%,transparent_75%)]" />
              )}
              <div className="relative flex items-center justify-between">
                <h3 className="text-lg font-medium text-white">{plan.name}</h3>
                {plan.featured && (
                  <span className="rounded-full border border-cyan-400/30 bg-cyan-400/10 px-3 py-1 text-xs font-medium text-cyan-300">Most popular</span>
                )}
              </div>
              <p className="relative mt-2 text-sm text-slate-400">{plan.blurb}</p>
              <div className="relative mt-7 flex items-baseline gap-1.5 border-b border-white/[0.08] pb-7">
                <span className="text-5xl font-medium tabular-nums tracking-tight text-white">{plan.price}</span>
                <span className="text-sm text-slate-500">/ month</span>
              </div>
              <ul className="relative my-7 flex-1 space-y-3.5">
                {plan.features.map((f) => (
                  <li key={f} className="flex items-center gap-3 text-sm text-slate-300">
                    <svg aria-hidden className="h-4 w-4 flex-shrink-0 text-cyan-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                      <path d="M5 13l4 4L19 7" />
                    </svg>
                    {f}
                  </li>
                ))}
              </ul>
              <Button href={plan.href} variant={plan.featured ? "primary" : "secondary"} className="relative w-full py-3">
                {plan.cta}
              </Button>
            </div>
          ))}
        </div>
      </Frame>
    </section>
  );
}
