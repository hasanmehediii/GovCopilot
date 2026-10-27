import { AuditCheck } from "@/components/audit-check";
export default function AuditPage() {
  return <><p className="eyebrow mb-3">Traceable by design</p><h1 className="text-3xl font-semibold tracking-tight">Audit trail</h1><p className="mt-3 text-sm text-slate-500">Verify the tool execution chain stored in your local database.</p><AuditCheck /></>;
}
