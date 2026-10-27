import Link from "next/link";
import { Button } from "@/components/ui/button";
export default function LoginPage() {
  return <section className="panel mx-auto mt-10 max-w-lg p-8"><p className="eyebrow mb-3">Local development</p><h1 className="text-2xl font-semibold">Authentication comes next.</h1><p className="mt-4 text-sm leading-7 text-slate-500">This baseline runs on localhost without user accounts. JWT login, role-based access, and officer approval permissions have not been implemented.</p><Button asChild className="mt-6"><Link href="/dashboard">Open development workspace</Link></Button></section>;
}
