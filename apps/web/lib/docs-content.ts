import type { Locale } from "./i18n";

export type FeatureStatus = "implemented" | "preview" | "planned";
export type FlowNode = { id: string; title: string; technology: string; detail: string };
export type DocsContent = {
  meta: { title: string; description: string };
  hero: { eyebrow: string; title: string; intro: string; status: string; primary: string; secondary: string; promise: string; points: string[] };
  navigation: { label: string; links: { id: string; label: string }[] };
  overview: { label: string; title: string; intro: string; problemTitle: string; problem: string; userTitle: string; user: string; boundary: string };
  features: { label: string; title: string; intro: string; filters: Record<FeatureStatus | "all", string>; items: { id: string; title: string; status: FeatureStatus; description: string; href?: string; action?: string }[] };
  usage: { label: string; title: string; intro: string; steps: { title: string; detail: string }[]; exampleLabel: string; question: string; exampleNote: string; action: string };
  architecture: { label: string; title: string; intro: string; modes: { question: string; sources: string }; flows: { question: FlowNode[]; sources: FlowNode[] }; detailLabel: string; notes: string[] };
  design: { label: string; title: string; intro: string; principles: { title: string; detail: string }[]; servicesTitle: string; columns: { service: string; runtime: string; responsibility: string }; services: { name: string; runtime: string; responsibility: string }[]; deployment: string };
  evidence: { label: string; title: string; intro: string; safeguards: { title: string; detail: string }[]; baseline: string; scope: string; metrics: { value: string; label: string }[]; outcomeLabel: string; outcomes: { label: string; value: number }[]; countLabel: string; caveat: string; reference: string };
  runtime: { label: string; title: string; intro: string; note: string };
  business: { label: string; title: string; intro: string; hypothesis: string; customerTitle: string; customer: string; revenueTitle: string; offerings: { title: string; detail: string }[]; costTitle: string; costs: string; pilotTitle: string; kpis: string[]; caveat: string };
  roadmap: { label: string; title: string; intro: string; stages: { title: string; status: string; detail: string }[] };
  team: { label: string; caption: string; portfolio: string };
  resources: { label: string; title: string; intro: string; operatorTitle: string; operatorIntro: string; commandLabel: string; checksLabel: string; copy: string; copied: string; copyFailed: string; referencesTitle: string; apiReference: string; faqs: { question: string; answer: string }[] };
  closing: { title: string; body: string; action: string; back: string };
};

export const teamMembers = [
  {
    name: "Jubayer Ahmed Sojib", portfolio: "https://portfolio-theta-weld-61.vercel.app",
    role: { en: "Retrieval, local AI and evaluation", bn: "তথ্য অনুসন্ধান, লোকাল এআই ও মূল্যায়ন" },
  },
  {
    name: "Md Akram Khan", portfolio: "https://md-akram-khan.github.io/My-Portfolio/",
    role: { en: "Backend, runtime and acquisition worker", bn: "ব্যাকএন্ড, রানটাইম ও নথি সংগ্রহ" },
  },
  {
    name: "Nafisha Akhter Tuli", portfolio: "https://nafisha3588.github.io/",
    role: { en: "Official corpus, OCR and source review", bn: "সরকারি নথি, ওসিআর ও উৎস পর্যালোচনা" },
  },
  {
    name: "Mehedi Hasan", portfolio: "https://hasanmehediii.github.io/",
    role: { en: "Product, pilot scope and officer validation", bn: "পণ্য পরিকল্পনা, পাইলট ও কর্মকর্তাদের ব্যবহার যাচাই" },
  },
  {
    name: "Farhan Bin Rabbani", portfolio: "https://robbunny.github.io/",
    role: { en: "Frontend and evidence viewer", bn: "ফ্রন্টএন্ড ও মূল নথি দেখার সুবিধা" },
  },
];

