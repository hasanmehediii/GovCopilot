"use client";

import Link from "next/link";
import { useState } from "react";
import { requestError } from "@/lib/api";
import { LogIn, LogOut, UserRound } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { useMessages } from "@/components/locale-provider";

export function UserMenu() {
  const { me, loading, logout } = useAuth();
  const { t: { auth: t, errors } } = useMessages();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<unknown>(null);
  if (loading || me?.auth_mode === "off") return null;
  if (!me) {
    return <Link href="/login" className="flex items-center gap-1 text-xs font-semibold text-emerald-800"><LogIn size={14} aria-hidden />{t.signIn}</Link>;
  }
  const roles = me.user.roles.map((role) => t.roles[role] ?? role).join(", ");
  return <div className="flex min-w-0 flex-wrap items-center gap-3 text-xs">
    <span className="flex min-w-0 flex-wrap items-center gap-1 break-words text-slate-600" title={me.user.office_id ?? undefined}>
      <UserRound size={14} aria-hidden /><span className="font-semibold">{me.user.display_name}</span>
      <span className="text-slate-400">· {roles}</span>
    </span>
    <button type="button" disabled={pending} onClick={async () => {
      setPending(true); setError(null);
      try { await logout(); } catch (failure) { setError(failure); setPending(false); }
    }} className="flex min-h-11 items-center gap-1 rounded-md px-2 py-1 font-semibold text-emerald-800 hover:bg-emerald-50">
      <LogOut size={14} aria-hidden />{pending ? t.signingOut : t.logout}
    </button>
    <span role="alert">{error != null && requestError(error, errors)}</span>
  </div>;
}
