import { AcquisitionWorkspace } from "@/components/acquisition-workspace";
import { DocumentAccessPanel } from "@/components/document-access-panel";
import { SourceReview } from "@/components/source-review";
import { getMessages } from "@/lib/locale";

export default async function SourcesPage() {
  const t = (await getMessages()).sources;
  return <div>
    <p className="eyebrow mb-3">{t.eyebrow}</p>
    <h1 className="text-3xl font-semibold tracking-tight">{t.title}</h1>
    <p className="mt-3 max-w-3xl text-sm leading-7 text-slate-500">{t.intro}</p>
    <AcquisitionWorkspace />
    <SourceReview />
    <DocumentAccessPanel />
  </div>;
}