const en: DocsContent = {
  meta: { title: "Project documentation", description: "Explore GovCopilot's system design, architecture, features, deployment, usage, evaluation and roadmap." },
  hero: {
    eyebrow: "THE GOVCOPILOT PROJECT GUIDE", title: "Policy answers.\nEvidence you can inspect.",
    intro: "A closer look at Dhara: what we are building, how the AI works, and how a Bangladesh public servant can use it.",
    status: "PolicyLens v0.1", primary: "Try PolicyLens", secondary: "Explore the architecture",
    promise: "One question. A traceable path to its source.",
    points: ["Ask in Bangla or English", "Inspect exact quotations and page references", "Open the original PDF and make your own decision"],
  },
  navigation: { label: "Project guide sections", links: [
    { id: "overview", label: "The problem" }, { id: "features", label: "Features" }, { id: "usage", label: "Usage" },
    { id: "architecture", label: "Architecture" }, { id: "system-design", label: "System design" }, { id: "evidence", label: "Evidence" }, { id: "runtime", label: "Live status" },
    { id: "business", label: "Business idea" }, { id: "roadmap", label: "Roadmap" }, { id: "team", label: "Team" }, { id: "resources", label: "FAQ & setup" },
  ] },
  overview: {
    label: "01 / THE PROBLEM", title: "Finding a policy is only half the work.",
    intro: "Officers also need the right clause, the right edition, and a source they can check before acting.",
    problemTitle: "Scattered documents, difficult answers", problem: "Policies live across circulars, amendments and scanned PDFs. Manual lookup depends on knowing where to search. A fluent AI answer alone does not establish what a document actually says.",
    userTitle: "A focused first user", user: "An administration or training officer looking up training, higher education or internship rules. The first pilot targets one office and six public official documents.",
    boundary: "GovCopilot supports officer review. It does not issue legal verdicts or approve administrative decisions. Officer validation is still pending.",
  },
  features: {
    label: "02 / PRODUCT CAPABILITIES", title: "What you can use, and what comes next.",
    intro: "Implemented means code is available. It does not mean the feature has passed a production or officer-acceptance review.",
    filters: { all: "All features", implemented: "Implemented", preview: "Preview", planned: "Planned" },
    items: [
      { id: "qa", title: "PolicyLens", status: "implemented", description: "Document-scoped Bangla/English Q&A, exact quotes, page citations, trace IDs and an original-PDF viewer.", href: "/ask", action: "Ask a policy question" },
      { id: "sources", title: "Official source collection", status: "implemented", description: "Bounded discovery and linked-PDF downloads through durable SQL jobs. Human review gates approval and indexing.", href: "/sources", action: "Open source collection" },
      { id: "ocr", title: "PDF extraction and Bangla OCR", status: "implemented", description: "Page-preserving text extraction, Bengali/English OCR, quality warnings and hash-pinned artifacts. Operators review text before ingestion." },
      { id: "simplify", title: "Section explanations", status: "implemented", description: "Open a numbered section in the Ask workspace for a plain-language explanation with quotes and page references.", href: "/ask", action: "Explore a section" },
      { id: "access", title: "Document access", status: "implemented", description: "Session login, role checks and document grants are available with AUTH_MODE=required." },
      { id: "pii", title: "PII masking", status: "preview", description: "Pattern-based masking of email, BD phone and identity-number candidates in synthetic text. Full secure PDF redaction and RTI case handling are planned.", href: "/rti", action: "Try the text preview" },
      { id: "audit", title: "Audit-chain verification", status: "preview", description: "Metadata-only audit records, a hash chain and a separate local anchor support development integrity checks. Production audit guarantees remain unestablished.", href: "/audit", action: "Inspect the audit tools" },
      { id: "future", title: "Summaries and approval workflows", status: "planned", description: "Cited summaries, PolicyDiff, ActionDesk review/approval and full RTI workflows are future work." },
    ],
  },
  usage: {
    label: "03 / A QUESTION-TO-SOURCE WALKTHROUGH", title: "How an officer uses PolicyLens.",
    intro: "Select a step to explore the workflow. This guide explains the product flow without generating a policy answer.",
    steps: [
      { title: "Choose a document", detail: "Open Ask the Law and select an indexed policy, or search across the indexed collection. The pilot uses public official publications." },
      { title: "Ask in your language", detail: "Enter a Bangla or English question and choose the answer language. A document filter keeps retrieval inside the selected policy." },
      { title: "Inspect the evidence", detail: "Read the answer alongside its source quotations and page references. Inspect the trace for retrieval and answer timings. Unsupported answers and unavailable services have different statuses." },
      { title: "Verify the original page", detail: "Open the saved PDF from the citation and compare the wording yourself. The viewer checks the saved document against its indexed hash. The officer retains the decision." },
    ],
    exampleLabel: "Example question · Internship Policy, 2023",
    question: "ইন্টার্নশিপ নীতিমালার আওতায় প্রার্থীর আবেদনের ন্যূনতম শিক্ষাগত যোগ্যতা কী?",
    exampleNote: "The source must be indexed first. This example does not assert an eligibility rule or fabricate an answer.", action: "Open the Q&A workspace",
  },
  architecture: {
    label: "04 / UNDER THE HOOD", title: "Two pipelines. One evidence trail.",
    intro: "Explore the logical flow, then select a component for implementation details. Source preparation stays separate from answering questions.",
    modes: { question: "Question answering", sources: "Source preparation" }, detailLabel: "Component details",
    flows: {
      question: [
        { id: "web", title: "Officer workspace", technology: "Next.js · React · TypeScript", detail: "The bilingual Next.js workspace sends a question and optional document filter through a same-origin API proxy to FastAPI. Evidence, trace timings and the source viewer return to this interface." },
        { id: "graph", title: "Gateway and workflow", technology: "FastAPI · LangGraph", detail: "FastAPI validates the request. LangGraph runs a bounded two-stage workflow: retrieve_via_mcp, then answer_with_citations. This is not autonomous multi-agent planning or a legal compliance verdict engine." },
        { id: "mcp", title: "MCP tool boundary", technology: "Official MCP SDK · Streamable HTTP", detail: "An actual MCP client/server round trip invokes search_laws and the source tools. The Q&A flow retrieves through MCP rather than bypassing it to query files or the database directly." },
        { id: "search", title: "Hybrid retrieval", technology: "PostgreSQL · pgvector · BGE-M3 · RRF", detail: "PostgreSQL full-text search and optional BGE-M3 vectors produce keyword and dense rankings. Reciprocal rank fusion combines them. SQLite provides a small-corpus development fallback. A reranker helper exists but the active Q&A graph does not call it." },
        { id: "generation", title: "Answer and checks", technology: "Ollama · Qwen2.5 · Citation validation", detail: "Retrieved passages return to LangGraph. The local Qwen2.5 model generates structured output through Ollama. Checks cover citation IDs, quote matching and heuristic number/claim support. Empty retrieval skips generation. Explicit outcomes include not_found, invalid_citations and model_unavailable." },
        { id: "review", title: "Officer verification", technology: "Quotes · Original PDF · Trace", detail: "The API verifies the saved PDF path and SHA-256 against indexed metadata before serving it. The officer compares the cited wording with the original page. Citation integrity alone does not prove semantic or legal correctness." },
      ],
      sources: [
        { id: "discover", title: "Find official sources", technology: "MoPA · Cabinet Division", detail: "Supported adapters perform bounded discovery on official websites and record publisher pages and linked PDF provenance. Broader source adapters and amendment handling remain future work." },
        { id: "jobs", title: "Collect in background", technology: "SQL queue · Separate worker", detail: "Opt-in acquisition requests travel through API and MCP into a durable SQL queue. A separate worker handles download, extraction and retries. Redis is optional and does not store this acquisition queue." },
        { id: "extract", title: "Extract or OCR", technology: "PyMuPDF · Tesseract ben/eng", detail: "Native extraction or local Bengali/English OCR preserves page numbers. Quality warnings, raw text and extraction artifacts help reviewers inspect glyphs, reading order and tables." },
        { id: "approve", title: "Human source review", technology: "Source register · Pinned artifacts", detail: "A reviewer checks the original PDF, provenance, extracted text, hashes and page coverage. A completed download or OCR job never approves a source or indexes it automatically." },
        { id: "index", title: "Chunk and index", technology: "Page-local chunks · Optional embeddings", detail: "Explicit ingestion creates roughly 1,600-character page-local chunks with 200-character overlap, records provenance and optionally computes 1,024-dimensional BGE-M3 embeddings. Re-ingestion reconciles withdrawn or de-approved records." },
        { id: "corpus", title: "Check corpus readiness", technology: "Corpus status · Version-pinned evaluation", detail: "Readiness and demo checks verify artifact/index agreement. Evaluation pins corpus and model versions. A database count or an approved register row alone does not establish readable, reviewed evidence." },
      ],
    },
    notes: ["Q&A can run offline over indexed local documents after provisioning. Discovery, dependency downloads and model downloads need network access.", "API, MCP, ingestion and the worker must share the intended database and source-data directory. Alembic manages schema changes."],
  },
  design: {
    label: "SYSTEM DESIGN", title: "Service boundaries, storage and deployment.",
    intro: "The current implementation separates the web interface, API workflow, MCP tools and source preparation. Several containers can use one published image with different startup commands.",
    principles: [
      { title: "Cite or abstain", detail: "Retrieval supplies page-level evidence before generation. The response must pass citation checks; unsupported answers are rejected and the officer reviews the original source." },
      { title: "Prepare sources separately", detail: "Collection, OCR and human approval happen before explicit ingestion. Downloading a document does not make it an approved source for answers." },
      { title: "Share contracts, separate processes", detail: "API, MCP and ingestion share Python settings and database models. MCP is a separate server reached through the official SDK; Alembic manages schema changes." },
    ],
    servicesTitle: "Runtime components", columns: { service: "Service", runtime: "Image / runtime", responsibility: "Responsibility" },
    services: [
      { name: "Web", runtime: "govcopilot-web · Next.js", responsibility: "Bilingual interface, same-origin API proxy, citations and source viewer." },
      { name: "API", runtime: "govcopilot-api · FastAPI / LangGraph", responsibility: "Request validation, bounded Q&A workflow, local model calls and answer checks." },
      { name: "MCP server", runtime: "govcopilot-api · services.mcp_server.server", responsibility: "Separate container for retrieval, source metadata, PII previews and audit tools." },
      { name: "Migrations", runtime: "govcopilot-api · Alembic", responsibility: "One-off database schema upgrades before application services start." },
      { name: "Worker / OCR tools", runtime: "govcopilot-ocr · Python / Tesseract", responsibility: "Optional SQL acquisition jobs, PDF extraction and Bengali/English OCR." },
      { name: "PostgreSQL + pgvector", runtime: "Upstream pgvector image", responsibility: "Document metadata, page chunks, optional vectors, acquisition jobs and audit events." },
      { name: "Ollama", runtime: "Upstream Ollama image", responsibility: "Local Qwen2.5 generation and optional BGE-M3 embeddings." },
      { name: "Redis", runtime: "Upstream Redis image · optional", responsibility: "Optional connectivity diagnostic; the acquisition queue is stored in SQL." },
    ],
    deployment: "Docker Compose runs these services separately using three GovCopilot images and upstream infrastructure images. API/MCP share the intended database and source snapshots. PDFs and the separate audit anchor need persistent storage. Shared deployments require an access policy, host restrictions and persistent storage.",
  },
  evidence: {
    label: "05 / TRUST AND EVIDENCE", title: "Measured results, with their limits.",
    intro: "We separate evidence integrity, answer correctness and deployment readiness. Each needs its own review.",
    safeguards: [
      { title: "Source integrity", detail: "Page provenance, pinned hashes and saved-PDF checks connect the answer to a specific document snapshot." },
      { title: "Explicit abstention", detail: "Missing evidence and rejected answers have clear outcomes. Model unavailability is distinct from information not found." },
      { title: "Human accountability", detail: "Officers inspect the original page before acting. Automated quote checks do not replace domain review." },
    ],
    baseline: "Recorded development baseline · 6 November 2026", scope: "6 sources · 84 pages · 30 Bangla questions · Qwen2.5:3b + BGE-M3",
    metrics: [{ value: "19/20", label: "Expected pages retrieved in top 5" }, { value: "10/10", label: "Unanswerable questions correctly abstained" }],
    outcomeLabel: "Outcomes for the 20 answerable questions", countLabel: "Cases",
    outcomes: [{ label: "Grounded", value: 8 }, { label: "Not found", value: 7 }, { label: "Invalid citations", value: 4 }, { label: "Model unavailable", value: 1 }],
    caveat: "One recorded run on a separate Mac/SQLite runtime with a remote RTX 5090. Golden labels, corpus review and human claim correctness remain pending. Grounded is a validation status, not an accuracy score. These figures are not live service metrics.",
    reference: "Source: docs/eval-report.md. No independent answer-accuracy or time-saving result is claimed.",
  },
  runtime: { label: "06 / LIVE ENVIRONMENT", title: "The services running right now.", intro: "These values come from the current API health response. Refresh to check availability in this environment.", note: "Unavailable services are shown honestly. A ready service does not establish corpus approval, answer quality or production readiness. Redis is optional." },
  business: {
    label: "07 / THE BUSINESS IDEA", title: "Local software. Institutional support.",
    intro: "A proposed service model around an open-source core, starting with a narrow, reviewable office workflow.", hypothesis: "Business hypothesis · Not commercially validated",
    customerTitle: "Potential first customers", customer: "Government offices and training institutions with recurring policy queries. Start with one Bangladesh office. Wider institutional adoption is a future hypothesis.",
    revenueTitle: "Proposed paid services", offerings: [
      { title: "Deployment and corpus setup", detail: "Provision local infrastructure and prepare a reviewed document collection with source and edition records." },
      { title: "Training and onboarding", detail: "Teach officers to ask useful questions, inspect citations and verify the original page." },
      { title: "Annual support", detail: "Maintain the deployment, help review corpus updates and evaluate model changes." },
    ],
    costTitle: "What the model must cover", costs: "Local hardware, maintenance, document review, model evaluation and support. Local AI avoids a required paid model API, but does not make operating costs zero.",
    pilotTitle: "Pilot outcomes to measure", kpis: ["Question-to-source task completion", "Human-reviewed claim correctness", "Lookup time and answer latency", "Officer feedback and repeat use"],
    caveat: "Pricing, procurement route, willingness to pay, revenue and adoption have not been validated. No market-size or savings figures are assumed.",
  },
  roadmap: {
    label: "08 / WHAT COMES NEXT", title: "A pilot before a wider rollout.", intro: "The order follows the current project priorities. These are milestones, not promised delivery dates.",
    stages: [
      { title: "Validate the PolicyLens pilot", status: "Current priority", detail: "Restore and verify the intended corpus/runtime, run pinned evaluation, review claims independently and complete task sessions with at least two relevant officers." },
      { title: "Prepare shared office use", status: "Planned", detail: "Test document permissions and add cited summaries, HTTPS, monitoring and backup/restore checks. Compare stronger answer models and evaluate clause-aware retrieval." },
      { title: "Expand policy workflows", status: "Future scope", detail: "Evaluate PolicyDiff, durable ActionDesk review/approval, more official source adapters, and full RTI with secure PDF redaction." },
    ],
  },
  team: { label: "The team behind GovCopilot", caption: "From left to right", portfolio: "Portfolio" },
  resources: {
    label: "10 / PRACTICAL DETAILS", title: "Questions, setup and references.", intro: "The guide stays available even when the local model or backend is offline.",
    operatorTitle: "Local operator quick reference", operatorIntro: "After installing the repository dependencies, provisioning models/services and configuring the environment, start the app. Review and ingest approved sources separately. See README.md for the complete setup.",
    commandLabel: "Start the development app", checksLabel: "Read-only readiness checks", copy: "Copy", copied: "Copied", copyFailed: "Copy unavailable. Select and copy the command text.", referencesTitle: "Repository source trail", apiReference: "Developer API reference (Swagger)",
    faqs: [
      { question: "Does the AI decide what is legally allowed?", answer: "No. GovCopilot retrieves and explains source material. It does not issue a legal verdict or approve a decision. Officers must check the original page and apply their own judgment." },
      { question: "What happens if there is no supported answer?", answer: "The system returns an explicit status rather than presenting an unsupported answer. No retrieved evidence skips generation. Citation failures and model/service failures remain separate from not-found outcomes." },
      { question: "Can it work without internet access?", answer: "After dependencies, models and documents have been provisioned, Q&A over the indexed local corpus can run offline. Discovering or downloading new sources and initial setup require network access." },
      { question: "Is this ready for production or private records?", answer: "Production readiness is not established. Document permissions require AUTH_MODE=required. Operational acceptance is pending. The initial pilot uses public official documents. PII masking is a development preview, not secure document redaction." },
      { question: "Which features are still planned?", answer: "Cited summaries, PolicyDiff, ActionDesk approvals, full RTI case management and secure PDF redaction are planned. The API can already explain individual sections for review." },
    ],
  },
  closing: { title: "The next proof is an officer completing the task.", body: "One partner office, two officers, and a reviewed document collection. Measure whether they can ask a question and verify its source.", action: "Explore PolicyLens", back: "Back to top" },
};

