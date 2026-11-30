"use client";

import { useState, type FormEvent } from "react";
import { useAuth } from "@/components/auth-provider";
import { useMessages } from "@/components/locale-provider";
import { Button } from "@/components/ui/button";
import { api, ApiError, requestError } from "@/lib/api";
import { canSee } from "@/lib/auth";

type Classification = "public" | "internal" | "restricted";
type Permissions = {
  document_id: string;
  title: string;
  classification: Classification | null;
  office_ids: string[];
  user_ids: string[];
  updated_at: number;
};

const field = "w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm";

function accessPath(id: string) {
  return "/documents/" + encodeURIComponent(id) + "/access";
}

function grantIds(form: FormData, name: string) {
  return String(form.get(name) ?? "").split(/[,\r\n]+/).map((id) => id.trim()).filter(Boolean);
}

export function DocumentAccessPanel() {
  const { me, loading } = useAuth();
  const { t: { documentAccess: t, errors } } = useMessages();
  const [permissions, setPermissions] = useState<Permissions | null>(null);
  const [saved, setSaved] = useState<string | null>(null);
  const [pending, setPending] = useState<"load" | "save" | null>(null);
  const [error, setError] = useState<unknown>(null);

  if (loading || me?.auth_mode !== "required" || !canSee("/sources", me)) return null;

  async function load(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setPermissions(null);
    setSaved(null);
    setError(null);
    setPending("load");
    try {
      setPermissions(await api<Permissions>(accessPath(String(form.get("document_id")).trim())));
    } catch (failure) {
      setError(failure);
    } finally {
      setPending(null);
    }
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!permissions) return;
    const form = new FormData(event.currentTarget);
    setSaved(null);
    setError(null);
    setPending("save");
    try {
      await api(accessPath(permissions.document_id), {
        method: "PUT",
        body: JSON.stringify({
          classification: form.get("classification"),
          office_ids: grantIds(form, "office_ids"),
          user_ids: grantIds(form, "user_ids"),
          expected_updated_at: permissions.updated_at,
        }),
      });
      setSaved(permissions.document_id);
      setPermissions(null);
    } catch (failure) {
      setError(failure);
    } finally {
      setPending(null);
    }
  }

  const stale = error instanceof ApiError && error.code === "access_changed";
  const unknownTarget = error instanceof ApiError && error.code === "unknown_grant_target";
  const message = stale ? t.stale : unknownTarget ? t.unknownTarget : requestError(error, errors);

  return (
    <section className="panel mt-8 space-y-4 p-6" aria-labelledby="document-access-title">
      <h2 id="document-access-title" className="font-semibold">{t.title}</h2>
      <form onSubmit={load} className="flex flex-wrap items-end gap-3">
        <label className="grid min-w-52 gap-2 text-sm font-medium">
          {t.id}
          <input className={field} name="document_id" pattern="[A-Za-z0-9_\-]{1,128}" maxLength={128}
            spellCheck={false} required disabled={pending !== null} />
        </label>
        <Button type="submit" variant="outline" disabled={pending !== null}>{t.load}</Button>
      </form>

      {pending === "load" && <p role="status" className="text-sm text-slate-600">{t.loading}</p>}
      {saved && <p role="status" className="text-sm text-emerald-800">{t.saved(saved)}</p>}
      {error != null && <p role="alert" className="text-sm text-amber-800">{message}</p>}

      {permissions && (
        <form key={permissions.document_id} onSubmit={save} className="space-y-4 border-t border-slate-200 pt-4">
          <div>
            <h3 className="font-medium">{permissions.title}</h3>
            <p className="text-sm text-slate-600">{permissions.document_id}</p>
            {permissions.classification === null && <p className="text-sm text-slate-600">{t.unclassified}</p>}
          </div>
          <fieldset disabled={pending !== null || stale} className="grid gap-4 sm:grid-cols-2">
            <label className="grid gap-2 text-sm font-medium sm:col-span-2">
              {t.classification}
              <select name="classification" className={field} defaultValue={permissions.classification ?? ""} required>
                <option value="" disabled>{t.select}</option>
                {Object.entries(t.classes).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
              </select>
            </label>
            <label className="grid gap-2 text-sm font-medium">
              {t.offices}
              <textarea name="office_ids" className={field} rows={3} spellCheck={false}
                defaultValue={permissions.office_ids.join("\n")} aria-describedby="grant-format" />
            </label>
            <label className="grid gap-2 text-sm font-medium">
              {t.users}
              <textarea name="user_ids" className={field} rows={3} spellCheck={false}
                defaultValue={permissions.user_ids.join("\n")} aria-describedby="grant-format" />
            </label>
          </fieldset>
          <p id="grant-format" className="text-sm text-slate-600">{t.format} {t.rules}</p>
          <Button type="submit" disabled={pending !== null || stale}>{pending === "save" ? t.saving : t.save}</Button>
        </form>
      )}
    </section>
  );
}
