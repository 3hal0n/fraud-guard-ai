"use client";

import { Suspense } from "react";
import { useSearchParams } from "next/navigation";
import { SignUp } from "@clerk/nextjs";
import AuthShell from "@/components/auth/AuthShell";
import { clerkAppearance } from "@/components/auth/clerkAppearance";

function SignUpContent() {
  const searchParams = useSearchParams();
  const isPro = searchParams.get("plan") === "pro";
  const clerkEnabled = Boolean(process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY);

  return (
    <AuthShell
      title="Create your account"
      subtitle="Start protecting your transactions today"
      badge={isPro ? "Pro plan selected" : undefined}
      switchPrompt="Already have an account?"
      switchLabel="Sign in"
      switchHref="/login"
    >
      {clerkEnabled ? (
        <SignUp
          routing="hash"
          afterSignUpUrl="/dashboard"
          appearance={clerkAppearance}
        />
      ) : (
        <p className="text-sm text-slate-400">
          Authentication is not configured in this environment (missing Clerk publishable key).
        </p>
      )}
    </AuthShell>
  );
}

export default function SignUpPage() {
  return (
    <Suspense fallback={<div className="min-h-screen bg-black" />}>
      <SignUpContent />
    </Suspense>
  );
}
