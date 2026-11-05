"use client";
import { useState } from "react";
import { api } from "@/lib/api";
import { formatNumber } from "@/lib/i18n";
import { useMessages } from "@/components/locale-provider";
import { Button } from "@/components/ui/button";

export function AuditCheck() {
  const { locale, t: { auditCheck: t } } = useMessages();
  const [result, setResult] = useState<{ valid: boolean; checked: number; head?: string } | null>(null);
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);
  async function verify() {
    setPending(true); setError(""); setResult(null);
    try { setResult(await api("/audit/verify")); }
    catch (e) { setError(e instanceof Error ? e.message : t.failed); }
    finally { setPending(false); }
  }
  return <section className="panel mt-8 max-w-3xl p-6"><h2 className="font-semibold">{t.title}</h2><p className="mt-3 text-sm leading-7 text-slate-500">{t.intro}</p><Button onClick={verify} disabled={pending} className="mt-5">{pending ? t.pending : t.verify}</Button>{error && <p role="alert" className="mt-4 text-sm text-amber-800">{error}</p>}{result && <div aria-live="polite" className="mt-5 rounded-lg bg-slate-50 p-5"><p className="text-sm font-semibold">{result.valid ? t.valid : t.invalid} · {t.checked(formatNumber(locale, result.checked))}</p>{result.head && <p className="mt-3 break-all font-mono text-xs text-slate-500">{result.head}</p>}</div>}</section>;
}
