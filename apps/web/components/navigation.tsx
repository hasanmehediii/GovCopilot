"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { LayoutDashboard, BookOpenText, FileCheck2, Languages, ShieldCheck, Settings2, FolderDown, NotebookText } from "lucide-react";
import { useMessages } from "@/components/locale-provider";
import { cn } from "@/lib/utils";

const links = [
  { href: "/dashboard", key: "dashboard", icon: LayoutDashboard },
  { href: "/docs", key: "docs", icon: NotebookText },
  { href: "/ask", key: "ask", icon: BookOpenText },
  { href: "/sources", key: "sources", icon: FolderDown },
  { href: "/rti", key: "rti", icon: FileCheck2 },
  { href: "/simplify", key: "simplify", icon: Languages },
  { href: "/audit", key: "audit", icon: ShieldCheck },
  { href: "/admin", key: "admin", icon: Settings2 },
] as const;

export function Navigation() {
  const pathname = usePathname();
  const { t } = useMessages();
  return <nav aria-label={t.nav.label} className="flex gap-1 overflow-x-auto lg:flex-col">
    {links.map(({ href, key, icon: Icon }) => <Link key={href} href={href}
      aria-current={pathname === href ? "page" : undefined}
      className={cn("flex shrink-0 items-center gap-3 rounded-lg px-3 py-3 text-sm transition-colors",
        pathname === href ? "bg-emerald-50 font-semibold text-emerald-900" : "text-slate-500 hover:bg-slate-50 hover:text-slate-900")}>
      <Icon size={18} aria-hidden />{t.nav[key]}
    </Link>)}
  </nav>;
}
