import { Button, Frame, Heading } from "@/components/marketing/ui";

export default function FinalCTA() {
  return (
    <section className="relative overflow-hidden border-t border-white/[0.07] bg-black">
      <div aria-hidden className="pointer-events-none absolute inset-0 bg-[radial-gradient(70%_120%_at_100%_100%,rgba(34,211,238,0.32),rgba(37,99,235,0.12)_45%,transparent_75%)]" />
      <Frame className="relative py-20 sm:py-28">
        <Heading
          lead="Ready to secure your transactions?"
          rest="Join the hundreds of engineering teams using FraudGuard AI to eliminate chargebacks and protect their bottom line."
        />
        <div className="mt-8 flex flex-col gap-3 sm:flex-row">
          <Button href="/signup" className="py-3">Create free account</Button>
          <Button href="/contact" variant="secondary" className="bg-black/40 py-3">Contact sales</Button>
        </div>
      </Frame>
    </section>
  );
}
