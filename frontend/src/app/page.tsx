"use client";

import { MotionConfig } from "framer-motion";
import HowItWorks from "@/components/HowItWorks";
import FAQ from "@/components/FAQ";
import Hero from "@/components/marketing/Hero";
import {
  Agents,
  Capabilities,
  Demo,
  Pricing,
  Security,
  StackStrip,
  Stats,
} from "@/components/marketing/Sections";

export default function LandingPage() {
  return (
    <MotionConfig reducedMotion="user">
      <div className="min-h-screen overflow-x-hidden bg-black font-sans text-white selection:bg-cyan-500/30">
        <Hero />
        <StackStrip />
        <Capabilities />
        <Agents />
        <Stats />
        <HowItWorks />
        <Demo />
        <Security />
        <Pricing />
        <FAQ />
        <div id="final-cta" />
      </div>
    </MotionConfig>
  );
}
