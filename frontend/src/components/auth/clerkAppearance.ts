import type { Appearance } from "@clerk/types";

/**
 * Dark, Stripe-style theme for Clerk's <SignIn> / <SignUp>.
 * Colors follow the project tokens: card #0A0A0A, inputs #121214, accent cyan-400.
 * The surrounding AuthShell supplies the page title and the "create account" strip,
 * so Clerk's own header and sign-up/sign-in link are hidden. Clerk's branding line is left alone.
 */

/**
 * Clerk injects unlayered CSS, so every utility here carries Tailwind v4's `!` (important) suffix.
 * The suffix must be written literally: Tailwind only generates classes it can see in source.
 */
export const clerkAppearance: {
  layout: NonNullable<Appearance["layout"]>;
  variables: NonNullable<Appearance["variables"]>;
  elements: Record<string, string>;
} = {
  layout: {
    socialButtonsPlacement: "bottom",
    socialButtonsVariant: "blockButton",
    shimmer: false,
  },
  variables: {
    colorBackground: "#0A0A0A",
    colorText: "#F1F5F9",
    colorTextSecondary: "#94A3B8",
    colorInputBackground: "#121214",
    colorInputText: "#F8FAFC",
    colorPrimary: "#22D3EE",
    colorTextOnPrimaryBackground: "#031317",
    colorDanger: "#F87171",
    colorNeutral: "#E2E8F0",
    borderRadius: "0.5rem",
    fontFamily: "inherit",
    fontSize: "0.9375rem",
  },
  elements: {
    rootBox: "w-full! overflow-visible!",
    cardBox: "w-full! shadow-none! border-0! bg-transparent! overflow-visible!",
    card: "w-full! bg-transparent! shadow-none! border-0! p-0! gap-5!",
    header: "hidden!",
    main: "gap-5!",
    form: "gap-5!",
    formFieldLabel: "text-slate-300! font-medium! pl-0! ml-0!",
    formFieldInput:
      "h-11 bg-[#121214] border border-white/10 text-slate-50 placeholder:text-slate-500 shadow-none focus:border-cyan-400/60 focus:ring-2 focus:ring-cyan-400/20",
    formFieldAction: "text-cyan-400! hover:text-cyan-300! font-medium!",
    formFieldInputShowPasswordButton: "text-slate-400! hover:text-slate-200!",
    formButtonPrimary:
      "h-11 bg-cyan-400 hover:bg-cyan-300 text-[#031317] font-semibold shadow-none normal-case",
    dividerLine: "bg-white/10!",
    dividerText: "text-slate-400! text-sm!",
    socialButtonsBlockButton:
      "h-12 bg-transparent border border-white/10 hover:bg-white/5 text-slate-100 shadow-none",
    socialButtonsBlockButtonText: "text-slate-100! font-medium!",
    footer: "bg-transparent! mt-8! rounded-lg!",
    footerAction: "hidden!",
    footerActionLink: "text-cyan-400! hover:text-cyan-300!",
    identityPreview: "bg-[#121214]! border! border-white/10!",
    identityPreviewText: "text-slate-100!",
    identityPreviewEditButton: "text-cyan-400!",
    formResendCodeLink: "text-cyan-400! hover:text-cyan-300!",
    otpCodeFieldInput: "bg-[#121214]! border! border-white/10! text-slate-50!",
    alert: "bg-red-500/10! border! border-red-500/20! text-red-300!",
    alertText: "text-red-300!",
    formFieldErrorText: "text-red-400!",
    backLink: "text-cyan-400!",
  },
};
