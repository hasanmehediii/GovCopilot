import type { Metadata } from "next";
import Link from "next/link";
import { Sprout, ArrowUpRight } from "lucide-react";
import "@fontsource/noto-sans-bengali/400.css";
import "@fontsource/noto-sans-bengali/600.css";
import "./globals.css";
import { Navigation } from "@/components/navigation";
import { LanguageToggle } from "@/components/language-toggle";
import { LocaleProvider } from "@/components/locale-provider";
import { messages } from "@/lib/i18n";
import { getLocale } from "@/lib/locale";

export const metadata: Metadata = {
  title: { default: "GovCopilot · Dhara", template: "%s · GovCopilot" },
  description: "Local, evidence-grounded tools for Bangladesh public servants.",
};

export default async function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  const locale = await getLocale();
  const t = messages[locale].layout;
  const apiDocsUrl = process.env.API_DOCS_URL || "http://127.0.0.1:8000/docs";
  return <html lang={locale}><body className="antialiased"><LocaleProvider locale={locale}>
    <a href="#main-content" className="sr-only fixed top-3 left-3 z-50 rounded-lg bg-white p-3 text-emerald-950 shadow focus:not-sr-only">{t.skip}</a>
    <div className="min-h-screen lg:grid lg:grid-cols-[235px_1fr]">
      <aside className="border-b border-slate-200 bg-white p-5 lg:sticky lg:top-0 lg:flex lg:h-screen lg:flex-col lg:border-r lg:border-b-0 lg:p-6">
        <Link href="/dashboard" className="mb-8 flex items-center gap-3">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-900 text-white"><Sprout size={24} /></span>
          <span><span className="block text-lg font-bold tracking-tight">GovCopilot</span><span lang="bn" className="text-xs text-slate-500">ধারা · Dhara</span></span>
        </Link>
        <Navigation />
        <div className="mt-auto hidden pt-10 text-xs leading-relaxed text-slate-500 lg:block">
          <div className="mb-3 h-px bg-slate-100" />
          <span className="font-semibold text-emerald-800">{t.footerTitle}</span>
          <p className="mt-2">{t.footerLine1}<br />{t.footerLine2}</p>
        </div>
      </aside>
      <div className="min-w-0">
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-white/70 px-6 py-5 lg:px-10">
          <span className="text-xs text-slate-500">{t.workspace} <span className="mx-2 text-slate-300">/</span> {t.environment}</span>
          <div className="flex items-center gap-4">
            <LanguageToggle locale={locale} />
            <a className="flex items-center gap-1 text-xs font-semibold text-emerald-800" href={apiDocsUrl} target="_blank" rel="noreferrer">{t.apiDocs} <ArrowUpRight size={14} /></a>
          </div>
        </header>
        <main id="main-content" tabIndex={-1} className="mx-auto max-w-7xl p-4 sm:p-6 lg:p-10">{children}</main>
      </div>
    </div>
  </LocaleProvider></body></html>;
}
