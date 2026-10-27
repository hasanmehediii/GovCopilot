import Link from "next/link";
import { ArrowRight, BookOpenText, FileCheck2, Languages } from "lucide-react";
import { SystemStatus } from "@/components/system-status";
import { Button } from "@/components/ui/button";

export default function Dashboard() {
  return <div className="space-y-8">
    <div><p className="eyebrow mb-3">Your evidence workspace</p><h1 className="text-3xl font-semibold tracking-tight">Clarity for public service.</h1><p className="mt-3 max-w-2xl text-sm leading-relaxed text-slate-500">Find the source, understand the context, and keep people in control. Your local GovCopilot development environment starts here.</p></div>
    <div className="relative overflow-hidden rounded-2xl bg-emerald-950 p-7 text-white lg:p-9">
      <div className="absolute -top-16 -right-16 h-72 w-72 rounded-full border-[40px] border-white/5" aria-hidden />
      <p className="text-xs font-semibold tracking-widest text-emerald-300 uppercase">Ask the Law</p>
      <h2 className="mt-3 max-w-lg text-2xl font-medium leading-snug">A useful answer begins<br />with a verifiable source.</h2>
      <p className="mt-4 max-w-lg text-sm leading-relaxed text-emerald-100/70">Search your approved document collection in Bangla or English. See the exact passages behind every answer.</p>
      <Button asChild className="mt-6 bg-white text-emerald-950 hover:bg-emerald-50"><Link href="/ask">Open the workspace <ArrowRight size={16} /></Link></Button>
    </div>
    <SystemStatus />
    <section><h2 className="mb-4 text-base font-semibold">Built around your workflow</h2>
      <div className="grid gap-4 md:grid-cols-3">{[
        { title: "Cited legal Q&A", text: "MCP-backed search and local model answers with exact source excerpts.", href: "/ask", icon: BookOpenText, status: "Baseline available" },
        { title: "RTI workspace", text: "Try the PII redaction preview. Request processing and officer review come next.", href: "/rti", icon: FileCheck2, status: "Preview" },
        { title: "Plain-language summaries", text: "A dedicated route for source-grounded Bangla and English summaries.", href: "/simplify", icon: Languages, status: "Planned" },
      ].map(({ title, text, href, icon: Icon, status }) => <Link key={href} href={href} className="panel p-6 transition-colors hover:border-emerald-300"><Icon size={22} className="mb-5 text-emerald-800" /><span className="eyebrow">{status}</span><h3 className="mt-2 font-semibold">{title}</h3><p className="mt-2 text-sm leading-relaxed text-slate-500">{text}</p></Link>)}</div>
    </section>
  </div>;
}
