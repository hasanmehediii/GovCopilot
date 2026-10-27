"use client";
import { useState } from "react";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";

export function AuditCheck() {
  const [result, setResult] = useState<{ valid: boolean; checked: number; head?: string } | null>(null);
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);
  async function verify() {
    setPending(true); setError(""); setResult(null);
    try { setResult(await api("/audit/verify")); }
    catch (e) { setError(e instanceof Error ? e.message : "Verification failed."); }
    finally { setPending(false); }
  }
  return <section className="panel mt-8 max-w-3xl p-6"><h2 className="font-semibold">Check the local audit chain</h2><p className="mt-3 text-sm leading-7 text-slate-500">Search and PII tools record metadata in a persisted hash chain. Raw request text is excluded. This development chain is not externally anchored and does not provide production audit guarantees.</p><Button onClick={verify} disabled={pending} className="mt-5">{pending ? "Verifying…" : "Verify chain"}</Button>{error && <p role="alert" className="mt-4 text-sm text-amber-800">{error}</p>}{result && <div aria-live="polite" className="mt-5 rounded-lg bg-slate-50 p-5"><p className="text-sm font-semibold">{result.valid ? "Chain verified" : "Chain mismatch detected"} · {result.checked} events checked</p>{result.head && <p className="mt-3 break-all font-mono text-xs text-slate-500">{result.head}</p>}</div>}</section>;
}
