import { AskWorkspace } from "@/components/ask-workspace";
import { getMessages } from "@/lib/locale";
export default async function AskPage() {
  const t = (await getMessages()).ask;
  return <><p className="eyebrow mb-3">{t.eyebrow}</p><h1 className="text-3xl font-semibold tracking-tight">{t.title}</h1><p className="mt-3 max-w-2xl text-sm leading-relaxed text-slate-500">{t.intro}</p><AskWorkspace /></>;
}
