import { getMessages } from "@/lib/locale";
export default async function SimplifyPage() {
  const t = (await getMessages()).simplify;
  return <><p lang="bn" className="eyebrow mb-3">{t.eyebrow}</p><h1 className="text-3xl font-semibold tracking-tight">{t.title}</h1><section className="panel mt-8 max-w-2xl p-8"><h2 className="font-semibold">{t.panelTitle}</h2><p className="mt-3 text-sm leading-7 text-slate-500">{t.text}</p></section></>;
}
