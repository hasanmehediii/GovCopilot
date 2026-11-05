import { SystemStatus } from "@/components/system-status";
import { getMessages } from "@/lib/locale";
export default async function AdminPage() {
  const t = (await getMessages()).admin;
  return <div className="space-y-8"><div><p className="eyebrow mb-3">{t.eyebrow}</p><h1 className="text-3xl font-semibold tracking-tight">{t.title}</h1><p className="mt-3 text-sm text-slate-500">{t.intro}</p></div><SystemStatus /><section className="panel p-6"><h2 className="font-semibold">{t.connectTitle}</h2><ol className="mt-4 list-decimal space-y-3 pl-5 text-sm leading-6 text-slate-500">{t.steps.map(([before, code, after]) => <li key={before + code}>{before}{code && <code>{code}</code>}{after}</li>)}</ol></section></div>;
}
