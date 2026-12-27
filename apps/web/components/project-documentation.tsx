"use client";

import { useEffect, useState, type ReactNode } from "react";
import Image from "next/image";
import Link from "next/link";
import {
  AppWindow, ArrowDown, ArrowRight, ArrowUp, BookOpenText, Check, CheckCircle2,
  ChevronDown, ClipboardCheck, Code2, Copy, Cpu, Database, FileCheck2, Files,
  FolderDown, Globe2, Layers, Lightbulb, Network, ScanText, ShieldCheck, Sparkles,
  Sprout, Target, UserCheck, Users, Workflow,
} from "lucide-react";
import { teamMembers, type DocsContent, type FeatureStatus } from "@/lib/docs-content";
import { formatNumber, type Locale } from "@/lib/i18n";
import styles from "./project-documentation.module.css";

const featureIcons = { qa: BookOpenText, sources: FolderDown, ocr: ScanText, simplify: BookOpenText, access: UserCheck, pii: ShieldCheck, audit: FileCheck2, future: Sparkles };
const questionIcons = [AppWindow, Workflow, Network, Database, Cpu, UserCheck];
const sourceIcons = [Globe2, FolderDown, ScanText, UserCheck, Layers, ClipboardCheck];
const references = ["README.md", "docs/GovCopilot_System_Design.md", "docs/architecture.md", "docs/api.md", "docs/future-directions.md", "docs/eval-report.md", "docs/guideline/releases.md"];
const repositoryUrl = "https://github.com/hasanmehediii/GovCopilot/blob/main/";

function SectionHeading({ id, label, title, intro }: { id: string; label: string; title: string; intro?: string }) {
  return <div className={styles.sectionHeading}>
    <p className={styles.eyebrow}>{label}</p>
    <h2 id={`${id}-title`}>{title}</h2>
    {intro && <p className={styles.intro}>{intro}</p>}
  </div>;
}

function CopyCommand({ label, command, copy }: { label: string; command: string; copy: DocsContent["resources"] }) {
  const [result, setResult] = useState<"idle" | "copied" | "failed">("idle");
  async function handleCopy() {
    try { await navigator.clipboard.writeText(command); setResult("copied"); }
    catch { setResult("failed"); }
  }
  return <div className={styles.command}>
    <div className={styles.commandHeader}><span>{label}</span>
      <button type="button" onClick={handleCopy} aria-label={`${copy.copy}: ${label}`}>
        {result === "copied" ? <Check size={14} aria-hidden /> : <Copy size={14} aria-hidden />}
        {result === "copied" ? copy.copied : copy.copy}
      </button>
    </div>
    <pre><code>{command}</code></pre>
    <span className={styles.copyResult} role="status">{result === "failed" ? copy.copyFailed : result === "copied" ? copy.copied : ""}</span>
  </div>;
}

function ArchitectureExplorer({ copy, locale }: { copy: DocsContent["architecture"]; locale: Locale }) {
  const [mode, setMode] = useState<"question" | "sources">("question");
  const [selected, setSelected] = useState(0);
  const nodes = copy.flows[mode];
  const icons = mode === "question" ? questionIcons : sourceIcons;
  const active = nodes[selected];
  const ActiveIcon = icons[selected];
  return <div className={styles.architecture}>
    <div className={styles.switcher} role="group" aria-label={copy.title}>
      {(["question", "sources"] as const).map((key) => <button key={key} type="button" aria-pressed={mode === key}
        onClick={() => { setMode(key); setSelected(0); }}>
        {key === "question" ? <BookOpenText size={16} aria-hidden /> : <FolderDown size={16} aria-hidden />}{copy.modes[key]}
      </button>)}
    </div>
    <ol className={styles.flow} aria-label={copy.modes[mode]}>
      {nodes.map((node, index) => {
        const Icon = icons[index];
        return <li key={node.id}>
          <button type="button" aria-pressed={selected === index} aria-controls="architecture-detail"
            onClick={() => setSelected(index)} className={styles.flowNode}>
            <span className={styles.flowNumber}>{formatNumber(locale, index + 1)}</span>
            <Icon size={25} aria-hidden /><span>{node.title}</span>
          </button>
          {index < nodes.length - 1 && <ArrowRight className={styles.flowArrow} size={18} aria-hidden />}
        </li>;
      })}
    </ol>
    <div id="architecture-detail" className={styles.flowDetail} role="status" aria-live="polite" aria-atomic="true">
      <div className={styles.detailIcon}><ActiveIcon size={25} aria-hidden /></div>
      <div><p className={styles.smallLabel}>{copy.detailLabel}</p><h3>{active.title}</h3><p className={styles.technology}>{active.technology}</p><p>{active.detail}</p></div>
    </div>
    <div className={styles.architectureNotes}>{copy.notes.map((note) => <p key={note}><CheckCircle2 size={17} aria-hidden />{note}</p>)}</div>
  </div>;
}

