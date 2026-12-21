import type { Metadata } from "next";
import Link from "next/link";
import { Frame } from "@/components/marketing/ui";

export const metadata: Metadata = {
  title: "Technical docs - FraudGuard AI",
  description:
    "How FraudGuard AI scores transactions, how the AI Investigator and Sparring Loop work, agent payment mandates, endpoints and configuration.",
};

const toc = [
  ["architecture", "Architecture"],
  ["scoring", "Scoring model"],
  ["analyze", "Analyze API"],
  ["investigator", "Investigator"],
  ["sparring", "Sparring Loop"],
  ["agent-payments", "Agent payments"],
  ["outcomes", "Outcomes"],
  ["config", "Configuration"],
  ["limits", "Limits"],
] as const;

const code = "overflow-x-auto rounded-xl border border-white/10 bg-[#0A0A0A] p-4 font-mono text-[12.5px] leading-relaxed text-slate-300";
const th = "px-3 py-2 text-left text-xs font-medium uppercase tracking-wider text-slate-500";
const td = "px-3 py-2.5 align-top text-sm text-slate-300";

function H2({ id, children }: { id: string; children: React.ReactNode }) {
  return (
    <h2 id={id} className="mt-16 scroll-mt-24 border-t border-white/[0.07] pt-10 text-2xl font-medium tracking-tight text-white first:mt-0 first:border-0 first:pt-0">
      {children}
    </h2>
  );
}

