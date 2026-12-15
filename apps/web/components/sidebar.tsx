"use client";

import { useState } from "react";
import Link from "next/link";
import { PanelLeftClose, PanelLeftOpen, Sprout } from "lucide-react";
import { Navigation } from "@/components/navigation";
import { useMessages } from "@/components/locale-provider";
import { sidebarCookie } from "@/lib/sidebar";
import { cn } from "@/lib/utils";

/** Desktop sidebar that collapses to icons; on small screens it stays a top bar. */
export function Sidebar({ initialCollapsed }: { initialCollapsed: boolean }) {
  const [collapsed, setCollapsed] = useState(initialCollapsed);
  const { t } = useMessages();
  const label = collapsed ? t.layout.expandSidebar : t.layout.collapseSidebar;
  const Icon = collapsed ? PanelLeftOpen : PanelLeftClose;

  function toggle() {
    const next = !collapsed;
    setCollapsed(next);
    // The layout reads this on the next request, so a reload keeps the chosen width.
    document.cookie = `${sidebarCookie}=${next ? "collapsed" : "expanded"}; path=/; max-age=31536000; samesite=lax`;
  }

  return <aside id="app-sidebar" data-sidebar={collapsed ? "collapsed" : "expanded"}
    className={cn("border-b border-slate-200 bg-white p-5 lg:sticky lg:top-0 lg:flex lg:h-screen lg:flex-col lg:border-r lg:border-b-0 lg:overflow-x-hidden lg:transition-[width] lg:duration-200",
      collapsed ? "lg:w-[76px] lg:px-3 lg:py-6" : "lg:w-[235px] lg:p-6")}>
    <div className={cn("mb-8 flex items-center gap-3", collapsed && "lg:flex-col")}>
      <Link href="/dashboard" className="flex items-center gap-3">
        <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-emerald-900 text-white"><Sprout size={24} aria-hidden /></span>
        <span className={cn(collapsed && "lg:sr-only")}><span className="block text-lg font-bold tracking-tight">GovCopilot</span><span lang="bn" className="text-xs text-slate-500">ধারা · Dhara</span></span>
      </Link>
      <button type="button" onClick={toggle} aria-controls="app-sidebar" aria-expanded={!collapsed} aria-label={label} title={label}
        className={cn("hidden rounded-lg p-2 text-slate-500 transition-colors hover:bg-slate-50 hover:text-slate-900 lg:block", !collapsed && "ml-auto")}>
        <Icon size={18} aria-hidden />
      </button>
    </div>
    <Navigation collapsed={collapsed} />
    <div className={cn("mt-auto hidden pt-10 text-xs leading-relaxed text-slate-500", !collapsed && "lg:block")}>
      <div className="mb-3 h-px bg-slate-100" />
      <span className="font-semibold text-emerald-800">{t.layout.footerTitle}</span>
      <p className="mt-2">{t.layout.footerLine1}<br />{t.layout.footerLine2}</p>
    </div>
  </aside>;
}
