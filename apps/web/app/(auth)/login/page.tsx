import Link from "next/link";
import { Button } from "@/components/ui/button";
import { getMessages } from "@/lib/locale";
export default async function LoginPage() {
  const t = (await getMessages()).login;
  return <section className="panel mx-auto mt-10 max-w-lg p-8"><p className="eyebrow mb-3">{t.eyebrow}</p><h1 className="text-2xl font-semibold">{t.title}</h1><p className="mt-4 text-sm leading-7 text-slate-500">{t.text}</p><Button asChild className="mt-6"><Link href="/dashboard">{t.action}</Link></Button></section>;
}
