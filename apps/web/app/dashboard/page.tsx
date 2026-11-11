import Link from "next/link";
import { ArrowRight, BookOpenText, FileCheck2, Languages } from "lucide-react";
import { SystemStatus } from "@/components/system-status";
import { Button } from "@/components/ui/button";
import { getMessages } from "@/lib/locale";

export default async function Dashboard() {
  const { dashboard: t, nav } = await getMessages();
  return <div className="space-y-8">
    <div><p className="eyebrow mb-3">{t.eyebrow}</p><h1 className="text-3xl font-semibold tracking-tight">{t.title}</h1><p className="mt-3 max-w-2xl text-sm leading-relaxed text-slate-500">{t.intro}</p><Link href="/docs" className="mt-4 inline-flex items-center gap-2 text-sm font-semibold text-emerald-800 hover:underline">{nav.docs}<ArrowRight size={15} aria-hidden /></Link></div>
    <div className="relative overflow-hidden rounded-2xl bg-emerald-950 p-7 text-white lg:p-9">
      <div className="absolute -top-16 -right-16 h-72 w-72 rounded-full border-[40px] border-white/5" aria-hidden />
      <p className="text-xs font-semibold tracking-widest text-emerald-300 uppercase">{t.heroEyebrow}</p>
      <h2 className="mt-3 max-w-lg text-2xl font-medium leading-snug">{t.heroTitle[0]}<br />{t.heroTitle[1]}</h2>
      <p className="mt-4 max-w-lg text-sm leading-relaxed text-emerald-100/70">{t.heroText}</p>
      <Button asChild className="mt-6 bg-white text-emerald-950 hover:bg-emerald-50"><Link href="/ask">{t.heroAction} <ArrowRight size={16} /></Link></Button>
    </div>
    <SystemStatus />
    <section><h2 className="mb-4 text-base font-semibold">{t.workflowTitle}</h2>
      <div className="grid gap-4 md:grid-cols-3">{[
        { ...t.cards.ask, href: "/ask", icon: BookOpenText },
        { ...t.cards.rti, href: "/rti", icon: FileCheck2 },
        { ...t.cards.simplify, href: "/simplify", icon: Languages },
      ].map(({ title, text, href, icon: Icon, status }) => <Link key={href} href={href} className="panel p-6 transition-colors hover:border-emerald-300"><Icon size={22} className="mb-5 text-emerald-800" /><span className="eyebrow">{status}</span><h3 className="mt-2 font-semibold">{title}</h3><p className="mt-2 text-sm leading-relaxed text-slate-500">{text}</p></Link>)}</div>
    </section>
  </div>;
}
