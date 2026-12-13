"use client";
import { useState } from "react";
import { api, requestError } from "@/lib/api";
import { formatNumber } from "@/lib/i18n";
import { canSee } from "@/lib/auth";
import { useAuth } from "@/components/auth-provider";
import { useMessages } from "@/components/locale-provider";
import { Button } from "@/components/ui/button";
import { workspaceMessages } from "@/lib/workspace-messages";

export function AuditCheck() {
  const { locale, t: { auditCheck: t, errors: errorsT } } = useMessages();
  const [result, setResult] = useState<{
    valid: boolean; checked: number; head?: string; reason?: string;
    failed_event?: number; anchored?: boolean;
  } | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [pending, setPending] = useState(false);
  const { me } = useAuth();
  async function verify() {
    setPending(true); setError(null); setResult(null);
    try { setResult(await api("/audit/verify")); }
    catch (error) { setError(error); }
    finally { setPending(false); }
  }
  // Verification is operator-only when login is required; AuditEvents explains why.
  if (!canSee("/audit", me)) return null;
  return <section className="panel mt-8 max-w-3xl p-6">
    <h2 className="font-semibold">{t.title}</h2>
    <p className="mt-3 text-sm leading-7 text-slate-500">{t.intro}</p>
    <p className="mt-3 text-sm leading-7 text-slate-500">{workspaceMessages[locale].history.intro}</p>
    <Button onClick={verify} disabled={pending} className="mt-5">{pending ? t.pending : t.verify}</Button>
    <div role="alert">{error != null && <p className="mt-4 text-sm text-amber-800">{requestError(error, errorsT)}</p>}</div>
    <div role="status" aria-atomic="true">
      {result && <div className="mt-5 rounded-lg bg-slate-50 p-5">
        <p className="text-sm font-semibold">
          {result.valid ? t.valid : (result.reason && Object.hasOwn(t.reasons, result.reason) ? t.reasons[result.reason] : t.invalid)}
          {" · "}{t.checked(formatNumber(locale, result.checked))}
        </p>
        {result.reason === "anchor_missing" && <p className="mt-2 text-sm">{t.resetAnchor} <code>npm run audit:reset-anchor</code>.</p>}
        {result.failed_event != null && <p className="mt-2 text-sm">{t.failedEvent}: {formatNumber(locale, result.failed_event)}</p>}
        {result.anchored !== undefined && <p className="mt-2 text-sm">{result.anchored ? t.anchored : t.unanchored}</p>}
        {result.head && <p className="mt-3 break-all font-mono text-xs text-slate-500">{result.head}</p>}
      </div>}
    </div>
  </section>;
}
