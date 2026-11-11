import type { Metadata } from "next";
import { ProjectDocumentation } from "@/components/project-documentation";
import { SystemStatus } from "@/components/system-status";
import { docsContent } from "@/lib/docs-content";
import { getLocale } from "@/lib/locale";

export async function generateMetadata(): Promise<Metadata> {
  const { meta } = docsContent[await getLocale()];
  return { title: meta.title, description: meta.description };
}

export default async function DocsPage() {
  const locale = await getLocale();
  return <ProjectDocumentation copy={docsContent[locale]} locale={locale}>
    <SystemStatus />
  </ProjectDocumentation>;
}