const bn: DocsContent = {
  meta: { title: "প্রকল্পের ডকুমেন্টেশন", description: "GovCopilot-এর সিস্টেম ডিজাইন, আর্কিটেকচার, ফিচার, deployment, ব্যবহার, মূল্যায়ন ও ভবিষ্যৎ পরিকল্পনা।" },
  hero: {
    eyebrow: "GOVCOPILOT প্রকল্প পরিচিতি", title: "নীতিমালার উত্তর।\nযাচাই করার মতো প্রমাণ।",
    intro: "ধারাকে জানুন: আমরা কী তৈরি করছি, AI কীভাবে কাজ করে এবং বাংলাদেশের একজন সরকারি কর্মকর্তা কীভাবে এটি ব্যবহার করতে পারেন।",
    status: "PolicyLens v0.1 · উন্নয়নাধীন প্রোটোটাইপ", primary: "PolicyLens ব্যবহার করুন", secondary: "আর্কিটেকচার দেখুন",
    promise: "একটি প্রশ্ন। মূল উৎস পর্যন্ত যাচাইয়ের পথ।", points: ["বাংলা বা ইংরেজিতে প্রশ্ন করুন", "সরাসরি উদ্ধৃতি ও পৃষ্ঠা নম্বর দেখুন", "মূল PDF মিলিয়ে নিজে সিদ্ধান্ত নিন"],
  },
  navigation: { label: "প্রকল্প পরিচিতির বিভাগ", links: [
    { id: "overview", label: "সমস্যা" }, { id: "features", label: "ফিচার" }, { id: "usage", label: "ব্যবহার" },
    { id: "architecture", label: "আর্কিটেকচার" }, { id: "system-design", label: "সিস্টেম ডিজাইন" }, { id: "evidence", label: "মূল্যায়ন" }, { id: "runtime", label: "লাইভ অবস্থা" },
    { id: "business", label: "ব্যবসার ধারণা" }, { id: "roadmap", label: "পরিকল্পনা" }, { id: "team", label: "দল" }, { id: "resources", label: "প্রশ্ন ও সেটআপ" },
  ] },
  overview: {
    label: "০১ / সমস্যা", title: "নীতিমালা খুঁজে পাওয়াই পুরো কাজ নয়।", intro: "সিদ্ধান্তের আগে সঠিক ধারা, সঠিক সংস্করণ এবং যাচাইযোগ্য মূল উৎস দরকার।",
    problemTitle: "বিচ্ছিন্ন নথি, জটিল অনুসন্ধান", problem: "নীতিমালা ছড়িয়ে থাকে পরিপত্র, সংশোধনী ও স্ক্যান করা PDF-এ। হাতে খুঁজতে হলে আগে জানতে হয় কোথায় খুঁজবেন। AI-এর সাবলীল উত্তর একাই নথির বক্তব্যের প্রমাণ নয়।",
    userTitle: "প্রথম ব্যবহারকারী নির্দিষ্ট", user: "প্রশাসন বা প্রশিক্ষণ শাখার কর্মকর্তা, যিনি প্রশিক্ষণ, উচ্চশিক্ষা বা ইন্টার্নশিপের শর্ত খোঁজেন। প্রথম পাইলটের লক্ষ্য একটি দপ্তর ও ছয়টি প্রকাশ্য সরকারি নথি।",
    boundary: "GovCopilot কর্মকর্তার পর্যালোচনায় সহায়তা করে। এটি আইনি রায় বা প্রশাসনিক অনুমোদন দেয় না। বাস্তব কর্মকর্তার ব্যবহার যাচাই এখনো বাকি।",
  },
  features: {
    label: "০২ / ফিচার", title: "যা ব্যবহার করা যায়, যা সামনে আসবে।", intro: "বাস্তবায়িত অর্থ কোডে সুবিধাটি আছে। এটি production বা কর্মকর্তার গ্রহণযোগ্যতা পরীক্ষায় উত্তীর্ণ হওয়ার দাবি নয়।",
    filters: { all: "সব ফিচার", implemented: "বাস্তবায়িত", preview: "প্রিভিউ", planned: "পরিকল্পিত" },
    items: [
      { id: "qa", title: "PolicyLens", status: "implemented", description: "নির্দিষ্ট নথিতে বাংলা/ইংরেজি প্রশ্নোত্তর, সরাসরি উদ্ধৃতি, পৃষ্ঠা নম্বর, trace ID এবং মূল PDF দেখার সুবিধা।", href: "/ask", action: "নীতিমালা সম্পর্কে প্রশ্ন করুন" },
      { id: "sources", title: "সরকারি উৎস সংগ্রহ", status: "implemented", description: "সীমিত অনুসন্ধান ও সংযুক্ত PDF ডাউনলোডের জন্য টেকসই SQL job। মানুষের পর্যালোচনা ছাড়া approval বা indexing হয় না।", href: "/sources", action: "উৎস সংগ্রহ খুলুন" },
      { id: "ocr", title: "PDF extraction ও বাংলা OCR", status: "implemented", description: "পৃষ্ঠা অক্ষুণ্ণ রেখে লেখা সংগ্রহ, বাংলা/ইংরেজি OCR, গুণগত সতর্কতা ও hash-pinned artifact। ইনজেশনের আগে অপারেটর লেখা পর্যালোচনা করেন।" },
      { id: "pii", title: "ব্যক্তিগত তথ্য মাস্কিং", status: "preview", description: "কৃত্রিম লেখায় ইমেইল, বাংলাদেশি ফোন ও পরিচয় নম্বরের সম্ভাব্য অংশ pattern দিয়ে মাস্ক করে। নিরাপদ PDF redaction ও পূর্ণ RTI case handling ভবিষ্যৎ কাজ।", href: "/rti", action: "লেখার প্রিভিউ দেখুন" },
      { id: "simplify", title: "ধারার সহজ ব্যাখ্যা", status: "implemented", description: "আইন জিজ্ঞাসা পৃষ্ঠায় নম্বরযুক্ত ধারা খুলে উদ্ধৃতি ও পৃষ্ঠা নম্বরসহ সহজ ব্যাখ্যা দেখুন।", href: "/ask", action: "ধারা দেখুন" },
      { id: "access", title: "নথির প্রবেশাধিকার", status: "implemented", description: "AUTH_MODE=required থাকলে লগইন, ভূমিকা ও নথিভিত্তিক অনুমতি কার্যকর হয়।" },
      { id: "audit", title: "অডিট চেইন যাচাই", status: "preview", description: "Metadata-only record, hash chain ও আলাদা local anchor উন্নয়ন পর্যায়ের integrity check-এ সহায়তা করে। Production audit নিশ্চয়তা এখনো প্রতিষ্ঠিত নয়।", href: "/audit", action: "অডিট টুল দেখুন" },
      { id: "future", title: "সারাংশ ও অনুমোদন কর্মপ্রবাহ", status: "planned", description: "উৎসসহ সারাংশ, PolicyDiff, ActionDesk review/approval এবং পূর্ণ RTI কর্মপ্রবাহ ভবিষ্যৎ কাজ।" },
    ],
  },
  usage: {
    label: "০৩ / প্রশ্ন থেকে মূল উৎস", title: "একজন কর্মকর্তা যেভাবে ব্যবহার করবেন।", intro: "কোনো ধাপ বেছে বিস্তারিত দেখুন। এখানে কোনো নীতিমালার উত্তর তৈরি না করে ব্যবহারের পথ ব্যাখ্যা করা হয়েছে।",
    steps: [
      { title: "নথি বেছে নিন", detail: "আইন জিজ্ঞাসা খুলে indexed নীতিমালা বাছুন অথবা পুরো indexed সংগ্রহে খুঁজুন। পাইলটে কেবল প্রকাশ্য সরকারি প্রকাশনা থাকবে।" },
      { title: "নিজের ভাষায় প্রশ্ন করুন", detail: "বাংলা বা ইংরেজিতে প্রশ্ন লিখে উত্তরের ভাষা বাছুন। Document filter অনুসন্ধানকে নির্বাচিত নথির মধ্যে রাখে।" },
      { title: "প্রমাণ দেখুন", detail: "উত্তরের পাশে মূল উদ্ধৃতি ও পৃষ্ঠা নম্বর পড়ুন। Trace-এ retrieval ও উত্তরের সময় দেখুন। অসমর্থিত উত্তর এবং সেবা বন্ধ থাকার status আলাদা।" },
      { title: "মূল পৃষ্ঠা মিলিয়ে নিন", detail: "Citation থেকে সংরক্ষিত PDF খুলে ভাষা নিজে মিলিয়ে দেখুন। Viewer সংরক্ষিত নথিকে indexed hash-এর সঙ্গে যাচাই করে। সিদ্ধান্ত কর্মকর্তার কাছেই থাকে।" },
    ],
    exampleLabel: "নমুনা প্রশ্ন · ইন্টার্নশিপ নীতিমালা, ২০২৩", question: "ইন্টার্নশিপ নীতিমালার আওতায় প্রার্থীর আবেদনের ন্যূনতম শিক্ষাগত যোগ্যতা কী?",
    exampleNote: "উৎসটি আগে index করতে হবে। এই উদাহরণে যোগ্যতার কোনো শর্ত বা বানানো উত্তর দেওয়া হচ্ছে না।", action: "প্রশ্নোত্তর ওয়ার্কস্পেস খুলুন",
  },
  architecture: {
    label: "০৪ / প্রযুক্তির ভেতরে", title: "দুটি পাইপলাইন। একই প্রমাণের ধারাবাহিকতা।", intro: "কর্মপ্রবাহ দেখুন এবং কোনো অংশ বেছে বাস্তবায়নের বিস্তারিত জানুন। উৎস প্রস্তুতি ও প্রশ্নের উত্তর দেওয়া আলাদা থাকে।",
    modes: { question: "প্রশ্নের উত্তর", sources: "উৎস প্রস্তুতি" }, detailLabel: "নির্বাচিত অংশের বিবরণ",
    flows: {
      question: [
        { id: "web", title: "কর্মকর্তার ওয়ার্কস্পেস", technology: "Next.js · React · TypeScript", detail: "দ্বিভাষিক Next.js ওয়ার্কস্পেস same-origin API proxy দিয়ে প্রশ্ন ও optional document filter FastAPI-তে পাঠায়। প্রমাণ, trace timing ও source viewer এই interface-এ ফেরে।" },
        { id: "graph", title: "Gateway ও কর্মপ্রবাহ", technology: "FastAPI · LangGraph", detail: "FastAPI request যাচাই করে। LangGraph-এর সীমিত দুটি ধাপ: retrieve_via_mcp এবং answer_with_citations। এটি স্বয়ংক্রিয় multi-agent planning বা আইনি রায় দেওয়ার engine নয়।" },
        { id: "mcp", title: "MCP টুল সীমানা", technology: "Official MCP SDK · Streamable HTTP", detail: "সত্যিকারের MCP client/server round trip দিয়ে search_laws ও source tool চলে। প্রশ্নোত্তর MCP এড়িয়ে সরাসরি file বা database থেকে তথ্য আনে না।" },
        { id: "search", title: "Hybrid retrieval", technology: "PostgreSQL · pgvector · BGE-M3 · RRF", detail: "PostgreSQL full-text ও optional BGE-M3 vector keyword/dense ranking তৈরি করে। RRF ranking দুটো মেলায়। ছোট development corpus-এর জন্য SQLite fallback আছে। Reranker helper থাকলেও সক্রিয় Q&A graph সেটি ডাকে না।" },
        { id: "generation", title: "উত্তর ও যাচাই", technology: "Ollama · Qwen2.5 · Citation validation", detail: "উদ্ধৃত অংশ LangGraph-এ ফেরে। Local Qwen2.5, Ollama দিয়ে structured output তৈরি করে। Citation ID, quote matching ও number/claim heuristic যাচাই হয়। খালি retrieval-এ generation চলে না। not_found, invalid_citations ও model_unavailable আলাদা ফল।" },
        { id: "review", title: "কর্মকর্তার যাচাই", technology: "উদ্ধৃতি · মূল PDF · Trace", detail: "PDF দেওয়ার আগে API সংরক্ষিত path ও SHA-256 indexed metadata-এর সঙ্গে মেলায়। কর্মকর্তা উদ্ধৃতি ও মূল পৃষ্ঠা মিলিয়ে দেখেন। Citation integrity একাই অর্থগত বা আইনি শুদ্ধতা প্রমাণ করে না।" },
      ],
      sources: [
        { id: "discover", title: "সরকারি উৎস খোঁজা", technology: "MoPA · মন্ত্রিপরিষদ বিভাগ", detail: "সমর্থিত adapter সরকারি website-এ সীমিত অনুসন্ধান করে publisher page ও linked PDF-এর provenance রাখে। আরও source adapter ও amendment handling ভবিষ্যৎ কাজ।" },
        { id: "jobs", title: "পটভূমিতে সংগ্রহ", technology: "SQL queue · আলাদা worker", detail: "Opt-in acquisition request API ও MCP হয়ে durable SQL queue-তে যায়। আলাদা worker download, extraction ও retry সামলায়। Redis optional এবং এই queue রাখে না।" },
        { id: "extract", title: "Extraction বা OCR", technology: "PyMuPDF · Tesseract ben/eng", detail: "Native extraction বা local বাংলা/ইংরেজি OCR পৃষ্ঠা নম্বর অক্ষুণ্ণ রাখে। Quality warning, raw text ও artifact দিয়ে glyph, পড়ার ক্রম ও table পর্যালোচনা করা যায়।" },
        { id: "approve", title: "মানুষের উৎস পর্যালোচনা", technology: "Source register · Pinned artifact", detail: "Reviewer মূল PDF, provenance, extracted text, hash ও page coverage যাচাই করেন। Download বা OCR শেষ হওয়া নিজে source approval বা indexing করে না।" },
        { id: "index", title: "Chunk ও index", technology: "Page-local chunk · Optional embedding", detail: "Explicit ingestion প্রায় ১,৬০০ অক্ষরের page-local chunk ও ২০০ অক্ষরের overlap তৈরি করে। Provenance এবং optional ১,০২৪-dimensional BGE-M3 embedding থাকে। পুনরায় ingestion withdrawn/de-approved record মেলায়।" },
        { id: "corpus", title: "Corpus readiness যাচাই", technology: "Corpus status · Version-pinned evaluation", detail: "Readiness ও demo check artifact/index মিল পরীক্ষা করে। Evaluation corpus ও model version pin করে। Database count বা approved register row একাই পাঠযোগ্য, reviewed evidence প্রমাণ নয়।" },
      ],
    },
    notes: ["Provisioning-এর পর indexed local নথিতে Q&A offline চলতে পারে। নতুন উৎস সংগ্রহ, dependency ও model download-এ network লাগে।", "API, MCP, ingestion ও worker-কে একই নির্ধারিত database ও source-data directory ব্যবহার করতে হবে। Schema পরিবর্তন Alembic সামলায়।"],
  },
  design: {
    label: "সিস্টেম ডিজাইন", title: "সেবার সীমানা, ডেটা ও deployment।",
    intro: "বর্তমান implementation-এ web interface, API workflow, MCP tools ও source preparation আলাদা। একই published image থেকে ভিন্ন startup command দিয়ে একাধিক container চালানো যায়।",
    principles: [
      { title: "উৎস দিন, নইলে বিরত থাকুন", detail: "উত্তর তৈরির আগে page-level evidence উদ্ধার করা হয়। Citation check-এ উত্তীর্ণ না হলে উত্তর প্রত্যাখ্যাত হয়; কর্মকর্তা মূল উৎস দেখে সিদ্ধান্ত নেন।" },
      { title: "উৎস প্রস্তুতি আলাদা রাখুন", detail: "Collection, OCR ও মানুষের অনুমোদনের পর আলাদাভাবে ingestion করা হয়। কোনো document download হলেই সেটি উত্তরের অনুমোদিত উৎস হয় না।" },
      { title: "একই contract, আলাদা process", detail: "API, MCP ও ingestion একই Python settings ও database models ব্যবহার করে। Official SDK দিয়ে আলাদা MCP server-এ যোগাযোগ হয়; schema পরিবর্তন করে Alembic।" },
    ],
    servicesTitle: "চলমান সিস্টেমের অংশ", columns: { service: "সেবা", runtime: "Image / runtime", responsibility: "দায়িত্ব" },
    services: [
      { name: "Web", runtime: "govcopilot-web · Next.js", responsibility: "দ্বিভাষিক interface, same-origin API proxy, citations ও source viewer।" },
      { name: "API", runtime: "govcopilot-api · FastAPI / LangGraph", responsibility: "Request validation, নির্ধারিত Q&A workflow, local model call ও উত্তর যাচাই।" },
      { name: "MCP server", runtime: "govcopilot-api · services.mcp_server.server", responsibility: "আলাদা container-এ retrieval, source metadata, PII preview ও audit tools।" },
      { name: "Migrations", runtime: "govcopilot-api · Alembic", responsibility: "Application service চালুর আগে একবার database schema upgrade।" },
      { name: "Worker / OCR tools", runtime: "govcopilot-ocr · Python / Tesseract", responsibility: "ঐচ্ছিক SQL acquisition jobs, PDF extraction ও বাংলা/ইংরেজি OCR।" },
      { name: "PostgreSQL + pgvector", runtime: "Upstream pgvector image", responsibility: "Document metadata, page chunks, optional vectors, acquisition jobs ও audit events।" },
      { name: "Ollama", runtime: "Upstream Ollama image", responsibility: "Local Qwen2.5 generation ও optional BGE-M3 embeddings।" },
      { name: "Redis", runtime: "Upstream Redis image · ঐচ্ছিক", responsibility: "ঐচ্ছিক connectivity diagnostic; acquisition queue SQL-এ থাকে।" },
    ],
    deployment: "Docker Compose তিনটি GovCopilot image ও upstream infrastructure image দিয়ে আলাদা service চালায়। API/MCP একই নির্ধারিত database ও source snapshots ব্যবহার করে। PDF এবং আলাদা audit anchor-এর persistent storage দরকার। যৌথ ব্যবহারের জন্য প্রবেশাধিকার নীতি ও অনুমোদিত হোস্ট নির্ধারণ করতে হবে।",
  },
  evidence: {
    label: "০৫ / আস্থা ও প্রমাণ", title: "পরিমাপ করা ফল, সীমাবদ্ধতাসহ।", intro: "Evidence integrity, উত্তরের অর্থগত শুদ্ধতা এবং deployment readiness আলাদা বিষয়। প্রতিটির আলাদা পর্যালোচনা দরকার।",
    safeguards: [
      { title: "উৎসের অখণ্ডতা", detail: "পৃষ্ঠা provenance, pinned hash ও saved-PDF check উত্তরকে নথির নির্দিষ্ট snapshot-এর সঙ্গে যুক্ত করে।" },
      { title: "স্পষ্ট বিরতি", detail: "প্রমাণ না থাকা ও প্রত্যাখ্যাত উত্তরের স্পষ্ট ফল আছে। Model unavailable এবং তথ্য না পাওয়া আলাদা।" },
      { title: "মানুষের জবাবদিহি", detail: "সিদ্ধান্তের আগে কর্মকর্তা মূল পৃষ্ঠা দেখেন। স্বয়ংক্রিয় quote check domain review-এর বিকল্প নয়।" },
    ],
    baseline: "রেকর্ড করা development baseline · ৬ নভেম্বর ২০২৬", scope: "৬টি উৎস · ৮৪ পৃষ্ঠা · ৩০টি বাংলা প্রশ্ন · Qwen2.5:3b + BGE-M3",
    metrics: [{ value: "১৯/২০", label: "প্রত্যাশিত পৃষ্ঠা প্রথম ৫ ফলে পাওয়া গেছে" }, { value: "১০/১০", label: "উত্তরহীন প্রশ্নে সঠিকভাবে বিরত থেকেছে" }],
    outcomeLabel: "২০টি উত্তরযোগ্য প্রশ্নের ফল", countLabel: "সংখ্যা", outcomes: [{ label: "Grounded", value: 8 }, { label: "Not found", value: 7 }, { label: "Invalid citations", value: 4 }, { label: "Model unavailable", value: 1 }],
    caveat: "আলাদা Mac/SQLite runtime ও remote RTX 5090-এ একবারের রেকর্ড করা run। Golden label, corpus review ও মানুষের claim-correctness যাচাই বাকি। Grounded একটি validation status, accuracy score নয়। এগুলো live service metric নয়।",
    reference: "উৎস: docs/eval-report.md। স্বাধীনভাবে যাচাই করা answer accuracy বা সময় সাশ্রয়ের দাবি করা হচ্ছে না।",
  },
  runtime: { label: "০৬ / লাইভ পরিবেশ", title: "এই মুহূর্তে সেবাগুলোর অবস্থা।", intro: "বর্তমান API health response থেকে এই তথ্য আসে। এই পরিবেশে availability জানতে refresh করুন।", note: "সেবা না চললে সেটিই দেখানো হয়। Ready status corpus approval, ভালো উত্তর বা production readiness প্রমাণ করে না। Redis optional।" },
  business: {
    label: "০৭ / ব্যবসার ধারণা", title: "লোকাল সফটওয়্যার। প্রাতিষ্ঠানিক সহায়তা।", intro: "Open-source ভিত্তির ওপর একটি প্রস্তাবিত service model, শুরুতে দপ্তরের ছোট ও পর্যালোচনাযোগ্য কাজ।", hypothesis: "ব্যবসার প্রস্তাব · বাণিজ্যিকভাবে যাচাই হয়নি",
    customerTitle: "সম্ভাব্য প্রথম গ্রাহক", customer: "যেসব সরকারি দপ্তর ও প্রশিক্ষণ প্রতিষ্ঠানে নিয়মিত নীতিমালার প্রশ্ন আসে। শুরু একটি বাংলাদেশি দপ্তর দিয়ে। বিস্তৃত প্রাতিষ্ঠানিক গ্রহণযোগ্যতা ভবিষ্যতের ধারণা।",
    revenueTitle: "প্রস্তাবিত paid service", offerings: [
      { title: "Deployment ও corpus প্রস্তুতি", detail: "Local infrastructure চালু করা এবং source/edition record-সহ reviewed নথির সংগ্রহ তৈরি।" },
      { title: "প্রশিক্ষণ ও onboarding", detail: "উপযোগী প্রশ্ন, citation দেখা এবং মূল পৃষ্ঠা যাচাইয়ের জন্য কর্মকর্তাদের প্রশিক্ষণ।" },
      { title: "বার্ষিক সহায়তা", detail: "Deployment রক্ষণাবেক্ষণ, corpus update review-এ সহায়তা এবং model পরিবর্তনের মূল্যায়ন।" },
    ],
    costTitle: "যে ব্যয় সামলাতে হবে", costs: "Local hardware, maintenance, document review, model evaluation ও support। Local AI-এর জন্য paid model API বাধ্যতামূলক নয়, তবে পরিচালনার ব্যয় শূন্য নয়।",
    pilotTitle: "পাইলটে যা মাপা হবে", kpis: ["প্রশ্ন থেকে মূল উৎস যাচাই সম্পন্ন করা", "মানুষের review-এ বক্তব্যের শুদ্ধতা", "খোঁজার সময় ও উত্তরের latency", "কর্মকর্তার মতামত ও পুনরায় ব্যবহার"],
    caveat: "মূল্য, procurement route, willingness to pay, আয় ও adoption যাচাই হয়নি। বাজারের আকার বা সাশ্রয়ের কোনো সংখ্যা ধরে নেওয়া হয়নি।",
  },
  roadmap: {
    label: "০৮ / পরের কাজ", title: "বড় পরিসরের আগে বাস্তব পাইলট।", intro: "ক্রমটি বর্তমান প্রকল্প অগ্রাধিকারের ভিত্তিতে। এগুলো milestone, প্রতিশ্রুত delivery date নয়।",
    stages: [
      { title: "PolicyLens পাইলট যাচাই", status: "বর্তমান অগ্রাধিকার", detail: "নির্ধারিত corpus/runtime পুনরুদ্ধার ও যাচাই, pinned evaluation, স্বাধীন claim review এবং অন্তত দুজন সংশ্লিষ্ট কর্মকর্তার task session।" },
      { title: "দপ্তরে যৌথ ব্যবহারের প্রস্তুতি", status: "পরিকল্পিত", detail: "নথির অনুমতি পরীক্ষা, উৎসসহ সারাংশ, HTTPS, monitoring ও backup/restore check। শক্তিশালী answer model তুলনা এবং clause-aware retrieval মূল্যায়ন।" },
      { title: "আরও নীতিমালা কর্মপ্রবাহ", status: "ভবিষ্যৎ পরিধি", detail: "PolicyDiff, durable ActionDesk review/approval, আরও official source adapter এবং নিরাপদ PDF redaction-সহ পূর্ণ RTI মূল্যায়ন।" },
    ],
  },
  team: { label: "GovCopilot নির্মাতা দল", caption: "বাম থেকে ডানে", portfolio: "পোর্টফোলিও" },
  resources: {
    label: "১০ / প্রয়োজনীয় তথ্য", title: "প্রশ্ন, সেটআপ ও তথ্যসূত্র।", intro: "Local model বা backend বন্ধ থাকলেও এই পরিচিতি পড়া যায়।",
    operatorTitle: "Local operator-এর সংক্ষিপ্ত নির্দেশনা", operatorIntro: "Repository dependency স্থাপন, model/service provisioning এবং environment configuration-এর পর app চালু করুন। অনুমোদিত উৎস আলাদাভাবে review ও ingest করুন। পূর্ণ setup README.md-তে আছে।",
    commandLabel: "Development app চালু", checksLabel: "Read-only readiness check", copy: "কপি", copied: "কপি হয়েছে", copyFailed: "কপি করা যাচ্ছে না। Command-এর লেখা বেছে কপি করুন।", referencesTitle: "Repository-তে তথ্যসূত্র", apiReference: "ডেভেলপার API reference (Swagger)",
    faqs: [
      { question: "AI কি আইনগত অনুমতির সিদ্ধান্ত দেয়?", answer: "না। GovCopilot উৎসের তথ্য খোঁজে ও ব্যাখ্যা করে। এটি আইনি রায় বা সিদ্ধান্তের অনুমোদন দেয় না। কর্মকর্তাকে মূল পৃষ্ঠা মিলিয়ে নিজের বিবেচনা প্রয়োগ করতে হবে।" },
      { question: "সমর্থিত উত্তর না থাকলে কী হয়?", answer: "অসমর্থিত উত্তর না দেখিয়ে স্পষ্ট status আসে। Retrieval-এ প্রমাণ না থাকলে generation হয় না। Citation failure ও model/service failure তথ্য না পাওয়ার ফল থেকে আলাদা থাকে।" },
      { question: "ইন্টারনেট ছাড়া কি কাজ করে?", answer: "Dependency, model ও document provisioning-এর পর indexed local corpus-এর Q&A offline চলতে পারে। প্রাথমিক setup এবং নতুন উৎস খোঁজা/ডাউনলোডে network লাগে।" },
      { question: "Production বা ব্যক্তিগত record-এর জন্য প্রস্তুত?", answer: "Production readiness প্রতিষ্ঠিত হয়নি। নথির অনুমতি কার্যকর করতে AUTH_MODE=required দরকার। পরিচালনাগত যাচাই বাকি। প্রথম পাইলটে প্রকাশ্য সরকারি নথি থাকবে। PII masking একটি development preview, নিরাপদ document redaction নয়।" },
      { question: "কোন ফিচার এখনো পরিকল্পনায়?", answer: "উৎসসহ সারাংশ, PolicyDiff, ActionDesk approval, পূর্ণ RTI case management এবং secure PDF redaction পরিকল্পিত। API-তে ইতিমধ্যে পৃথক ধারার ব্যাখ্যা তৈরি ও পর্যালোচনা করা যায়।" },
    ],
  },
  closing: { title: "পরের প্রমাণ: কর্মকর্তা নিজে কাজটি শেষ করবেন।", body: "একটি সহযোগী দপ্তর, দুজন কর্মকর্তা এবং reviewed নথির সংগ্রহ। তাঁরা প্রশ্ন করে মূল উৎস যাচাই করতে পারছেন কি না, সেটি মাপা হবে।", action: "PolicyLens দেখুন", back: "শুরুতে ফিরুন" },
};

export const docsContent: Record<Locale, DocsContent> = { en, bn };
