"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { LayoutDashboard, BookOpenText, FileCheck2, Languages, ShieldCheck, Settings2, FolderDown } from "lucide-react";
import { cn } from "@/lib/utils";

const links = [
  { href: "/dashboard", label: "Overview", icon: LayoutDashboard },
  { href: "/ask", label: "Ask the Law", icon: BookOpenText },
  { href: "/sources", label: "Source collection", icon: FolderDown },
  { href: "/rti", label: "RTI workspace", icon: FileCheck2 },
  { href: "/simplify", label: "Simplify", icon: Languages },
  { href: "/audit", label: "Audit trail", icon: ShieldCheck },
  { href: "/admin", label: "Configuration", icon: Settings2 },
];

export function Navigation() {
  const pathname = usePathname();
  return <nav aria-label="Main navigation" className="flex gap-1 overflow-x-auto lg:flex-col">
    {links.map(({ href, label, icon: Icon }) => <Link key={href} href={href}
      aria-current={pathname === href ? "page" : undefined}
      className={cn("flex shrink-0 items-center gap-3 rounded-lg px-3 py-3 text-sm transition-colors",
        pathname === href ? "bg-emerald-50 font-semibold text-emerald-900" : "text-slate-500 hover:bg-slate-50 hover:text-slate-900")}>
      <Icon size={18} aria-hidden />{label}
    </Link>)}
  </nav>;
}
