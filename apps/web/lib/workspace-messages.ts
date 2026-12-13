const en = {
  common: { loading: "Loading…", refresh: "Refresh", retry: "Retry", cancel: "Cancel", save: "Save", busy: "Working…", unknown: "Not supplied", success: "Update confirmed by the server.", confirm: "Confirm this change?", time: "Time", actor: "Actor", empty: "No records found.", error: "The request failed.", back: "Back" },
  registry: {
    title: "Registered sources", intro: "Sources define permitted collection boundaries and provenance. Only source administrators may change them.",
    add: "Register a source", edit: "Edit source", id: "Source ID", publisher: "Publisher", host: "Host", method: "Collection method", relevance: "Relevance to MoPA", pages: "Entry paths (one per line)", attachments: "Attachment rules (host and path prefix, one pair per line)", types: "Document types (comma separated)",
    active: "Active", paused: "Paused", pause: "Pause", resume: "Resume", discovery: "Listing discovery", external_publisher: "External publisher download", operator_submitted: "Supplied document (no web collection)",
    updated: "Last registry update", noSources: "No registered sources. A source administrator must register one before collection.", noCollectable: "No active registered source supports this collection method.",
    rulesHint: "Attachment paths must start and end with /. Entry paths must belong to this host. The server validates all collection boundaries.",
    confirmPause: "Pause this source? Queued work will be refused at its next validation.", confirmResume: "Resume collection from this source?", confirmSave: "Save this source definition and its permitted collection boundaries?",
    supplied: "Supplied-document upload is currently an operator-shell procedure. This page does not upload or approve a document.", invalidRules: "Each attachment rule needs a host and a path prefix.",
  },
  versions: {
    documentTitle: "Document title", status: "Version status",
    verified: "PDF bytes match the selected SHA-256. This does not establish indexing, applicability or approval.", unpinned: "This related link has no pinned PDF version. The current accessible source is shown; it is not a historical-version guarantee.",
    title: "Document version review", pending: "Pending", published: "Published", superseded: "Superseded", rejected: "Rejected", queue: "Pending versions (oldest first, up to 500)",
    inspect: "Inspect versions", document: "Document ID", version: "PDF SHA-256", publisher: "Publisher", issuer: "Issuer", source: "Source", retrieved: "Retrieved", pages: "Pages", bytes: "Bytes", text: "Page text stored", noText: "No page text stored",
    origin: "Original URL", final: "Final URL", sourcePage: "Source page", suppliedBy: "Supplied by", suppliedAt: "Supplied on", permitted: "Permitted use", reviewer: "Reviewed by", reviewedAt: "Reviewed at",
    open: "Open this exact PDF", compare: "Other published or superseded edition", candidate: "Selected edition", publish: "Publish", reject: "Reject", confirmPublish: "Publish this pending version? The previous published version will be superseded. Publication does not index it for answers.", confirmReject: "Reject this pending version?", indexing: "Published does not mean searchable. Answer-index integration is a separate step owned by Sojib.",
    noPrevious: "No other published or superseded version was returned.", noHistoricalText: "This API exposes the exact PDF, not historical searchable page text. Current indexed text is not shown as this edition.", all: "All accessible editions", limit: "The queue returns at most 500 pending records; refresh after reviewing. This is not a complete paginated inventory.",
  },
  history: { title: "Operator event history", intro: "Identifiers only. An event is not proof of approval; integrity verification below is separate.", limit: "Events per page", next: "Older events", first: "Newest events", id: "Event ID", action: "Event type", subjects: "Identifiers", cursor: "Next cursor", empty: "No events on this page.", unavailable: "History could not be loaded. Retry this page.", },
  errors: { document_not_found: "The document was not found or is outside your access.", version_not_found: "This version was not found or is not available to your account.", source_not_found: "The registered source was not found.", not_pending: "This edition has already been reviewed. Refresh before another decision.", object_missing: "The stored PDF is unavailable. Contact the operator.", object_corrupt: "The stored PDF does not match its digest. Contact the operator.", object_invalid: "The stored object cannot be opened safely.", source_id_mismatch: "The source ID must match the request path." } as Record<string, string>,
};
type WorkspaceMessages = typeof en;
const bn: WorkspaceMessages = {
  common: { loading: "লোড হচ্ছে…", refresh: "রিফ্রেশ", retry: "আবার চেষ্টা করুন", cancel: "বাতিল", save: "সংরক্ষণ", busy: "কাজ চলছে…", unknown: "দেওয়া হয়নি", success: "সার্ভার পরিবর্তন নিশ্চিত করেছে।", confirm: "পরিবর্তন নিশ্চিত করবেন?", time: "সময়", actor: "কর্তা", empty: "কোনো তথ্য পাওয়া যায়নি।", error: "অনুরোধ ব্যর্থ হয়েছে।", back: "ফিরুন" },
  registry: {
    title: "নিবন্ধিত উৎস", intro: "উৎস সংগ্রহের অনুমোদিত সীমা ও তথ্যের উৎপত্তি নির্ধারণ করে। শুধু উৎস প্রশাসক পরিবর্তন করতে পারেন।",
    add: "উৎস নিবন্ধন", edit: "উৎস সম্পাদনা", id: "উৎস আইডি", publisher: "প্রকাশক", host: "হোস্ট", method: "সংগ্রহের পদ্ধতি", relevance: "জনপ্রশাসন মন্ত্রণালয়ের সঙ্গে প্রাসঙ্গিকতা", pages: "প্রবেশপথ (প্রতি লাইনে একটি)", attachments: "সংযুক্তির নিয়ম (প্রতি লাইনে হোস্ট ও পথের প্রিফিক্স)", types: "নথির ধরন (কমা দিয়ে আলাদা)",
    active: "সক্রিয়", paused: "স্থগিত", pause: "স্থগিত করুন", resume: "চালু করুন", discovery: "তালিকা থেকে অনুসন্ধান", external_publisher: "অন্য প্রকাশক থেকে ডাউনলোড", operator_submitted: "সরবরাহকৃত নথি (ওয়েব সংগ্রহ নয়)",
    updated: "রেজিস্ট্রির সর্বশেষ পরিবর্তন", noSources: "নিবন্ধিত উৎস নেই। সংগ্রহের আগে উৎস প্রশাসককে একটি উৎস নিবন্ধন করতে হবে।", noCollectable: "এই সংগ্রহ পদ্ধতির জন্য সক্রিয় নিবন্ধিত উৎস নেই।",
    rulesHint: "সংযুক্তির পথ / দিয়ে শুরু ও শেষ হবে। প্রবেশপথ এই হোস্টের হতে হবে। সার্ভার সংগ্রহের সব সীমা যাচাই করে।",
    confirmPause: "উৎস স্থগিত করবেন? সারিতে থাকা কাজ পরবর্তী যাচাইয়ে প্রত্যাখ্যাত হবে।", confirmResume: "এই উৎস থেকে সংগ্রহ আবার চালু করবেন?", confirmSave: "উৎসের সংজ্ঞা ও সংগ্রহের অনুমোদিত সীমা সংরক্ষণ করবেন?",
    supplied: "সরবরাহকৃত নথি আপলোড বর্তমানে পরিচালনাকারীর shell প্রক্রিয়া। এই পাতা নথি আপলোড বা অনুমোদন করে না।", invalidRules: "প্রতিটি সংযুক্তির নিয়মে হোস্ট ও পথের প্রিফিক্স প্রয়োজন।",
  },
  versions: {
    documentTitle: "নথির শিরোনাম", status: "সংস্করণের অবস্থা",
    verified: "PDF-এর বাইট নির্বাচিত SHA-256-এর সঙ্গে মেলেছে। এটি সূচিভুক্তি, প্রযোজ্যতা বা অনুমোদন প্রতিষ্ঠা করে না।", unpinned: "এই সম্পর্কিত লিংকে PDF সংস্করণ নির্দিষ্ট নেই। বর্তমান প্রবেশযোগ্য উৎস দেখানো হচ্ছে; ঐতিহাসিক সংস্করণের নিশ্চয়তা নয়।",
    title: "নথির সংস্করণ পর্যালোচনা", pending: "অপেক্ষমাণ", published: "প্রকাশিত", superseded: "পরবর্তী সংস্করণে প্রতিস্থাপিত", rejected: "প্রত্যাখ্যাত", queue: "অপেক্ষমাণ সংস্করণ (পুরোনো আগে, সর্বোচ্চ ৫০০)",
    inspect: "সংস্করণ দেখুন", document: "নথির আইডি", version: "PDF-এর SHA-256", publisher: "প্রকাশক", issuer: "জারিকারী", source: "উৎস", retrieved: "সংগ্রহের সময়", pages: "পৃষ্ঠা", bytes: "বাইট", text: "পৃষ্ঠার লেখা সংরক্ষিত", noText: "পৃষ্ঠার লেখা সংরক্ষিত নেই",
    origin: "মূল URL", final: "চূড়ান্ত URL", sourcePage: "উৎস পৃষ্ঠা", suppliedBy: "সরবরাহকারী", suppliedAt: "সরবরাহের তারিখ", permitted: "অনুমোদিত ব্যবহার", reviewer: "পর্যালোচনাকারী", reviewedAt: "পর্যালোচনার সময়",
    open: "এই নির্দিষ্ট PDF খুলুন", compare: "অন্য প্রকাশিত বা প্রতিস্থাপিত সংস্করণ", candidate: "নির্বাচিত সংস্করণ", publish: "প্রকাশ করুন", reject: "প্রত্যাখ্যান করুন", confirmPublish: "অপেক্ষমাণ সংস্করণ প্রকাশ করবেন? আগের প্রকাশিত সংস্করণ প্রতিস্থাপিত হবে। প্রকাশ করলে নিজে থেকে উত্তরের সূচিতে যোগ হবে না।", confirmReject: "অপেক্ষমাণ সংস্করণ প্রত্যাখ্যান করবেন?", indexing: "প্রকাশিত হলেই অনুসন্ধানযোগ্য নয়। উত্তরের সূচিতে যোগ করার কাজ সজীবের।",
    noPrevious: "অন্য প্রকাশিত বা প্রতিস্থাপিত সংস্করণ পাওয়া যায়নি।", noHistoricalText: "এই API নির্দিষ্ট PDF দেয়; ঐতিহাসিক পৃষ্ঠার অনুসন্ধানযোগ্য লেখা দেয় না। বর্তমান সূচির লেখা এই সংস্করণের নামে দেখানো হয় না।", all: "প্রবেশযোগ্য সব সংস্করণ", limit: "সারিতে সর্বোচ্চ ৫০০ অপেক্ষমাণ নথি আসে; পর্যালোচনার পরে রিফ্রেশ করুন। এটি সম্পূর্ণ পৃষ্ঠাবদ্ধ তালিকা নয়।",
  },
  history: { title: "পরিচালনাকারীর ঘটনার ইতিহাস", intro: "শুধু শনাক্তকারী তথ্য। ঘটনা থাকা অনুমোদনের প্রমাণ নয়; নিচের অখণ্ডতা যাচাই আলাদা।", limit: "প্রতি পাতায় ঘটনা", next: "পুরোনো ঘটনা", first: "সর্বশেষ ঘটনা", id: "ঘটনার আইডি", action: "ঘটনার ধরন", subjects: "শনাক্তকারী", cursor: "পরের কার্সর", empty: "এই পাতায় কোনো ঘটনা নেই।", unavailable: "ইতিহাস লোড হয়নি। এই পাতা আবার চেষ্টা করুন।" },
  errors: { document_not_found: "নথি পাওয়া যায়নি অথবা আপনার প্রবেশাধিকারের বাইরে।", version_not_found: "সংস্করণ পাওয়া যায়নি বা আপনার অ্যাকাউন্টে প্রবেশযোগ্য নয়।", source_not_found: "নিবন্ধিত উৎস পাওয়া যায়নি।", not_pending: "সংস্করণটি ইতিমধ্যে পর্যালোচিত। সিদ্ধান্তের আগে রিফ্রেশ করুন।", object_missing: "সংরক্ষিত PDF নেই। পরিচালনাকারীর সঙ্গে যোগাযোগ করুন।", object_corrupt: "PDF-এর ডাইজেস্ট মেলেনি। পরিচালনাকারীর সঙ্গে যোগাযোগ করুন।", object_invalid: "সংরক্ষিত ফাইল নিরাপদে খোলা যাচ্ছে না।", source_id_mismatch: "উৎসের আইডি ও অনুরোধের পথ একই হতে হবে।" },
};
export const workspaceMessages = { en, bn };
