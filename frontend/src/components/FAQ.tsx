"use client";

import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Frame, Heading } from "@/components/marketing/ui";

const faqs = [
  {
    q: "How fast is scoring?",
    a: "The XGBoost model is loaded once at startup and kept in memory, so there are no per-request cold loads. In our benchmark (scripts/bench_latency.py, in-process, excluding network) median server-side time including SHAP explanations is about 16 ms, with p95 around 19 ms. Real-world latency also depends on your network distance to the API.",
  },
  {
    q: "What happens if the FraudGuard API goes down?",
    a: "We practice 'fail-open' architecture. In the highly unlikely event of an outage, our SDK will automatically default to approving the transaction so your revenue stream is never interrupted by our systems."
  },
  {
    q: "Does FraudGuard AI train on my customer data?",
    a: "No. We do not train shared models on your transactions. The scoring model is trained offline on a public simulated benchmark, and the analyst labels you add stay in your own tenant."
  },
  {
    q: "Is an AI deciding whether to block my customers?",
    a: "No. The score comes from a fast gradient-boosted model plus explicit rules. The AI investigator only writes an advisory case file for held payments, with every claim tied to a recorded check, and the Sparring Loop only proposes rules that you approve, shadow or reject. If the language model is unavailable, payments simply stay in your normal review queue."
  },
  {
    q: "How accurate is the model?",
    a: "On the Sparkov benchmark the current model reaches PR-AUC 0.785 and catches about 90% of fraud while reviewing 1% of transactions, against 0.006 for the previous pipeline on the same sample. Sparkov is simulated data, so treat this as proof the pipeline works, not as a promise about your real traffic."
  },
  {
    q: "Can I customize what gets blocked?",
    a: "Yes. Pro users have full access to our Rules Engine. You can set custom SHAP thresholds (e.g., 'Block if Risk > 85% AND Location = Mismatch') to tailor the AI to your specific business risk tolerance."
  }
];

export default function FAQ() {
  const [openIndex, setOpenIndex] = useState<number | null>(0); // First one open by default

  return (
    <section id="faq" className="relative z-10 scroll-mt-20 border-t border-white/[0.07] bg-black">
      <Frame className="py-20 sm:py-28">
        <Heading lead="Common questions." rest="Everything you need to know about integrating FraudGuard AI." />
        <div className="mt-10 border-t border-white/[0.08] sm:mt-14">
          {faqs.map((faq, i) => {
            const isOpen = openIndex === i;
            return (
              <div key={faq.q} className="border-b border-white/[0.08]">
                <h3>
                  <button
                    type="button"
                    onClick={() => setOpenIndex(isOpen ? null : i)}
                    aria-expanded={isOpen}
                    className="group flex w-full select-none items-center justify-between gap-4 py-5 text-left text-[15px] font-medium text-white hover:text-cyan-300 sm:text-base"
                  >
                    {faq.q}
                    <span
                      aria-hidden
                      className={`grid h-8 w-8 flex-shrink-0 place-items-center rounded-lg transition-transform !duration-200 ${
                        isOpen ? "rotate-45 bg-cyan-600 text-white" : "bg-cyan-400/10 text-cyan-400"
                      }`}
                    >
                      <svg className="h-4 w-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 5v14m7-7H5" />
                      </svg>
                    </span>
                  </button>
                </h3>
                <AnimatePresence initial={false}>
                  {isOpen && (
                    <motion.div
                      initial={{ height: 0, opacity: 0 }}
                      animate={{ height: "auto", opacity: 1 }}
                      exit={{ height: 0, opacity: 0 }}
                      transition={{ duration: 0.3, ease: "easeInOut" }}
                      className="overflow-hidden"
                    >
                      <p className="max-w-[72ch] pb-6 text-sm leading-relaxed text-slate-400">{faq.a}</p>
                    </motion.div>
                  )}
                </AnimatePresence>
              </div>
            );
          })}
        </div>
      </Frame>
    </section>
  );
}
