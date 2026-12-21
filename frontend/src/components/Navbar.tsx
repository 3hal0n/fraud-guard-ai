"use client";

import Link from "next/link";
import Image from "next/image";
import React, { useEffect, useState } from "react";
import { useMotionValueEvent, useScroll } from "framer-motion";
import { usePathname } from "next/navigation";
import { SignedIn, SignedOut, UserButton } from "@clerk/nextjs";

const navLinks = [
  { id: "", label: "Home" },
  { id: "features", label: "Features" },
  { id: "how-it-works", label: "How It Works" },
  { id: "pricing", label: "Pricing" },
  { id: "faq", label: "FAQ" },
];

const primaryBtn =
  "whitespace-nowrap rounded-full bg-cyan-600 px-5 py-2 text-sm font-medium text-white hover:bg-cyan-500 active:scale-[0.98]";
const secondaryBtn =
  "whitespace-nowrap rounded-full px-4 py-2 text-sm font-medium text-slate-200 hover:bg-white/10 hover:text-white active:scale-[0.98]";

export default function Navbar() {
  const [open, setOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  const [active, setActive] = useState("");
  const pathname = usePathname();
  const clerkEnabled = Boolean(process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY);

  const { scrollY } = useScroll();
  useMotionValueEvent(scrollY, "change", (y) => setScrolled(y > 24));

  useEffect(() => {
    if (pathname !== "/") return;
    const observer = new IntersectionObserver(
      (entries) => {
        for (const e of entries) {
          if (e.isIntersecting) setActive(e.target.id === "home" ? "" : e.target.id);
        }
      },
      { rootMargin: "-45% 0px -50% 0px" },
    );
    ["home", ...navLinks.map((l) => l.id).filter(Boolean)].forEach((id) => {
      const el = document.getElementById(id);
      if (el) observer.observe(el);
    });
    return () => observer.disconnect();
  }, [pathname]);

  if (pathname.startsWith("/dashboard") || pathname === "/login" || pathname === "/signup") return null;

  const signedOutButtons = (
    <div className="hidden lg:flex items-center gap-1">
      <Link href="/login" className={secondaryBtn}>Sign in</Link>
      <Link href="/signup" className={primaryBtn}>Get Started</Link>
    </div>
  );

  return (
    <header className="pointer-events-none fixed inset-x-0 top-0 z-50 px-3 pt-3">
      <div
        className={`pointer-events-auto mx-auto flex items-center justify-between rounded-full border transition-[max-width,height,padding,background-color,border-color,box-shadow,backdrop-filter] !duration-500 !ease-[cubic-bezier(0.16,1,0.3,1)] ${
          scrolled || open
            ? "h-14 max-w-5xl border-white/10 bg-black/55 pl-4 pr-2 shadow-[0_10px_40px_rgba(0,0,0,0.5),inset_0_1px_0_rgba(255,255,255,0.08)] backdrop-blur-xl backdrop-saturate-150"
            : `h-16 border-transparent bg-transparent px-2 sm:px-3 ${pathname === "/" ? "max-w-7xl" : "max-w-5xl"}`
        }`}
      >
        <Link href="/" className="flex items-center gap-2.5 lg:flex-1">
          <Image src="/logo.svg" alt="" width={28} height={28} className="rounded-md flex-shrink-0" />
          <span className="text-white font-semibold tracking-tight text-base whitespace-nowrap">
            FraudGuard <span className="text-cyan-400">AI</span>
          </span>
        </Link>

        <nav aria-label="Main" className="hidden lg:flex items-center gap-0.5">
          {navLinks.map((l) => {
            const current = pathname === "/" ? active === l.id : pathname === `/${l.id}`;
            return (
              <Link
                key={l.label}
                href={l.id ? `/#${l.id}` : "/"}
                aria-current={current ? "true" : undefined}
                className={`whitespace-nowrap rounded-full px-3.5 py-2 text-[13px] ${
                  current
                    ? scrolled ? "bg-white/10 text-white" : "text-white"
                    : "text-slate-400 hover:text-white"
                }`}
              >
                {l.label}
              </Link>
            );
          })}
          <Link
            href="/docs"
            aria-current={pathname === "/docs" ? "true" : undefined}
            className={`whitespace-nowrap rounded-full px-3.5 py-2 text-[13px] ${pathname === "/docs" ? "text-white" : "text-slate-400 hover:text-white"}`}
          >
            Docs
          </Link>
        </nav>

        <div className="flex items-center justify-end gap-2 lg:flex-1">
          {clerkEnabled ? (
            <>
              <SignedIn>
                <div className="hidden lg:flex items-center gap-3">
                  <Link href="/dashboard" className={primaryBtn}>Dashboard</Link>
                  <UserButton />
                </div>
                <div className="lg:hidden">
                  <UserButton />
                </div>
              </SignedIn>
              <SignedOut>{signedOutButtons}</SignedOut>
            </>
          ) : (
            signedOutButtons
          )}

          <button
            aria-label={open ? "Close menu" : "Open menu"}
            aria-expanded={open}
            onClick={() => setOpen((s) => !s)}
            className="lg:hidden inline-flex items-center justify-center p-2 rounded-full text-slate-100 hover:bg-white/10"
          >
            <svg className={`${open ? "hidden" : "block"} h-5 w-5`} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round">
              <path d="M3 6h18M3 12h18M3 18h18" />
            </svg>
            <svg className={`${open ? "block" : "hidden"} h-5 w-5`} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round">
              <path d="M6 18L18 6M6 6l12 12" />
            </svg>
          </button>
        </div>
      </div>

      {open && (
        <div className="pointer-events-auto pointer-events-auto absolute top-[76px] left-1/2 -translate-x-1/2 w-[92%] max-w-md bg-black/90 backdrop-blur-xl border border-white/10 rounded-3xl p-3 z-40 lg:hidden">
            <nav className="flex flex-col gap-2 text-sm text-slate-200">
            <Link onClick={() => setOpen(false)} href="/#how-it-works" className="block px-3 py-2 rounded hover:bg-white/3 transition-colors cursor-pointer">How It Works</Link>
            <Link onClick={() => setOpen(false)} href="/#features" className="block px-3 py-2 rounded hover:bg-white/3 transition-colors cursor-pointer">Features</Link>
            <Link onClick={() => setOpen(false)} href="/#pricing" className="block px-3 py-2 rounded hover:bg-white/3 transition-colors cursor-pointer">Pricing</Link>
            <Link onClick={() => setOpen(false)} href="/#security" className="block px-3 py-2 rounded hover:bg-white/3 transition-colors cursor-pointer">Security</Link>
            <Link onClick={() => setOpen(false)} href="/#faq" className="block px-3 py-2 rounded hover:bg-white/3 transition-colors cursor-pointer">FAQ</Link>
            <Link onClick={() => setOpen(false)} href="/#final-cta" className="block px-3 py-2 rounded hover:bg-white/3 transition-colors cursor-pointer">Get Started</Link>
            <Link onClick={() => setOpen(false)} href="/docs" className="block px-3 py-2 rounded hover:bg-white/3 transition-colors cursor-pointer">Technical Docs</Link>
            <Link onClick={() => setOpen(false)} href="/api-docs" className="block px-3 py-2 rounded hover:bg-white/3 transition-colors cursor-pointer">API Docs</Link>
            <Link onClick={() => setOpen(false)} href="/status" className="block px-3 py-2 rounded hover:bg-white/3 transition-colors cursor-pointer">Status</Link>
            <hr className="my-2 border-white/10" />

            {clerkEnabled ? (
              <>
                <SignedOut>
                  <Link onClick={() => setOpen(false)} href="/login" className="block px-3 py-2 rounded hover:bg-white/3 transition-colors">Login</Link>
                  <Link onClick={() => setOpen(false)} href="/signup" className="mt-2 flex items-center justify-center w-full px-4 py-2 rounded-full bg-gradient-to-r from-teal-500 to-teal-600 text-white text-sm font-medium shadow cursor-pointer hover:scale-[1.02] transition-transform">Get Started</Link>
                </SignedOut>
                <SignedIn>
                  <Link onClick={() => setOpen(false)} href="/dashboard" className="block px-3 py-2 rounded hover:bg-white/3 transition-colors">Dashboard</Link>
                </SignedIn>
              </>
            ) : (
              <>
                <Link onClick={() => setOpen(false)} href="/login" className="block px-3 py-2 rounded hover:bg-white/3 transition-colors">Login</Link>
                <Link onClick={() => setOpen(false)} href="/signup" className="mt-2 flex items-center justify-center w-full px-4 py-2 rounded-full bg-gradient-to-r from-teal-500 to-teal-600 text-white text-sm font-medium shadow cursor-pointer hover:scale-[1.02] transition-transform">Get Started</Link>
              </>
            )}
          </nav>
        </div>
      )}
    </header>
  );
}