export function ProjectDocumentation({ copy, locale, apiDocsUrl, children }: { copy: DocsContent; locale: Locale; apiDocsUrl: string; children: ReactNode }) {
  const [filter, setFilter] = useState<FeatureStatus | "all">("all");
  const [step, setStep] = useState(0);
  const [activeSection, setActiveSection] = useState("overview");
  const features = copy.features.items.filter((item) => filter === "all" || item.status === filter);
  useEffect(() => {
    if (typeof IntersectionObserver === "undefined") return;
    const observer = new IntersectionObserver((entries) => {
      const visible = entries.filter((entry) => entry.isIntersecting).sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top);
      if (visible[0]) setActiveSection(visible[0].target.id);
    }, { rootMargin: "-12% 0px -65% 0px", threshold: 0 });
    for (const link of copy.navigation.links) {
      const element = document.getElementById(link.id);
      if (element) observer.observe(element);
    }
    return () => observer.disconnect();
  }, [copy.navigation.links]);

  return <div className={styles.page} id="docs-top">
    <header className={styles.hero}>
      <div className={styles.heroMain}>
        <p className={styles.eyebrow}><Sprout size={15} aria-hidden />{copy.hero.eyebrow}</p>
        <span className={styles.prototype}>{copy.hero.status}</span>
        <h1>{copy.hero.title}</h1>
        <p className={styles.heroIntro}>{copy.hero.intro}</p>
        <div className={styles.actions}>
          <Link href="/ask" className={styles.primaryAction}>{copy.hero.primary}<ArrowRight size={16} aria-hidden /></Link>
          <a href="#architecture" className={styles.secondaryAction}>{copy.hero.secondary}<ArrowDown size={16} aria-hidden /></a>
        </div>
      </div>
      <aside className={styles.heroPromise} aria-label={copy.hero.promise}>
        <span className={styles.promiseIcon}><BookOpenText size={30} aria-hidden /></span>
        <h2>{copy.hero.promise}</h2>
        <ol>{copy.hero.points.map((point, i) => <li key={point}><span>{formatNumber(locale, i + 1)}</span>{point}</li>)}</ol>
      </aside>
    </header>

    <nav className={styles.sectionNav} aria-label={copy.navigation.label}>
      {copy.navigation.links.map(({ id, label }) => <a key={id} href={`#${id}`} aria-current={activeSection === id ? "location" : undefined}>{label}</a>)}
    </nav>

    <section id="overview" aria-labelledby="overview-title" className={styles.section}>
      <SectionHeading id="overview" {...copy.overview} />
      <div className={styles.overviewGrid}>
        <article className={styles.problem}><Files size={23} aria-hidden /><h3>{copy.overview.problemTitle}</h3><p>{copy.overview.problem}</p></article>
        <article className={styles.user}><Users size={23} aria-hidden /><h3>{copy.overview.userTitle}</h3><p>{copy.overview.user}</p></article>
      </div>
      <p className={styles.boundary}><UserCheck size={20} aria-hidden />{copy.overview.boundary}</p>
    </section>

    <section id="features" aria-labelledby="features-title" className={styles.section}>
      <SectionHeading id="features" {...copy.features} />
      <div className={styles.filterBar} role="group" aria-label={copy.features.title}>
        {(["all", "implemented", "preview", "planned"] as const).map((key) => <button key={key} type="button" aria-pressed={filter === key}
          onClick={() => setFilter(key)} aria-controls="docs-feature-list">{copy.features.filters[key]}</button>)}
      </div>
      <div id="docs-feature-list" className={styles.featureGrid}>
        {features.map((feature) => {
          const Icon = featureIcons[feature.id as keyof typeof featureIcons];
          return <article key={feature.id} className={styles.feature}>
            <div className={styles.featureTop}><span className={styles.featureIcon}><Icon size={22} aria-hidden /></span><span className={`${styles.featureStatus} ${styles[feature.status]}`}>{copy.features.filters[feature.status]}</span></div>
            <h3>{feature.title}</h3><p>{feature.description}</p>
            {feature.href && <Link className={styles.textLink} href={feature.href}>{feature.action}<ArrowRight size={15} aria-hidden /></Link>}
          </article>;
        })}
      </div>
    </section>

    <section id="usage" aria-labelledby="usage-title" className={styles.section}>
      <SectionHeading id="usage" {...copy.usage} />
      <div className={styles.usageGrid}>
        <div className={styles.walkthrough}>
          <ol className={styles.steps}>{copy.usage.steps.map((item, i) => <li key={item.title}>
            <button type="button" aria-pressed={step === i} aria-controls="docs-usage-detail" onClick={() => setStep(i)}><span>{formatNumber(locale, i + 1)}</span>{item.title}<ArrowRight size={16} aria-hidden /></button>
          </li>)}</ol>
          <div id="docs-usage-detail" className={styles.stepDetail} role="status" aria-live="polite" aria-atomic="true"><h3>{copy.usage.steps[step].title}</h3><p>{copy.usage.steps[step].detail}</p></div>
        </div>
        <aside className={styles.example}><span className={styles.exampleIcon}><BookOpenText size={25} aria-hidden /></span><p className={styles.smallLabel}>{copy.usage.exampleLabel}</p><blockquote lang="bn">{copy.usage.question}</blockquote><p>{copy.usage.exampleNote}</p><Link href="/ask" className={styles.textLink}>{copy.usage.action}<ArrowRight size={16} aria-hidden /></Link></aside>
      </div>
    </section>

    <section id="architecture" aria-labelledby="architecture-title" className={styles.section}>
      <SectionHeading id="architecture" {...copy.architecture} />
      <ArchitectureExplorer copy={copy.architecture} locale={locale} />
    </section>

    <section id="system-design" aria-labelledby="system-design-title" className={styles.section}>
      <SectionHeading id="system-design" {...copy.design} />
      <div className={styles.safeguards}>{copy.design.principles.map((item) => <article key={item.title}>
        <Layers size={22} aria-hidden /><h3>{item.title}</h3><p>{item.detail}</p>
      </article>)}</div>
      <div className={styles.serviceTable} role="region" aria-label={copy.design.servicesTitle} tabIndex={0}>
        <table>
          <caption>{copy.design.servicesTitle}</caption>
          <thead><tr><th scope="col">{copy.design.columns.service}</th><th scope="col">{copy.design.columns.runtime}</th><th scope="col">{copy.design.columns.responsibility}</th></tr></thead>
          <tbody>{copy.design.services.map((service) => <tr key={service.name}>
            <th scope="row">{service.name}</th><td>{service.runtime}</td><td>{service.responsibility}</td>
          </tr>)}</tbody>
        </table>
      </div>
      <p className={styles.runtimeNote}>{copy.design.deployment}</p>
    </section>

    <section id="evidence" aria-labelledby="evidence-title" className={styles.section}>
      <SectionHeading id="evidence" {...copy.evidence} />
      <div className={styles.safeguards}>{copy.evidence.safeguards.map((item) => <article key={item.title}><ShieldCheck size={22} aria-hidden /><h3>{item.title}</h3><p>{item.detail}</p></article>)}</div>
      <div className={styles.baseline}>
        <div className={styles.baselineHeading}><span className={styles.smallLabel}>{copy.evidence.baseline}</span><p>{copy.evidence.scope}</p></div>
        <div className={styles.evidenceGrid}>
          <div className={styles.metrics}>{copy.evidence.metrics.map((metric) => <div key={metric.label}><strong>{metric.value}</strong><span>{metric.label}</span></div>)}</div>
          <div className={styles.results}><h3>{copy.evidence.outcomeLabel}</h3><table><caption className="sr-only">{copy.evidence.outcomeLabel}</caption><thead><tr><th scope="col">{copy.evidence.outcomeLabel}</th><th scope="col">{copy.evidence.countLabel}</th></tr></thead><tbody>{copy.evidence.outcomes.map((outcome) => <tr key={outcome.label}><th scope="row">{outcome.label}</th><td>{formatNumber(locale, outcome.value)}</td></tr>)}</tbody></table></div>
        </div>
        <p className={styles.evaluationCaveat}>{copy.evidence.caveat}</p><p className={styles.reference}>{copy.evidence.reference}</p>
      </div>
    </section>

    <section id="runtime" aria-labelledby="runtime-title" className={styles.section}>
      <SectionHeading id="runtime" {...copy.runtime} />
      {children}<p className={styles.runtimeNote}>{copy.runtime.note}</p>
    </section>

    <section id="business" aria-labelledby="business-title" className={styles.section}>
      <SectionHeading id="business" {...copy.business} />
      <div className={styles.business}>
        <div className={styles.businessTop}><span className={styles.hypothesis}><Lightbulb size={15} aria-hidden />{copy.business.hypothesis}</span><h3>{copy.business.customerTitle}</h3><p>{copy.business.customer}</p></div>
        <div className={styles.businessBody}>
          <div><h3 className={styles.subheading}>{copy.business.revenueTitle}</h3><div className={styles.offerings}>{copy.business.offerings.map((offer, i) => <article key={offer.title}><span>{formatNumber(locale, i + 1)}</span><div><h4>{offer.title}</h4><p>{offer.detail}</p></div></article>)}</div></div>
          <aside className={styles.pilotKpis}><Target size={24} aria-hidden /><h3>{copy.business.pilotTitle}</h3><ul>{copy.business.kpis.map((kpi) => <li key={kpi}><Check size={16} aria-hidden />{kpi}</li>)}</ul><h4>{copy.business.costTitle}</h4><p>{copy.business.costs}</p></aside>
        </div>
        <p className={styles.businessCaveat}>{copy.business.caveat}</p>
      </div>
    </section>

    <section id="roadmap" aria-labelledby="roadmap-title" className={styles.section}>
      <SectionHeading id="roadmap" {...copy.roadmap} />
      <ol className={styles.roadmap}>{copy.roadmap.stages.map((stage, i) => <li key={stage.title}><span className={styles.milestone}>{formatNumber(locale, i + 1)}</span><div><span className={styles.smallLabel}>{stage.status}</span><h3>{stage.title}</h3><p>{stage.detail}</p></div></li>)}</ol>
    </section>

    <section id="team" aria-labelledby="team-title" className={styles.section}>
      <div className={styles.teamHeading}>
        <Image src="/team/logo.png" width={84} height={84} alt="DU_Prompt&Pray" />
        <SectionHeading id="team" label={copy.team.label} title="DU_Prompt&Pray" />
      </div>
      <figure className={styles.teamPhoto}>
        <Image src="/team/team.jpg" width={1158} height={875} sizes="(max-width: 760px) 100vw, 760px"
          alt={teamMembers.map((member) => member.name).join(", ")} />
        <figcaption>{copy.team.caption}</figcaption>
      </figure>
      <ol className={styles.team}>
        {teamMembers.map((member) => (
          <li key={member.name}>
            <h3>{member.name}</h3>
            <p>{member.role[locale]}</p>
            <a className={styles.textLink} href={member.portfolio} target="_blank" rel="noreferrer"
              aria-label={member.name + " · " + copy.team.portfolio}>
              {copy.team.portfolio}<ArrowRight size={15} aria-hidden />
            </a>
          </li>
        ))}
      </ol>
    </section>

    <section id="resources" aria-labelledby="resources-title" className={styles.section}>
      <SectionHeading id="resources" {...copy.resources} />
      <div className={styles.faqs}>{copy.resources.faqs.map((faq) => <details key={faq.question}><summary>{faq.question}<ChevronDown size={18} aria-hidden /></summary><p>{faq.answer}</p></details>)}</div>
      <details className={styles.operator}>
        <summary><Code2 size={19} aria-hidden />{copy.resources.operatorTitle}<ChevronDown size={18} aria-hidden /></summary>
        <div className={styles.operatorContent}>
          <p>{copy.resources.operatorIntro}</p>
          <div className={styles.commands}><CopyCommand label={copy.resources.commandLabel} command="npm run dev" copy={copy.resources} /><CopyCommand label={copy.resources.checksLabel} command={"npm run corpus:status\nnpm run demo:check"} copy={copy.resources} /></div>
          <p className={styles.runtimeNote}><a href={apiDocsUrl} target="_blank" rel="noreferrer" className={styles.textLink}>{copy.resources.apiReference}<ArrowRight size={15} aria-hidden /></a></p>
          <h3>{copy.resources.referencesTitle}</h3>
          <ul className={styles.referenceList}>{references.map((reference) => <li key={reference}><a href={`${repositoryUrl}${reference}`} target="_blank" rel="noreferrer"><code>{reference}</code></a></li>)}</ul>
        </div>
      </details>
    </section>

    <footer className={styles.closing}><span className={styles.closingIcon}><CheckCircle2 size={28} aria-hidden /></span><h2>{copy.closing.title}</h2><p>{copy.closing.body}</p><div className={styles.actions}><Link href="/ask" className={styles.primaryAction}>{copy.closing.action}<ArrowRight size={16} aria-hidden /></Link><a href="#docs-top" className={styles.secondaryAction}>{copy.closing.back}<ArrowUp size={16} aria-hidden /></a></div></footer>
  </div>;
}
