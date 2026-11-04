export type Locale = "bn" | "en";
export const defaultLocale: Locale = "bn";
export const localeCookie = "govcopilot-locale";

export function isLocale(value: unknown): value is Locale { return value === "bn" || value === "en"; }

const bengaliDigits = new Intl.NumberFormat("bn-BD", { useGrouping: false });
export function formatNumber(locale: Locale, value: number) { return locale === "bn" ? bengaliDigits.format(value) : String(value); }

type Notice = { label: string; detail: string };

const en = {
  layout: {
    language: "Interface language", footerTitle: "Evidence first. Human approved.",
    footerLine1: "Independent development prototype.", footerLine2: "Not an official government service.",
    workspace: "WORKSPACE", environment: "Local development", apiDocs: "API docs",
  },
  nav: { label: "Main navigation", dashboard: "Overview", ask: "Ask the Law", sources: "Source collection", rti: "RTI workspace", simplify: "Simplify", audit: "Audit trail", admin: "Configuration" },
  dashboard: {
    eyebrow: "Your evidence workspace", title: "Clarity for public service.",
    intro: "Find the source, understand the context, and keep people in control. Your local GovCopilot development environment starts here.",
    heroEyebrow: "Ask the Law", heroTitle: ["A useful answer begins", "with a verifiable source."],
    heroText: "Search your approved document collection in Bangla or English. See the exact passages behind every answer.",
    heroAction: "Open the workspace", workflowTitle: "Built around your workflow",
    cards: {
      ask: { title: "Cited legal Q&A", text: "MCP-backed search and local model answers with exact source excerpts.", status: "Baseline available" },
      rti: { title: "RTI workspace", text: "Try the PII redaction preview. Request processing and officer review come next.", status: "Preview" },
      simplify: { title: "Plain-language summaries", text: "A dedicated route for source-grounded Bangla and English summaries.", status: "Planned" },
    },
  },
  status: {
    label: "Service status", title: "Your local services", refresh: "Refresh", unreachable: "Cannot reach the API.",
    startBackend: ["Start the backend with ", "."],
    names: { database: "database", mcp: "MCP server", ollama: "ollama", redis: "Redis · optional" },
    states: { ready: "ready", unavailable: "unavailable", missing_models: "missing models" } as Record<string, string>,
    checking: "Checking…", offline: "Unreachable", waiting: "Waiting for the API.",
    corpus: (documents: string, chunks: string, retrieval: string) => `${documents} documents · ${chunks} passages · ${retrieval}`,
    pull: (models: string) => `Pull: ${models}`,
  },
  ask: {
    eyebrow: "Evidence-grounded assistance", title: "Ask the Law",
    intro: "Bangla or English. Every answer starts with retrieval through MCP. Review the original document before using an answer.",
    documentLabel: "Which document should be searched?", allDocuments: "All indexed documents",
    refreshDocuments: "Refresh the document list", documentsLoading: "Loading the document list…",
    documentsFailed: "Could not load the document list.", documentsRetry: "Start the services and refresh the list.",
    noDocuments: "No documents are indexed yet. Cited Q&A becomes available once verified documents are added.",
    question: "What would you like to understand?", placeholder: "Ask a question about your indexed documents…",
    answerLanguage: "Answer language", submit: "Ask with sources", pending: "Finding evidence…", failed: "Request failed.",
    statuses: {
      grounded: { label: "Quotes verified", detail: "Every quote below appears word for word in its source passage. This checks the quotes, not the legal conclusion; read the source before acting." },
      not_found: { label: "Not found in the sources", detail: "No relevant passage was found in the indexed documents, so no answer was generated." },
      model_unavailable: { label: "Answer model unavailable", detail: "The local model could not be reached. Read the retrieved passages directly." },
      invalid_citations: { label: "Answer withheld", detail: "The generated quotes did not match the sources, so the answer is not shown. Review the retrieved passages." },
    } as Record<string, Notice>,
    sources: "Sources and quotes", page: (page: string) => `Page ${page}`, showInSource: "Show in source",
    notFoundHint: "Try rewording the question or choosing another document. This result covers only the indexed documents, not every government publication.",
    traceTitle: "How this answer was produced",
    traceSteps: { retrieve_via_mcp: "Document search", answer_with_citations: "Answer and quote check" } as Record<string, string>,
    seconds: (value: string) => `${value} s`, passages: (count: string) => `${count} passages`, quotes: (count: string) => `${count} quotes`,
    matches: "Matches the source word for word", requestId: "Request ID", evidenceTitle: "Source evidence",
    emptyTitle: "Your source passages will appear here.",
    emptyText: "Start by ingesting verified documents. An empty collection returns an honest “not found”.",
    cited: (numbers: string) => `Cited ${numbers}`, viewPage: "View the original page",
  },
  rti: {
    eyebrow: "Human review at every step", title: "RTI workspace",
    intro: "Request intake, statutory deadlines, letter drafting, and officer approvals are planned. The MCP redaction preview is available below.",
  },
  redaction: {
    title: "PII redaction preview",
    intro: "Use synthetic text only. Preview masks email, BD mobile numbers, and NID candidates; names and addresses are not detected.",
    label: "Synthetic request text", submit: "Preview redaction", pending: "Redacting…", failed: "Preview failed.",
  },
  simplify: {
    eyebrow: "সহজ ভাষা", title: "Make the language simpler.", panelTitle: "Ready for implementation",
    text: "This route is set up for source-grounded Bangla and English summaries, citizen checklists, and citation highlights. The summarization workflow is not implemented yet.",
  },
  audit: { eyebrow: "Traceable by design", title: "Audit trail", intro: "Verify the tool execution chain stored in your local database." },
  auditCheck: {
    title: "Check the local audit chain",
    intro: "Search and PII tools record metadata in a persisted hash chain. Raw request text is excluded. This development chain is not externally anchored and does not provide production audit guarantees.",
    verify: "Verify chain", pending: "Verifying…", failed: "Verification failed.",
    valid: "Chain verified", invalid: "Chain mismatch detected", checked: (count: string) => `${count} events checked`,
  },
  admin: {
    eyebrow: "Development configuration", title: "Keep the workspace running.",
    intro: "Configuration is managed in the root .env file. Authentication and administrator permissions are not implemented yet.",
    connectTitle: "Connect your document collection",
    steps: [
      ["Add approved public PDFs to ", "data/raw/", "."],
      ["Record source URLs, SHA-256, title, and a verified status in ", "data/source_register.csv", "."],
      ["Run ", "npm run ingest", " to extract and index page-level passages."],
      ["Pull the local models and enable embeddings when you are ready for hybrid search."],
    ],
  },
  login: {
    eyebrow: "Local development", title: "Authentication comes next.",
    text: "This baseline runs on localhost without user accounts. JWT login, role-based access, and officer approval permissions have not been implemented.",
    action: "Open development workspace",
  },
  notFound: { title: "Page not found", back: "Return to the workspace" },
};

