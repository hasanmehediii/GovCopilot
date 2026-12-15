"use client";

import { useEffect, useState } from "react";
import { CheckCircle2, CircleDashed, RefreshCw, Database, Network, Cpu, Layers } from "lucide-react";
import { api, requestError, type Health } from "@/lib/api";
import { formatNumber } from "@/lib/i18n";
import { useMessages } from "@/components/locale-provider";
import { Button } from "@/components/ui/button";

const icons = { database: Database, mcp: Network, ollama: Cpu, redis: Layers };
export function SystemStatus() {
  const { locale, t: { status: t, errors: errorsT } } = useMessages();
  const [health, setHealth] = useState<Health | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [loading, setLoading] = useState(true);
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    api<Health>("/health", { signal: controller.signal })
      .then((data) => { if (!controller.signal.aborted) { setHealth(data); setError(null); } })
      .catch((error) => { if (!controller.signal.aborted) { setHealth(null); setError(error); } })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [revision]);
  const num = (value = 0) => formatNumber(locale, value);
  return <section aria-label={t.label}>
    <div className="mb-4 flex items-center justify-between">
      <h2 className="text-base font-semibold">{t.title}</h2>
      <Button variant="outline" size="sm" onClick={() => { setLoading(true); setError(null); setRevision((value) => value + 1); }} disabled={loading}><RefreshCw size={14} className={loading ? "animate-spin" : ""} />{t.refresh}</Button>
    </div>
    <div role="alert">{error != null && <p className="mb-4 rounded-lg bg-amber-50 p-4 text-sm text-amber-900">{requestError(error, errorsT)}</p>}</div>
    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
      {(["database", "mcp", "ollama", "redis"] as const).map((name) => {
        const item = health?.dependencies[name];
        const ready = item?.status === "ready";
        const Icon = icons[name];
        return <div className="panel p-5" key={name}>
          <div className="mb-5 flex justify-between"><Icon size={21} className="text-emerald-800" />{ready ? <CheckCircle2 size={17} className="text-emerald-600" /> : <CircleDashed size={17} className="text-slate-400" />}</div>
          <h3 className="text-sm font-semibold capitalize">{name === "ollama" && item?.provider === "groq" ? "Groq" : t.names[name]}</h3>
          <p className={`mt-2 text-xs font-semibold ${ready ? "text-emerald-700" : "text-amber-800"}`}>{item ? t.states[item.status] ?? item.status.replaceAll("_", " ") : (loading ? t.checking : t.offline)}</p>
          <p className="mt-3 text-xs leading-relaxed text-slate-500">{item?.detail ?? (name === "mcp" && item ? t.corpus(num(item.documents), num(item.chunks), item.retrieval ?? "") : item?.driver ?? (item?.missing?.length ? t.pull(item.missing.join(", ")) : item?.models?.join(", ") || t.waiting))}</p>
        </div>;
      })}
    </div>
  </section>;
}