function Table({ head, rows }: { head: string[]; rows: string[][] }) {
  return (
    <div className="mt-4 overflow-x-auto rounded-xl border border-white/10">
      <table className="w-full min-w-[32rem] border-collapse">
        <thead className="bg-[#0A0A0A]">
          <tr>{head.map((h) => <th key={h} className={th}>{h}</th>)}</tr>
        </thead>
        <tbody className="divide-y divide-white/[0.06]">
          {rows.map((r) => (
            <tr key={r[0]}>
              {r.map((c, i) => (
                <td key={i} className={`${td} ${i === 0 ? "font-mono text-[13px] text-cyan-300" : ""}`}>{c}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

const p = "mt-4 max-w-3xl text-[15px] leading-relaxed text-slate-400";

const architecture = `every transaction  ->  TIER 1  Scorer (~16 ms)
                      calibrated gradient-boosted trees on named features
                      + explicit rule hits (score = max(model, rules, tenant rules, mandate flags))
                          |            |             |
                       approve        hold          block
                                       | on demand
                      TIER 2  Investigator (seconds, advisory)
                      read-only tools -> cited case file -> analyst decides
                                       |
                      TIER 3  Sparring Loop (on demand / nightly)
                      attacker -> referee -> defender -> backtest -> you approve`;

const analyzeReq = `POST /api/v1/analyze        X-API-Key: <key>
{
  "amount": 4850,
  "merchant": "Crypto Exchange",
  "location": "Moscow, Russia (VPN)",
  "time": "2026-03-22 03:00",
  "category": "misc_net",          // optional, improves scoring
  "customer_ref": "c_8f2a...",     // optional hashed customer id, enables history features
  "initiator": {                   // optional, set when an AI agent made the payment
    "type": "agent",
    "agent_id": "shopper-bot-7",
    "mandate_limit": 500,
    "mandate_merchants": ["Acme Store"],
    "mandate_expires": "2026-12-31T00:00:00"
  }
}`;

const analyzeRes = `{
  "transaction_id": "uuid",
  "risk_score": 90,                // 0-100, max of every signal below
  "status": "BLOCK_TRANSACTION",   // APPROVED | PENDING_REVIEW | BLOCK_TRANSACTION
  "is_fraud": true,
  "ml_score": 7,                   // model alone (null if the model is unavailable)
  "rule_hits": ["high_risk_location_keyword", "amount_over_2k", "off_hours_0_to_5"],
  "shadow_rule_hits": [],          // approved-in-shadow tenant rules (logged, not enforced)
  "mandate_flags": [],             // agent mandate problems
  "risk_factors": [{ "feature": "Transaction amount", "contribution": 0.31 }],
  "applied_rules": { "review_threshold": 30, "block_threshold": 70 },
  "db_available": true
}`;

const ruleExample = `{ "kind": "normalize_keywords" }
{ "kind": "velocity", "count_1h_gte": 3, "sum_1h_gte": 1500, "min_score": 30 }
{ "kind": "high_amount", "amount_gte": 1000, "min_score": 30 }
{ "kind": "night_amount", "amount_gte": 500, "hour_from": 0, "hour_to": 5, "min_score": 30 }`;

const caseFile = `{
  "recommendation": "review",
  "summary": "Third card-not-present charge in 6 minutes.",
  "evidence": [
    { "claim": "3 transactions in 6 minutes", "tool": "get_customer_history", "call_id": "c1" }
  ],
  "against": ["Amount is within the customer's normal range"],
  "would_change_my_mind": "A travel booking by this customer in the last 30 days"
}`;

export default function DocsPage() {
  return (
    <div className="min-h-screen bg-black pt-28 text-white selection:bg-cyan-500/30">
      <Frame className="pb-24">
        <div className="grid gap-10 lg:grid-cols-[14rem_1fr]">
          <nav aria-label="On this page" className="hidden lg:block">
            <div className="sticky top-28 space-y-1 text-sm">
              <p className="mb-3 text-xs font-medium uppercase tracking-widest text-slate-500">Technical docs</p>
              {toc.map(([id, label]) => (
                <a key={id} href={`#${id}`} className="block rounded-md px-2 py-1.5 text-slate-400 hover:bg-white/5 hover:text-white">
                  {label}
                </a>
              ))}
              <Link href="/api-docs" className="mt-4 block rounded-md px-2 py-1.5 text-cyan-400 hover:bg-white/5">Scoring API reference</Link>
            </div>
          </nav>

          <article className="min-w-0 pb-10">
            <h1 className="text-4xl font-medium tracking-tight">How FraudGuard AI works</h1>
            <p className={p}>
              A fast model scores every payment. Language models are used only where they add value (investigating held
              payments and probing your rules), they cannot approve or block anything on their own, and the system keeps
              working when they are unavailable.
            </p>

            <H2 id="architecture">Architecture</H2>
            <pre className={`${code} mt-4`}>{architecture}</pre>
            <p className={p}>
              Frontend: Next.js on Vercel. Backend: FastAPI on Render, with Postgres. Scoring, rules and mandate checks run
              inside <span className="font-mono text-slate-300">POST /api/v1/analyze</span>. Investigations run in a background task and
              never block that request.
            </p>

            <H2 id="scoring">Scoring model</H2>
            <p className={p}>
              The current model (v2) is an XGBoost classifier on eleven named features, calibrated with isotonic regression so
              scores read as probabilities. The same function (<span className="font-mono text-slate-300">features.build_features</span>) builds
              features for training and serving, so the two cannot drift apart. The previous model remains as an automatic fallback.
            </p>
            <Table
              head={["Feature group", "Features"]}
              rows={[
                ["Transaction", "log amount, hour of day (sine/cosine), day of week, merchant category"],
                ["Customer baseline", "transactions in the last 1h and 24h, amount vs the customer's 30-day median, seconds since previous"],
                ["Novelty", "first time at this merchant, first time in this category"],
              ]}
            />
            <p className={p}>
              History features need a stable <span className="font-mono text-slate-300">customer_ref</span>. Without one they are missing and the model
              handles that natively. Keyword rules are reported separately as <span className="font-mono text-slate-300">rule_hits</span>; the final score is the
              highest of the model, the rules, your approved tenant rules and any mandate flags.
            </p>
            <Table
              head={["Benchmark (same 60,000-row sample)", "PR-AUC", "Recall at 1% review rate"]}
              rows={[
                ["v2 model", "0.785", "0.905"],
                ["Previous pipeline", "0.006", "0.004"],
              ]}
            />
            <p className={p}>
              Measured on the simulated Sparkov dataset, with a time-ordered split. The previous model was never trained on this
              data, so the gap shows it does not transfer, not what you should expect on your traffic. In-process latency: median 16 ms,
              p95 19 ms.
            </p>

            <H2 id="analyze">Analyze API</H2>
            <p className={p}>Old payloads keep working; the new fields are optional.</p>
            <pre className={`${code} mt-4`}>{analyzeReq}</pre>
            <pre className={`${code} mt-4`}>{analyzeRes}</pre>

            <H2 id="investigator">Investigator</H2>
            <p className={p}>
              For a held payment, an analyst can start an investigation from the ledger. An LLM (Groq, default
              <span className="font-mono text-slate-300"> llama-3.3-70b-versatile</span>) calls read-only tools and returns a structured case file.
            </p>
            <Table
              head={["Tool", "What it returns"]}
              rows={[
                ["get_customer_history", "recent payments for this customer (or tenant), counts, median amount, first-time-merchant flag"],
                ["get_merchant_stats", "how this merchant appeared in your traffic, including analyst-labelled fraud"],
                ["get_model_explanation", "model score, rule hits and top contributing factors"],
                ["run_counterfactual", "re-scores with a different amount, time or location"],
              ]}
            />
            <pre className={`${code} mt-4`}>{caseFile}</pre>
            <ul className="mt-4 max-w-3xl list-disc space-y-1.5 pl-5 text-[15px] text-slate-400">
              <li>Tools take no transaction or user id from the model, so scope is fixed to one transaction in one tenant.</li>
              <li>Merchant and location text is untrusted: it is sanitized, truncated and passed only as delimited data.</li>
              <li>Output is schema-validated. Each evidence item must cite a tool call that actually ran, with the matching tool name, and <span className="font-mono text-slate-300">against</span> cannot be empty.</li>
              <li>Provider errors, timeouts or invalid output leave the payment in the normal review queue. There is a per-user daily cap.</li>
            </ul>
            <Table
              head={["Endpoint", "Purpose"]}
              rows={[
                ["POST /api/v1/transactions/{id}/investigate?user_id=", "queue an investigation (202), 503 if not configured, 429 over the daily cap"],
                ["GET /api/v1/transactions/{id}/case-file?user_id=", "status none / pending / ready / failed, and the case file"],
              ]}
            />

            <H2 id="sparring">Sparring Loop</H2>
            <p className={p}>
              Most products learn about a blind spot from chargebacks weeks later. Sparring looks for yours on demand or nightly
              (Pro). It attacks only your own tenant&apos;s configuration, in a sandbox, with known-fraud patterns; nothing is sent to a payment processor.
            </p>
            <ol className="mt-4 max-w-3xl list-decimal space-y-1.5 pl-5 text-[15px] text-slate-400">
              <li><strong className="text-slate-200">Attacker.</strong> A fixed library changes how a known fraud is presented: misspelling merchant and location, moving it out of off-hours, capping the amount, splitting it into several payments. An LLM can propose extra parameter sets, but only inside bounded parameters.</li>
              <li><strong className="text-slate-200">Referee.</strong> Plain code replays every attack against your current rules. A bypass counts only if every payment in the attack is approved. Bypasses are grouped into holes with a success rate and dollar exposure.</li>
              <li><strong className="text-slate-200">Defender.</strong> Proposes one fix per hole in a small rule format. Rules are data, validated against a closed schema, and can only raise a score, never lower it.</li>
              <li><strong className="text-slate-200">Backtest.</strong> Each candidate is replayed on a bundled sample of 720 good transactions. A fix is offered only if it closes bypasses and newly holds at most 1% of that sample.</li>
              <li><strong className="text-slate-200">You decide.</strong> Approve (enforced in <span className="font-mono text-slate-300">/analyze</span>), run in shadow (logged in <span className="font-mono text-slate-300">shadow_rule_hits</span>, not enforced) or reject.</li>
            </ol>
            <pre className={`${code} mt-4`}>{ruleExample}</pre>
            <p className={p}>
              Closed holes become regression checks: a retrain that reopens them fails <span className="font-mono text-slate-300">ml/train.py --gate</span>. Set
              <span className="font-mono text-slate-300"> SPARRING_NIGHTLY=1</span> on the backend to re-run every night for tenants that have used Sparring.
            </p>
            <Table
              head={["Endpoint", "Purpose"]}
              rows={[
                ["POST /api/v1/sparring/run?user_id=", "run the loop now (Pro)"],
                ["GET /api/v1/sparring/{user_id}", "holes and proposals with backtests"],
                ["POST /api/v1/sparring/proposals/{id}/decision", "body { user_id, decision: approve | shadow | reject }"],
              ]}
            />

            <H2 id="agent-payments">Agent payments</H2>
            <p className={p}>
              When an AI agent buys on a person&apos;s behalf, include <span className="font-mono text-slate-300">initiator</span> with its mandate. Checks only raise the score.
            </p>
            <Table
              head={["Flag", "Raised when", "Score floor"]}
              rows={[
                ["agent_without_mandate", "agent payment with no limit, merchants or expiry", "40"],
                ["agent_over_mandate_limit", "amount above mandate_limit", "80"],
                ["agent_merchant_not_in_mandate", "merchant not in mandate_merchants", "70"],
                ["agent_mandate_expired", "mandate_expires is in the past or unreadable", "80"],
                ["agent_cross_customer_velocity", "one agent served 5 or more distinct customers within an hour", "50"],
              ]}
            />

            <H2 id="outcomes">Outcomes</H2>
            <p className={p}>
              Label a payment as fraud or legitimate with <span className="font-mono text-slate-300">POST /api/v1/transactions/{"{id}"}/outcome</span> (body
              {" "}<span className="font-mono text-slate-300">{"{ user_id, label }"}</span>) or from the ledger. Labelled frauds from your own traffic are added to the Sparring attack seeds.
            </p>

            <H2 id="config">Configuration</H2>
            <Table
              head={["Variable", "Where", "Purpose"]}
              rows={[
                ["GROQ_API_KEY", "backend", "enables the Investigator and LLM-assisted Sparring (free key at console.groq.com)"],
                ["GROQ_MODEL", "backend", "default llama-3.3-70b-versatile"],
                ["INVESTIGATIONS_PER_DAY", "backend", "per-user daily cap, default 20"],
                ["FRAUD_MODEL_VERSION", "backend", "set to legacy to force the previous model"],
                ["SPARRING_NIGHTLY", "backend", "set to 1 to run Sparring nightly (00:10 UTC)"],
                ["NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY", "frontend", "enables sign in; passkeys, SSO and social login are enabled in the Clerk dashboard"],
              ]}
            />

            <H2 id="limits">Limits</H2>
            <ul className="mt-4 max-w-3xl list-disc space-y-1.5 pl-5 text-[15px] text-slate-400">
              <li>The v2 model was trained on simulated data. Validate on your own labelled traffic before relying on it.</li>
              <li>Merchant categories outside the 14 training categories are treated as &quot;other&quot; and can shift scores.</li>
              <li>There are no geography features yet; location is handled by rules.</li>
              <li>Investigations are advisory and rate-limited. Similar-case search is not available.</li>
              <li>Sparring tests the patterns in its attack library plus your labelled frauds; it is not a proof that no bypass exists.</li>
            </ul>
          </article>
        </div>
      </Frame>
    </div>
  );
}
