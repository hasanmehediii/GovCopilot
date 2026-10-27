import type { Metadata } from "next";
import Link from "next/link";
import { Sprout, ArrowUpRight } from "lucide-react";
import "@fontsource/noto-sans-bengali/400.css";
import "@fontsource/noto-sans-bengali/600.css";
import "./globals.css";
import { Navigation } from "@/components/navigation";

export const metadata: Metadata = {
  title: { default: "GovCopilot · Dhara", template: "%s · GovCopilot" },
  description: "Local, evidence-grounded tools for Bangladesh public servants.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><body className="antialiased">
    <div className="min-h-screen lg:grid lg:grid-cols-[235px_1fr]">
      <aside className="border-b border-slate-200 bg-white p-5 lg:sticky lg:top-0 lg:flex lg:h-screen lg:flex-col lg:border-r lg:border-b-0 lg:p-6">
        <Link href="/dashboard" className="mb-8 flex items-center gap-3">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-900 text-white"><Sprout size={24} /></span>
          <span><span className="block text-lg font-bold tracking-tight">GovCopilot</span><span lang="bn" className="text-xs text-slate-500">ধারা · Dhara</span></span>
        </Link>
        <Navigation />
        <div className="mt-auto hidden pt-10 text-xs leading-relaxed text-slate-500 lg:block">
          <div className="mb-3 h-px bg-slate-100" />
          <span className="font-semibold text-emerald-800">Evidence first. Human approved.</span>
          <p className="mt-2">Independent development prototype.<br />Not an official government service.</p>
        </div>
      </aside>
      <div className="min-w-0">
        <header className="flex items-center justify-between border-b border-slate-200 bg-white/70 px-6 py-5 lg:px-10">
          <span className="text-xs text-slate-500">WORKSPACE <span className="mx-2 text-slate-300">/</span> Local development</span>
          <a className="flex items-center gap-1 text-xs font-semibold text-emerald-800" href="http://127.0.0.1:8000/docs" target="_blank" rel="noreferrer">API docs <ArrowUpRight size={14} /></a>
        </header>
        <main id="main-content" className="mx-auto max-w-7xl p-6 lg:p-10">{children}</main>
      </div>
    </div>
  </body></html>;
}
