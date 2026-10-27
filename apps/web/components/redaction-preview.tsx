"use client";
import { useState } from "react";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";

export function RedactionPreview() {
  const [text, setText] = useState("");
  const [output, setOutput] = useState<{ text: string; warning: string } | null>(null);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  async function run() {
    setPending(true); setError(""); setOutput(null);
    try { setOutput(await api("/pii/redact", { method: "POST", body: JSON.stringify({ text }) })); }
    catch (e) { setError(e instanceof Error ? e.message : "Preview failed."); }
    finally { setPending(false); }
  }
  return <section className="panel mt-8 p-6"><h2 className="font-semibold">PII redaction preview</h2><p className="mt-2 text-sm text-slate-500">Use synthetic text only. Preview masks email, BD mobile numbers, and NID candidates; names and addresses are not detected.</p><label htmlFor="redaction" className="mt-5 block text-sm">Synthetic request text</label><textarea id="redaction" rows={5} maxLength={20000} value={text} onChange={(e) => setText(e.target.value)} className="mt-2 w-full rounded-lg border border-slate-300 p-3 text-sm" /><Button className="mt-3" disabled={pending || !text.trim()} onClick={run}>{pending ? "Redacting…" : "Preview redaction"}</Button>{error && <p role="alert" className="mt-4 text-sm text-amber-800">{error}</p>}{output && <div aria-live="polite" className="mt-5 rounded-lg bg-slate-50 p-5"><p className="whitespace-pre-wrap text-sm leading-7">{output.text}</p><p className="mt-4 text-xs text-amber-800">{output.warning}</p></div>}</section>;
}