export type Messages = typeof en;

const bn: Messages = {
  layout: {
    language: "ইন্টারফেসের ভাষা", footerTitle: "আগে প্রমাণ, সিদ্ধান্ত মানুষের।",
    footerLine1: "স্বতন্ত্র ডেভেলপমেন্ট প্রোটোটাইপ।", footerLine2: "এটি কোনো অফিসিয়াল সরকারি সেবা নয়।",
    workspace: "কর্মক্ষেত্র", environment: "লোকাল ডেভেলপমেন্ট", apiDocs: "API ডক",
  },
  nav: { label: "প্রধান মেনু", dashboard: "ড্যাশবোর্ড", ask: "আইন জিজ্ঞাসা", sources: "উৎস সংগ্রহ", rti: "তথ্য অধিকার (RTI)", simplify: "সহজ ভাষা", audit: "অডিট ট্রেইল", admin: "কনফিগারেশন" },
  dashboard: {
    eyebrow: "আপনার প্রমাণভিত্তিক কর্মক্ষেত্র", title: "জনসেবায় স্পষ্টতা।",
    intro: "উৎস খুঁজুন, প্রেক্ষাপট বুঝুন, সিদ্ধান্ত রাখুন মানুষের হাতে। আপনার লোকাল GovCopilot ডেভেলপমেন্ট পরিবেশ এখান থেকেই শুরু।",
    heroEyebrow: "আইন জিজ্ঞাসা", heroTitle: ["কাজের উত্তরের শুরু", "যাচাইযোগ্য উৎস থেকে।"],
    heroText: "অনুমোদিত ডকুমেন্ট সংগ্রহে বাংলা বা ইংরেজিতে খুঁজুন। প্রতিটি উত্তরের পেছনের হুবহু অংশগুলো দেখুন।",
    heroAction: "কর্মক্ষেত্র খুলুন", workflowTitle: "আপনার কাজের ধারা ঘিরে তৈরি",
    cards: {
      ask: { title: "উদ্ধৃতিসহ আইনি প্রশ্নোত্তর", text: "MCP-ভিত্তিক সার্চ আর লোকাল মডেলের উত্তর, সাথে উৎসের হুবহু অংশ।", status: "মূল সংস্করণ চালু" },
      rti: { title: "তথ্য অধিকার (RTI) কর্মক্ষেত্র", text: "PII আড়াল করার প্রিভিউ চালিয়ে দেখুন। আবেদন প্রক্রিয়াকরণ আর কর্মকর্তার পর্যালোচনা পরের ধাপে আসছে।", status: "প্রিভিউ" },
      simplify: { title: "সহজ ভাষায় সারাংশ", text: "উৎসভিত্তিক বাংলা ও ইংরেজি সারাংশের জন্য আলাদা পেজ।", status: "পরিকল্পিত" },
    },
  },
  status: {
    label: "সার্ভিসের অবস্থা", title: "আপনার লোকাল সার্ভিস", refresh: "রিফ্রেশ", unreachable: "API-তে সংযোগ পাওয়া যাচ্ছে না।",
    startBackend: ["ব্যাকএন্ড চালু করতে চালান ", "।"],
    names: { database: "ডেটাবেস", mcp: "MCP সার্ভার", ollama: "Ollama", redis: "Redis · ঐচ্ছিক" },
    states: { ready: "চালু", unavailable: "পাওয়া যাচ্ছে না", missing_models: "মডেল নামানো বাকি" },
    checking: "যাচাই হচ্ছে…", offline: "সংযোগ নেই", waiting: "API-র অপেক্ষায়।",
    corpus: (documents, chunks, retrieval) => `${documents}টি ডকুমেন্ট · ${chunks}টি অংশ · ${retrieval}`,
    pull: (models) => `নামাতে হবে: ${models}`,
  },
  ask: {
    eyebrow: "প্রমাণভিত্তিক সহায়তা", title: "আইন জিজ্ঞাসা",
    intro: "বাংলা বা ইংরেজিতে প্রশ্ন করুন। প্রতিটি উত্তর শুরু হয় MCP দিয়ে উৎস খোঁজার মাধ্যমে। উত্তর ব্যবহারের আগে মূল ডকুমেন্ট দেখে নিন।",
    documentLabel: "কোন ডকুমেন্টে খুঁজবেন?", allDocuments: "সব ইনডেক্স করা ডকুমেন্ট",
    refreshDocuments: "ডকুমেন্টের তালিকা রিফ্রেশ করুন", documentsLoading: "ডকুমেন্টের তালিকা আনা হচ্ছে…",
    documentsFailed: "ডকুমেন্টের তালিকা পাওয়া যায়নি।", documentsRetry: "সার্ভিস চালু করে তালিকা রিফ্রেশ করুন।",
    noDocuments: "এখনো কোনো ডকুমেন্ট ইনডেক্স করা হয়নি। যাচাই করা ডকুমেন্ট যোগ হলে উৎসসহ প্রশ্নোত্তর ব্যবহার করা যাবে।",
    question: "আপনি কী জানতে চান?", placeholder: "ইনডেক্স করা ডকুমেন্ট নিয়ে প্রশ্ন লিখুন…",
    answerLanguage: "উত্তরের ভাষা", submit: "উৎসসহ জিজ্ঞেস করুন", pending: "প্রমাণ খোঁজা হচ্ছে…", failed: "অনুরোধ ব্যর্থ হয়েছে।",
    statuses: {
      grounded: { label: "উদ্ধৃতি যাচাই করা হয়েছে", detail: "নিচের প্রতিটি উদ্ধৃতি উৎসের অংশে হুবহু পাওয়া গেছে। এতে উদ্ধৃতি যাচাই হয়, আইনি সিদ্ধান্ত নয়; কাজে লাগানোর আগে মূল উৎস পড়ে নিন।" },
      not_found: { label: "উৎসে পাওয়া যায়নি", detail: "ইনডেক্স করা ডকুমেন্টে প্রাসঙ্গিক কোনো অংশ পাওয়া যায়নি, তাই কোনো উত্তর তৈরি করা হয়নি।" },
      model_unavailable: { label: "উত্তর দেওয়ার মডেল চালু নেই", detail: "লোকাল মডেলের সাথে সংযোগ হয়নি। খুঁজে পাওয়া অংশগুলো সরাসরি পড়ে নিন।" },
      invalid_citations: { label: "উত্তর আটকে রাখা হয়েছে", detail: "তৈরি হওয়া উদ্ধৃতি উৎসের সাথে মেলেনি, তাই উত্তরটি দেখানো হচ্ছে না। খুঁজে পাওয়া অংশগুলো দেখে নিন।" },
    },
    sources: "উৎস ও উদ্ধৃতি", page: (page) => `পৃষ্ঠা ${page}`, showInSource: "উৎসে দেখুন",
    notFoundHint: "প্রশ্নের শব্দ বদলে বা অন্য ডকুমেন্ট বেছে আবার খুঁজতে পারেন। এই ফল শুধু ইনডেক্স করা ডকুমেন্টের, সব সরকারি প্রকাশনার নয়।",
    traceTitle: "উত্তরটি কীভাবে পাওয়া গেল",
    traceSteps: { retrieve_via_mcp: "ডকুমেন্টে অনুসন্ধান", answer_with_citations: "উত্তর ও উদ্ধৃতি যাচাই" },
    seconds: (value) => `${value} সেকেন্ড`, passages: (count) => `${count}টি অংশ`, quotes: (count) => `${count}টি উদ্ধৃতি`,
    matches: "উৎসের সাথে হুবহু মিলেছে", requestId: "অনুরোধ আইডি", evidenceTitle: "উৎসের প্রমাণ",
    emptyTitle: "উৎসের অংশগুলো এখানে দেখাবে।",
    emptyText: "শুরুতে যাচাই করা ডকুমেন্ট ইনডেক্স করুন। সংগ্রহ খালি থাকলে সিস্টেম সৎভাবে “পাওয়া যায়নি” বলবে।",
    cited: (numbers) => `উদ্ধৃতি ${numbers}`, viewPage: "মূল পৃষ্ঠা দেখুন",
  },
  rti: {
    eyebrow: "প্রতিটি ধাপে মানুষের পর্যালোচনা", title: "তথ্য অধিকার (RTI) কর্মক্ষেত্র",
    intro: "আবেদন গ্রহণ, আইনি সময়সীমা, চিঠির খসড়া আর কর্মকর্তার অনুমোদন পরিকল্পনায় আছে। নিচে MCP দিয়ে তথ্য আড়াল করার প্রিভিউ চালু আছে।",
  },
  redaction: {
    title: "ব্যক্তিগত তথ্য (PII) আড়াল করার প্রিভিউ",
    intro: "শুধু বানানো (synthetic) টেক্সট ব্যবহার করুন। প্রিভিউ ইমেইল, বাংলাদেশি মোবাইল নম্বর আর সম্ভাব্য NID আড়াল করে; নাম ও ঠিকানা শনাক্ত করে না।",
    label: "বানানো আবেদনের টেক্সট", submit: "আড়াল করে দেখুন", pending: "আড়াল করা হচ্ছে…", failed: "প্রিভিউ ব্যর্থ হয়েছে।",
  },
  simplify: {
    eyebrow: "সহজ ভাষা", title: "ভাষা সহজ করুন।", panelTitle: "বাস্তবায়নের জন্য প্রস্তুত",
    text: "এই পেজটি উৎসভিত্তিক বাংলা ও ইংরেজি সারাংশ, নাগরিকের চেকলিস্ট আর উদ্ধৃতি হাইলাইটের জন্য সাজানো আছে। সারাংশ তৈরির কাজ এখনো বাস্তবায়িত হয়নি।",
  },
  audit: { eyebrow: "প্রতিটি ধাপ অনুসরণযোগ্য", title: "অডিট ট্রেইল", intro: "লোকাল ডেটাবেসে সংরক্ষিত tool চালানোর চেইন যাচাই করুন।" },
  auditCheck: {
    title: "লোকাল অডিট চেইন যাচাই করুন",
    intro: "সার্চ আর PII tool-গুলো একটি সংরক্ষিত hash chain-এ metadata লিখে রাখে। অনুরোধের মূল টেক্সট রাখা হয় না। এই ডেভেলপমেন্ট চেইন বাইরের কোনো নির্ভরযোগ্য উৎসের সাথে যুক্ত নয়, তাই প্রোডাকশন অডিটের নিশ্চয়তা দেয় না।",
    verify: "চেইন যাচাই করুন", pending: "যাচাই হচ্ছে…", failed: "যাচাই ব্যর্থ হয়েছে।",
    valid: "চেইন ঠিক আছে", invalid: "চেইনে অমিল পাওয়া গেছে", checked: (count) => `${count}টি ইভেন্ট যাচাই হয়েছে`,
  },
  admin: {
    eyebrow: "ডেভেলপমেন্ট কনফিগারেশন", title: "কর্মক্ষেত্র সচল রাখুন।",
    intro: "কনফিগারেশন রাখা হয় রুট ফোল্ডারের .env ফাইলে। লগইন আর অ্যাডমিন অনুমতি এখনো বাস্তবায়িত হয়নি।",
    connectTitle: "ডকুমেন্ট সংগ্রহ যুক্ত করুন",
    steps: [
      ["অনুমোদিত পাবলিক PDF ফাইল রাখুন ", "data/raw/", " ফোল্ডারে।"],
      ["উৎসের URL, SHA-256, শিরোনাম আর যাচাইয়ের অবস্থা লিখুন ", "data/source_register.csv", " ফাইলে।"],
      ["", "npm run ingest", " চালিয়ে পৃষ্ঠাভিত্তিক অংশগুলো বের করে ইনডেক্স করুন।"],
      ["hybrid search-এর জন্য প্রস্তুত হলে লোকাল মডেল নামিয়ে embedding চালু করুন।"],
    ],
  },
  login: {
    eyebrow: "লোকাল ডেভেলপমেন্ট", title: "লগইন ব্যবস্থা আসছে।",
    text: "এই সংস্করণ ইউজার অ্যাকাউন্ট ছাড়াই localhost-এ চলে। JWT লগইন, role-ভিত্তিক অ্যাক্সেস আর কর্মকর্তার অনুমোদনের অনুমতি এখনো বাস্তবায়িত হয়নি।",
    action: "ডেভেলপমেন্ট কর্মক্ষেত্র খুলুন",
  },
  notFound: { title: "পেজটি পাওয়া যায়নি", back: "কর্মক্ষেত্রে ফিরে যান" },
};

export const messages: Record<Locale, Messages> = { bn, en };
