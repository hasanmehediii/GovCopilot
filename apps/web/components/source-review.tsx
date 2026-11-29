"use client";

import { useEffect, useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { useMessages } from "@/components/locale-provider";
import { Button } from "@/components/ui/button";
import { api, requestError } from "@/lib/api";
import { canSee } from "@/lib/auth";

type Version = {
  document_id: string; version: string; previous_version: string | null;
  title: string | null; publisher: string; has_page_text: boolean;
};

export function SourceReview() {
  const { me, loading } = useAuth();
  const { t: { sourceReview: t, errors: errorsT } } = useMessages();
  const [versions, setVersions] = useState<Version[] | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [notice, setNotice] = useState<"publish" | "reject" | null>(null);
  const [refresh, setRefresh] = useState(0);
  const allowed = Boolean(me && canSee("/sources", me));

  useEffect(() => {
    if (loading || !allowed) return;
    const controller = new AbortController();
    api<{ versions: Version[] }>("/versions/review", { signal: controller.signal }).then(
      (result) => { if (!controller.signal.aborted) setVersions(result.versions); },
      (failure: unknown) => { if (!controller.signal.aborted) setError(failure); },
    );
    return () => controller.abort();
  }, [allowed, loading, refresh]);

  async function review(item: Version, decision: "publish" | "reject") {
    setBusy(item.version);
    setError(null);
    setNotice(null);
    try {
      await api(`/documents/${encodeURIComponent(item.document_id)}/versions/${item.version}/${decision}`, { method: "POST" });
      setVersions((current) => current?.filter((entry) => entry.version !== item.version) ?? null);
      setNotice(decision);
      setRefresh((value) => value + 1);
    } catch (failure) {
      setError(failure);
    } finally {
      setBusy(null);
    }
  }

  if (loading || !allowed) return null;
  return <section className="panel mt-8 p-6">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <h2 className="font-semibold">{t.title}</h2>
      <Button variant="outline" disabled={busy !== null} onClick={() => { setError(null); setRefresh((value) => value + 1); }}>{t.refresh}</Button>
    </div>
    <div role="alert">{error != null && <p className="mt-4 text-sm text-amber-800">{requestError(error, errorsT, t.errors)}</p>}</div>
    {notice && <p role="status" className="mt-4 text-sm text-emerald-800">{notice === "publish" ? t.published : t.rejected}</p>}
    {versions === null && error == null && <p role="status" className="mt-4 text-sm text-slate-500">{t.loading}</p>}
    {versions?.length === 0 && <p className="mt-4 text-sm text-slate-500">{t.empty}</p>}
    {versions?.length ? <ul className="mt-4 divide-y divide-slate-200">{versions.map((item) => {
      const base = `/api/documents/${encodeURIComponent(item.document_id)}/versions`;
      return <li key={`${item.document_id}:${item.version}`} className="space-y-3 py-4">
        <div><h3 className="font-medium">{item.title || item.document_id}</h3><p className="text-sm text-slate-500">{item.publisher}</p></div>
        <div className="flex flex-wrap items-center gap-4 text-sm">
          <a className="underline" href={`${base}/${item.version}/pdf`} target="_blank" rel="noreferrer">{t.candidate}</a>
          {item.previous_version && <a className="underline" href={`${base}/${item.previous_version}/pdf`} target="_blank" rel="noreferrer">{t.previous}</a>}
          <Button disabled={busy !== null || !item.has_page_text} onClick={() => void review(item, "publish")}>{t.publish}</Button>
          <Button variant="outline" disabled={busy !== null} onClick={() => void review(item, "reject")}>{t.reject}</Button>
        </div>
        {!item.has_page_text && <p className="text-sm text-slate-500">{t.textRequired}</p>}
      </li>;
    })}</ul> : null}
  </section>;
}
