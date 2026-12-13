"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { api, requestError } from "@/lib/api";
import { sourceBody, type SourceDefinition, type RegisteredSource } from "@/lib/workspace";
import { workspaceMessages } from "@/lib/workspace-messages";
import { useMessages } from "@/components/locale-provider";
import { useAuth } from "@/components/auth-provider";
import { Button } from "@/components/ui/button";
import { AcquisitionWorkspace } from "@/components/acquisition-workspace";
import { SourceReview } from "@/components/source-review";
import { DocumentAccessPanel } from "@/components/document-access-panel";

function SourceEditor({ source, busy, save, cancel }: {
  source: RegisteredSource | null; busy: boolean; save: (value: SourceDefinition) => Promise<void>; cancel: () => void;
}) {
  const { locale } = useMessages();
  const t = workspaceMessages[locale];
  const [method, setMethod] = useState<SourceDefinition["method"]>(source?.method ?? "discovery");
  const [invalid, setInvalid] = useState(false);
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => { heading.current?.focus(); }, []);
  const field = "mt-2 block w-full rounded-lg border border-slate-300 p-3 text-sm";
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const data = new FormData(event.currentTarget);
    const value = (key: string) => String(data.get(key) ?? "").trim();
    const lines = (key: string) => value(key).split(/\r?\n/).map((line) => line.trim()).filter(Boolean);
    const rules = method === "operator_submitted" ? [] : lines("attachments").map((line) => line.split(/\s+/));
    if (rules.some((parts) => parts.length !== 2)) { setInvalid(true); return; }
    setInvalid(false);
    await save({ id: value("id"), publisher: value("publisher"), method, relevance: value("relevance"),
      host: method === "operator_submitted" ? null : value("host"),
      entry_pages: method === "operator_submitted" ? [] : lines("pages"),
      attachment_rules: rules.map(([host, path_prefix]) => ({ host, path_prefix })),
      document_types: value("types").split(",").map((item) => item.trim()).filter(Boolean) });
  }
  return <form onSubmit={submit} className="panel mt-5 p-5" aria-busy={busy}>
    <h3 ref={heading} tabIndex={-1} className="font-semibold">{source ? t.registry.edit : t.registry.add}</h3>
    <fieldset disabled={busy} className="mt-4 grid min-w-0 gap-4 sm:grid-cols-2">
      <label>{t.registry.id}<input className={field} name="id" required readOnly={!!source} defaultValue={source?.id} pattern="[a-z0-9][a-z0-9-]{1,63}" /></label>
      <label>{t.registry.publisher}<input className={field} name="publisher" required minLength={2} maxLength={200} defaultValue={source?.publisher} /></label>
      <label>{t.registry.method}<select className={field} value={method} onChange={(event) => setMethod(event.target.value as SourceDefinition["method"])}>{(["discovery", "external_publisher", "operator_submitted"] as const).map((item) => <option key={item} value={item}>{t.registry[item]}</option>)}</select></label>
      {method !== "operator_submitted" && <label>{t.registry.host}<input className={field} name="host" required maxLength={253} defaultValue={source?.host ?? ""} /></label>}
      <label className="sm:col-span-2">{t.registry.relevance}<textarea className={field} name="relevance" required minLength={10} maxLength={1000} defaultValue={source?.relevance} /></label>
      {method !== "operator_submitted" && <>
        <label>{t.registry.pages}<textarea className={field} name="pages" required={method === "discovery"} defaultValue={source?.entry_pages.join("\n")} /></label>
        <label>{t.registry.attachments}<textarea className={field} name="attachments" defaultValue={source?.attachment_rules.map((rule) => `${rule.host} ${rule.path_prefix}`).join("\n")} /></label>
      </>}
      <label className="sm:col-span-2">{t.registry.types}<input className={field} name="types" defaultValue={source?.document_types.join(", ")} /></label>
      <p className="text-xs leading-6 sm:col-span-2">{method === "operator_submitted" ? t.registry.supplied : t.registry.rulesHint}</p>
      <div className="flex flex-wrap gap-3"><Button type="submit">{busy ? t.common.busy : t.common.save}</Button><Button type="button" variant="outline" onClick={cancel}>{t.common.cancel}</Button></div>
    </fieldset>
    <p role="alert" className="mt-3 text-amber-800">{invalid ? t.registry.invalidRules : ""}</p>
  </form>;
}

