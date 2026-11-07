"use client";
import { useState } from "react";
import { api, requestError } from "@/lib/api";
import { useMessages } from "@/components/locale-provider";
import { Button } from "@/components/ui/button";

export function RedactionPreview() {
  const { t: { redaction: t, errors: errorsT } } = useMessages();
  const [text, setText] = useState("");
  const [output, setOutput] = useState<{ text: string; warning: string } | null>(null);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<unknown>(null);
  async function run() {
    setPending(true); setError(null); setOutput(null);
    try { setOutput(await api("/pii/redact", { method: "POST", body: JSON.stringify({ text }) })); }
    catch (e) { setError(e); }
    finally { setPending(false); }
  }
  return <section className="panel mt-8 p-6"><h2 className="font-semibold">{t.title}</h2><p className="mt-2 text-sm text-slate-500">{t.intro}</p><label htmlFor="redaction" className="mt-5 block text-sm">{t.label}</label><textarea id="redaction" rows={5} maxLength={20000} value={text} onChange={(e) => setText(e.target.value)} className="mt-2 w-full rounded-lg border border-slate-300 p-3 text-sm" /><Button className="mt-3" disabled={pending || !text.trim()} onClick={run}>{pending ? t.pending : t.submit}</Button><div role="alert">{error != null && <p className="mt-4 text-sm text-amber-800">{requestError(error, errorsT)}</p>}</div><p role="status" className="sr-only">{output ? t.complete : ""}</p>{output && <div className="mt-5 rounded-lg bg-slate-50 p-5"><p className="whitespace-pre-wrap text-sm leading-7">{output.text}</p><p className="mt-4 text-xs text-amber-800">{output.warning === "Regex preview only; human review required." ? t.warning : output.warning}</p></div>}</section>;
}
