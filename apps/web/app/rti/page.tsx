import { RedactionPreview } from "@/components/redaction-preview";
import { getMessages } from "@/lib/locale";
export default async function RtiPage() {
  const t = (await getMessages()).rti;
  return <><p className="eyebrow mb-3">{t.eyebrow}</p><h1 className="text-3xl font-semibold tracking-tight">{t.title}</h1><p className="mt-3 text-sm text-slate-500">{t.intro}</p><RedactionPreview /></>;
}
