"use client";

import { SignIn } from "@clerk/nextjs";
import AuthShell from "@/components/auth/AuthShell";
import { clerkAppearance } from "@/components/auth/clerkAppearance";

export default function LoginPage() {
  const clerkEnabled = Boolean(process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY);

  return (
    <AuthShell
      title="Sign in to your account"
      switchPrompt="New to FraudGuard?"
      switchLabel="Create account"
      switchHref="/signup"
    >
      {clerkEnabled ? (
        <SignIn
          routing="hash"
          afterSignInUrl="/dashboard"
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