export function SourceAdministration() {
  const { locale, t: messages } = useMessages();
  const t = workspaceMessages[locale];
  const { me } = useAuth();
  const manage = !!me && (me.auth_mode === "off" || me.user.roles.includes("source_admin"));
  const [sources, setSources] = useState<RegisteredSource[] | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [loading, setLoading] = useState(true);
  const [refresh, setRefresh] = useState(0);
  const [busy, setBusy] = useState(false);
  const [mutationError, setMutationError] = useState<unknown>(null);
  const [notice, setNotice] = useState("");
  const [editor, setEditor] = useState<{ source: RegisteredSource | null } | null>(null);
  const editorTrigger = useRef<HTMLButtonElement | null>(null);
  useEffect(() => {
    if (!editor && !loading && editorTrigger.current) { const button = editorTrigger.current; editorTrigger.current = null; button.focus(); }
  }, [editor, loading]);
  useEffect(() => {
    const controller = new AbortController();
    api<{ sources: RegisteredSource[] }>("/sources", { signal: controller.signal }).then((data) => {
      if (!controller.signal.aborted) { setSources(data.sources); setError(null); }
    }).catch((error) => { if (!controller.signal.aborted) setError(error); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [refresh]);
  function reload() { setLoading(true); setRefresh((value) => value + 1); }
  async function change(source: SourceDefinition, action: "save" | "pause" | "resume") {
    if (!manage || busy) return;
    const confirmation = action === "save" ? t.registry.confirmSave : action === "pause" ? t.registry.confirmPause : t.registry.confirmResume;
    if (!window.confirm(`${confirmation}\n${source.id}`)) return;
    setBusy(true); setMutationError(null); setNotice("");
    try {
      const result = await api<RegisteredSource>(`/sources/${encodeURIComponent(source.id)}${action === "save" ? "" : `/${action}`}`, {
        method: action === "save" ? "PUT" : "POST", ...(action === "save" ? { body: JSON.stringify(sourceBody(source)) } : {}),
      });
      setNotice(`${t.common.success} ${result.id} · ${t.registry[result.status]}`);
      if (action === "save") setEditor(null);
      reload();
    } catch (error) { setMutationError(error); }
    finally { setBusy(false); }
  }
  return <div className="workflow-content space-y-8">
    <section className="panel mt-8 p-4 sm:p-6" aria-label={t.registry.title}>
      <h2 className="text-xl font-semibold">{t.registry.title}</h2><p className="mt-3 text-sm leading-7">{t.registry.intro}</p>
      <div className="mt-4 flex flex-wrap gap-3"><Button variant="outline" disabled={loading || busy} onClick={reload}>{t.common.refresh}</Button>{manage && <Button disabled={loading || busy || error != null} onClick={(event) => { editorTrigger.current = event.currentTarget; setEditor({ source: null }); setMutationError(null); }}>{t.registry.add}</Button>}</div>
      <p role="status" className="mt-3 text-sm">{loading ? t.common.loading : notice}</p>
      <div role="alert" className="mt-3 text-sm text-amber-800">{error != null && requestError(error, messages.errors, t.errors)}{mutationError != null && requestError(mutationError, messages.errors, t.errors)}</div>
      {sources?.length === 0 && <p className="mt-4">{t.registry.noSources}</p>}
      <div className="mt-5 grid gap-4 lg:grid-cols-2">{sources?.map((source) => <article key={source.id} className="min-w-0 rounded-lg border border-slate-200 p-4">
        <h3 className="font-semibold">{source.publisher} · <span className="font-mono">{source.id}</span></h3>
        <p className="mt-2">{t.registry[source.status]} · {t.registry[source.method]}</p><p className="mt-2">{source.relevance}</p>
        <p className="mt-2 text-sm">{t.registry.host}: {source.host ?? t.common.unknown}</p>
        <p className="mt-2 text-sm">{t.registry.pages}: {source.entry_pages.join(", ") || t.common.unknown}</p>
        <p className="mt-2 text-sm">{t.registry.attachments}: {source.attachment_rules.map((rule) => `${rule.host}${rule.path_prefix}`).join(", ") || t.common.unknown}</p>
        <p className="mt-2 text-sm">{t.registry.types}: {source.document_types.join(", ") || t.common.unknown}</p>
        <p className="mt-2 text-xs">{t.registry.updated}: {new Date(source.updated_at * 1000).toLocaleString(locale, { timeZone: "Asia/Dhaka" })} · {source.updated_by ?? t.common.unknown}</p>
        {manage && <div className="mt-4 flex flex-wrap gap-3"><Button variant="outline" disabled={busy || loading || error != null} onClick={(event) => { editorTrigger.current = event.currentTarget; setEditor({ source }); setMutationError(null); }}>{t.registry.edit}</Button><Button disabled={busy || loading || error != null} onClick={() => void change(source, source.status === "active" ? "pause" : "resume")}>{source.status === "active" ? t.registry.pause : t.registry.resume}</Button></div>}
      </article>)}</div>
      {editor && manage && <SourceEditor key={editor.source?.id ?? "new"} source={editor.source} busy={busy} save={(value) => change(value, "save")} cancel={() => setEditor(null)} />}
    </section>
    {manage && <><SourceReview /><DocumentAccessPanel /><AcquisitionWorkspace sources={loading || error != null ? [] : sources ?? []} /></>}
  </div>;
}
