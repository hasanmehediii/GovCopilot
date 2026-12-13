import { AuditCheck } from "@/components/audit-check";
import { AuditHistory } from "@/components/audit-history";
import { getMessages } from "@/lib/locale";
export default async function AuditPage() {
  const t = (await getMessages()).audit;
  return <><p className="eyebrow mb-3">{t.eyebrow}</p><h1 className="text-3xl font-semibold tracking-tight">{t.title}</h1><p className="mt-3 text-sm text-slate-500">{t.intro}</p><AuditHistory /><AuditCheck /></>;
}
