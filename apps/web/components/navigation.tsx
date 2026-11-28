"use client";

import { useState, type FocusEvent, type MouseEvent } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { LayoutDashboard, BookOpenText, FileCheck2, Languages, ShieldCheck, Settings2, FolderDown, NotebookText } from "lucide-react";
import { useMessages } from "@/components/locale-provider";
import { cn } from "@/lib/utils";
import { useAuth } from "@/components/auth-provider";
import { canOpen } from "@/lib/auth";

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

type Tip = { label: string; top: number; left: number };

export function Navigation({ collapsed = false }: { collapsed?: boolean }) {
  const pathname = usePathname();
  const { t } = useMessages();
  const { session } = useAuth();
  const [tip, setTip] = useState<Tip | null>(null);

  // A native title tooltip appears late or not at all, so name the icon at once on
  // hover or keyboard focus. It is fixed-positioned because the sidebar clips overflow.
  function show(event: MouseEvent<HTMLElement> | FocusEvent<HTMLElement>, label: string) {
    const link = event.currentTarget.getBoundingClientRect();
    const sidebar = event.currentTarget.closest("aside")?.getBoundingClientRect();
    setTip({ label, top: link.top + link.height / 2, left: (sidebar?.right ?? link.right) + 8 });
  }
  const hide = () => setTip(null);

  return <nav aria-label={t.nav.label} className="flex gap-1 overflow-x-auto lg:flex-col">
    {links.filter(({ href }) => href === "/docs" || (session.status === "ready" && canOpen(href, session.identity))).map(({ href, key, icon: Icon }) => <Link key={href} href={href}
      aria-current={pathname === href ? "page" : undefined}
      onMouseEnter={collapsed ? (event) => show(event, t.nav[key]) : undefined}
      onFocus={collapsed ? (event) => show(event, t.nav[key]) : undefined}
      onMouseLeave={hide} onBlur={hide}
      className={cn("flex shrink-0 items-center gap-3 rounded-lg px-3 py-3 text-sm transition-colors", collapsed && "lg:justify-center lg:px-0",
        pathname === href ? "bg-emerald-50 font-semibold text-emerald-900" : "text-slate-500 hover:bg-slate-50 hover:text-slate-900")}>
      <Icon size={18} aria-hidden /><span className={cn(collapsed && "lg:sr-only")}>{t.nav[key]}</span>
    </Link>)}
    {collapsed && tip && <span aria-hidden style={{ top: tip.top, left: tip.left }}
      className="pointer-events-none fixed z-50 hidden -translate-y-1/2 whitespace-nowrap rounded-md bg-slate-900 px-2.5 py-1.5 text-xs font-medium text-white shadow-lg lg:block">
      {tip.label}
    </span>}
  </nav>;
}
