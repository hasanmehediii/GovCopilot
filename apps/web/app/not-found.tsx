import Link from "next/link";
import { getMessages } from "@/lib/locale";
export default async function NotFound() {
  const t = (await getMessages()).notFound;
  return <div className="panel p-8"><h1 className="text-2xl font-semibold">{t.title}</h1><Link className="mt-4 inline-block text-emerald-800 underline" href="/dashboard">{t.back}</Link></div>;
}
