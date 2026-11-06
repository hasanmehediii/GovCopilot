# GovCopilot: পাঁচজনের কাজ ও দায়িত্ব

তারিখ: ৪ নভেম্বর ২০২৬ · সদস্য: Mehedi, Akram, Sojib, Farhan ও Nafisha

**Mehedi delivery update — ৭ নভেম্বর ২০২৬:** প্রথম পাইলটের
[scope/source priorities ও acceptance checklist](docs/product/pilot-scope-bn.md),
[সাক্ষাৎকার ও user-test form](docs/product/user-validation-bn.md),
[বাস্তব ডেমো runbook](docs/demo-script.md) এবং `npm.cmd run demo:check` প্রস্তুত।
[কাজের evidence ও বাকি মানবীয় ধাপ](docs/status/mehedi-delivery-2026-11-07.md)
আলাদা রাখা হয়েছে। সাক্ষাৎকার, কর্মকর্তা acceptance ও domain review সম্পন্ন নয়।
নিচের assignment মূল দায়িত্বের রেকর্ড; তার সব pending statement বর্তমান status নয়।

## আমাদের পরবর্তী লক্ষ্য

একজন কর্মকর্তা যাচাইকৃত সরকারি নথি নির্বাচন করে প্রশ্ন করবেন, সূত্রসহ উত্তর
পাবেন এবং মূল PDF পৃষ্ঠা দেখে সেটি যাচাই করতে পারবেন। টিম বাস্তব প্রশ্নে ফল মেপে
দেখাবে; এরপর summary, নিয়ন্ত্রিত agent flow এবং review/approval workflow এগোবে।

প্রথম ব্যবহার-পরিস্থিতি হিসেবে একটি নির্দিষ্ট কাজ বেছে নিতে হবে—যেমন প্রশিক্ষণ
নীতিমালার তথ্য খোঁজা। সেই কাজের প্রয়োজনীয় নথি দিয়েই প্রথম সম্পূর্ণ flow যাচাই হবে।

## বর্তমানে কী আছে

| অংশ | অবস্থা |
| --- | --- |
| Frontend, API, MCP server/client, database ও migrations | ভিত্তি তৈরি আছে |
| Document filter, cited Q&A, PDF source viewer, trace ও evaluation runner | বাস্তবায়িত; `dev`-এ যুক্ত |
| Background discovery/download, job status, recovery ও optional OCR | বাস্তবায়িত; operator setup ও মানব review প্রয়োজন |
| বাস্তব corpus-এর মানব review ও golden questions | সম্পূর্ণ করা বাকি |
| Authentication, resource permissions, summary ও approval workflow | পরবর্তী implementation |

বিদ্যমান feature-এর ওপর কাজ করতে হবে। নতুন করে একই MCP server, scraper বা Q&A
ভিত্তি তৈরি করার প্রয়োজন নেই। বর্তমান code ও status documents অনুসরণ করতে হবে।

## দায়িত্বের সারসংক্ষেপ

| সদস্য | মূল দায়িত্ব | প্রধান deliverable |
| --- | --- | --- |
| **Mehedi** | Product scope, coordination, integration planning ও user validation | নির্দিষ্ট use case, acceptance checklist, feedback ও demo plan |
| **Akram** | Backend, security, workflow state ও deployment reliability | পরিচয়/অনুমতি, নিরাপদ API/MCP, নির্ভরযোগ্য worker ও approval state |
| **Sojib** | Retrieval, AI workflow, citation quality ও evaluation | বাস্তব corpus-এ মাপা Q&A baseline, summary এবং সীমিত agent flow |
| **Farhan** | Frontend, source/review experience ও UI verification | কর্মকর্তার ব্যবহারযোগ্য বাংলা interface এবং desktop/mobile flow |
| **Nafisha** | Source preparation, OCR review, labelled questions ও documentation | যাচাইকৃত corpus package এবং source/page-সহ evaluation labels |

**PII preview ownership (৬ নভেম্বর ২০২৬, issue #36):** `services/pii/`-এর
implementation ও format regression tests-এর দায়িত্ব **Mehedi**; security review-এর
দায়িত্ব **Akram**। RTI preview-তে মানব review প্রয়োজন। Secure vault, PDF redaction
ও production PII recognition আলাদা ভবিষ্যৎ কাজ।

## Mehedi — Product ও টিম সমন্বয়

### এখনকার কাজ

1. প্রথম ব্যবহারকারী ও তাঁর একটি নির্দিষ্ট কাজ নির্বাচন করা। কী প্রশ্ন করবেন এবং
   কী output প্রয়োজন, তার সংক্ষিপ্ত বর্ণনা লেখা।
2. সম্ভব হলে ২–৩ জন সংশ্লিষ্ট কর্মকর্তার সঙ্গে কথা বলে বর্তমান কাজের ধাপ,
   সময় লাগে কোথায় এবং কীভাবে তাঁরা উত্তর যাচাই করেন—তা নথিভুক্ত করা।
3. Nafisha-এর সঙ্গে ওই কাজের উপযোগী নথির তালিকা চূড়ান্ত করা।
4. প্রতিটি task-এর owner, dependency এবং acceptance criteria backlog-এ রাখা।
5. Acquisition feature-এর review ও `dev` integration সমন্বয় করা। Akram-এর
   technical review এবং সংশ্লিষ্ট checks-এর ফল দেখে integration করা।
6. Demo script তৈরি করা: প্রশ্ন → উত্তর → উদ্ধৃতি → মূল পৃষ্ঠা → তথ্য না পাওয়া
   গেলে সিস্টেমের আচরণ।

### কাজ সম্পূর্ণ ধরা হবে যখন

- টিম একই ব্যবহারকারী, সমস্যা এবং প্রথম milestone নিয়ে একমত থাকবে।
- ব্যবহারকারী কীভাবে feature গ্রহণযোগ্য বলবেন, তার লিখিত checklist থাকবে।
- Feedback, known limitations ও পরের কাজের অগ্রাধিকার পাওয়া যাবে।

**হস্তান্তর:** Scope ও acceptance checklist সবাইকে; source priorities Nafisha-কে;
integration decision-এর জন্য Akram, Sojib ও Farhan-এর verification evidence সংগ্রহ।

## Akram — Backend, নিরাপত্তা ও workflow

### এখনকার কাজ

1. Acquisition queue-এর API/MCP contract, migration `0003`, idempotency,
   cancellation, worker recovery এবং shared collector lock review করা।
2. API, MCP ও worker যেন একই database/data volume ব্যবহার করে, তার setup যাচাই করা।
   Migration, restart এবং dependency failure-এর আচরণ পরীক্ষা করা।
3. প্রয়োজনীয় backend correction আলাদা task/branch-এ করা; existing Q&A contract
   compatibility বজায় রাখা।
4. Sojib-এর সঙ্গে document filter, source version এবং evaluation-এর প্রয়োজনীয়
   backend contract ঠিক করা। Farhan-কে request/response ও error examples দেওয়া।

### পরের implementation

- Authentication, role-based access এবং document/resource permission। API, MCP
  ও file access—সব জায়গায় permission প্রয়োগ করতে হবে।
- Durable draft → review → request changes → approval state এবং প্রয়োজনীয় audit metadata।
- Worker lifecycle, bounded retries, migration compatibility, monitoring এবং
  পরীক্ষিত backup/restore ব্যবস্থা।
- নতুন write tool বা approval action-এর জন্য backend validation ও অনুমোদনের নিয়ম।

### কাজ সম্পূর্ণ ধরা হবে যখন

- Duplicate request থেকে duplicate active job তৈরি হবে না; restart-এ কাজ হারাবে না।
- অনুমতি ছাড়া protected document, tool বা approval action ব্যবহার করা যাবে না।
- Negative-path, migration ও integration tests থাকবে; setup/recovery runbook থেকে
  অন্য সদস্য environment চালাতে পারবেন।

**প্রধান code area:** `apps/api/`, `services/common/`, `services/mcp_server/`,
`services/ingestion/jobs.py`, `services/ingestion/worker.py`, `docker-compose.yml`।

**হস্তান্তর:** Farhan-কে স্থিতিশীল API contract; Sojib-কে tool boundaries;
Mehedi-কে integration ও operational readiness-এর evidence।

## Sojib — AI, retrieval ও evaluation

### এখনকার কাজ

1. Nafisha-এর প্রস্তুত approved corpus ingestion করে source/page mapping যাচাই করা।
2. Local model ও embeddings-এর configuration নথিভুক্ত করে বাস্তব প্রশ্নে Q&A চালানো।
3. Corpus lock নিয়ে ২০টি উত্তরযোগ্য ও ১০টি উত্তরহীন প্রশ্নে baseline evaluation করা।
4. ভুলগুলো OCR, chunking, retrieval, generation ও citation—এই কারণ অনুযায়ী বিশ্লেষণ
   করা; প্রয়োজনীয় correction এবং before/after ফল সংরক্ষণ করা।
5. উদ্ধৃতি মেলার পাশাপাশি উত্তরটির প্রতিটি গুরুত্বপূর্ণ বক্তব্য evidence-এ
   সমর্থিত কি না, Nafisha ও প্রয়োজনীয় domain reviewer-এর সঙ্গে যাচাই করা।

### পরের implementation

- Source-linked বাংলা/ইংরেজি summary; নথিতে নেই এমন শর্ত বা সময়সীমা যেন যোগ না হয়।
- Baseline মাপার পরে bounded agentic retrieval: query rewrite, সীমিত search/read,
  step/time budget এবং failure fallback।
- Context budget, model selection ও retrieval ranking-এর উন্নতি; একই held-out set-এ
  তুলনা করা। উন্নতি হয়েছে কি না, ফল দেখে সিদ্ধান্ত নিতে হবে।
- Citation, prompt injection, tool allowlist ও abstention-এর পরীক্ষাগুলো সম্প্রসারণ।

### কাজ সম্পূর্ণ ধরা হবে যখন

- Report-এ corpus/model configuration, recall, abstention, citation integrity,
  failures ও latency থাকবে।
- Evidence অনুপস্থিত থাকলে সিস্টেম যথাযথভাবে বিরত থাকবে।
- নতুন AI flow-এর ফল baseline-এর সঙ্গে তুলনা করা যাবে; quote matching-কে answer
  correctness বলা হবে না।

**প্রধান code area:** `services/rag/`, `apps/api/app/agents/`, `eval/`,
`services/ingestion/legal_chunker.py`, `services/ingestion/embed_and_index.py`।

**হস্তান্তর:** Akram-কে backend/tool contract-এর পরিবর্তন; Farhan-কে answer/summary
states ও trace format; Mehedi-কে যাচাইকৃত ফল ও demo-এর সীমা।

## Farhan — Frontend ও ব্যবহারকারীর অভিজ্ঞতা

### এখনকার কাজ

1. `/ask`-এ নথি নির্বাচন, বাংলা প্রশ্ন, answer status, citation, source viewer ও
   trace-এর সম্পূর্ণ user flow যাচাই করা।
2. `/sources`-এ discovery → candidate নির্বাচন → download request → progress →
   review-required flow পরীক্ষা করা। Disabled, empty, loading ও failed state-ও দেখা।
3. বাংলা label, দীর্ঘ title/source ID, keyboard navigation এবং mobile layout-এর
   সমস্যা ঠিক করা।
4. Mehedi-এর user feedback থেকে UI task তৈরি করা; Akram ও Sojib-এর contract অনুযায়ী
   integration করা।

### পরের implementation

- Source-linked summary screen এবং প্রয়োজনীয় citation navigation।
- Authentication প্রস্তুত হলে login ও role অনুযায়ী navigation/action controls।
- Backend approval state প্রস্তুত হলে draft editor, reviewer comments ও
  approve/request-changes interface।

### কাজ সম্পূর্ণ ধরা হবে যখন

- একজন ব্যবহারকারী নির্দেশনা ছাড়া মূল প্রশ্নোত্তর ও নথি সংগ্রহের flow শেষ করতে পারবেন।
- Service failure এবং তথ্য না পাওয়ার অবস্থা আলাদা বোঝা যাবে।
- Desktop/mobile browser checks, lint, typecheck ও build পাস করবে। UI-তে action
  লুকানোকে backend permission-এর বিকল্প ধরা যাবে না।

**প্রধান code area:** `apps/web/app/`, `apps/web/components/`, `apps/web/lib/api.ts`।

**হস্তান্তর:** Akram/Sojib-কে পুনরুৎপাদনযোগ্য integration bug; Mehedi-কে reviewযোগ্য
screenshots ও demo flow; Nafisha-কে usability checklist।

## Nafisha — Corpus, OCR review ও প্রশ্নের labels

### এখনকার কাজ

1. Mehedi-এর নির্বাচিত কাজের জন্য অন্তত ছয়টি প্রাসঙ্গিক সরকারি PDF-এর inventory
   তৈরি করা। Existing candidates দিয়ে শুরু করা যাবে; শুধু সংখ্যা পূরণ করতে
   অপ্রাসঙ্গিক নথি যোগ করা যাবে না।
2. Title, agency, publisher page, exact PDF URL ও edition যাচাই করা। অজানা issue বা
   effective date ফাঁকা রাখা।
3. প্রতিটি PDF-এর extracted/OCR text মূল পৃষ্ঠার সঙ্গে মেলানো। শব্দ, সংখ্যা,
   তারিখ, নাম ও table-এর ভুল আলাদা review log-এ রাখা এবং সংশোধন করা।
4. Reviewed artifact ও hash-এর package তৈরি করা। প্রকৃত review শেষ হলে নির্ধারিত
   reviewer-এর মাধ্যমে register approval সম্পন্ন করা।
5. নথি পড়ে ২০টি উত্তরযোগ্য ও ১০টি উত্তরহীন প্রশ্ন তৈরি করা; expected source/page,
   supporting quote ও answer points লেখা। Sojib-এর সঙ্গে labels যাচাই করা।
6. Farhan-এর UI checklist ব্যবহার করে বাংলা লেখা ও user flow পরীক্ষা করা এবং
   Mehedi-এর demo/presentation-এর জন্য source-backed উদাহরণ প্রস্তুত করা।

### কাজ সম্পূর্ণ ধরা হবে যখন

- প্রতিটি নির্বাচিত নথির metadata, page mapping ও text-review record পাওয়া যাবে।
- Corpus package-এ মূল PDF, reviewed artifact ও সংশ্লিষ্ট hashes একসঙ্গে থাকবে।
- Golden questions-এ উত্তর আছে/নেই—এই label অন্য reviewer যাচাই করতে পারবেন।
- কোনো synthetic প্রশ্ন বা তথ্যকে প্রকৃত সরকারি বিধান হিসেবে উপস্থাপন করা হবে না।

**প্রধান artifact:** `data/source_register.csv`, `data/reviewed/`,
`eval/golden_qa.jsonl` এবং corpus/question review notes। Raw PDF ও reviewed files
git-ignored থাকবে; approved metadata ও প্রশ্ন commit করার আগে provenance পরীক্ষা করতে হবে।

**হস্তান্তর:** Sojib-কে versioned corpus ও labels; Mehedi-কে source inventory,
review progress ও অস্পষ্টতার তালিকা; Farhan-কে বাংলা/UI feedback।

## কাজের ক্রম ও dependency

| ধাপ | কাজ | দায়িত্ব ও হস্তান্তর | ধাপ শেষ হওয়ার শর্ত |
| --- | --- | --- | --- |
| ১ | Use case ও source scope | Mehedi → সবাই; Nafisha source inventory শুরু করবেন | ব্যবহারকারী, কাজ ও প্রয়োজনীয় নথির তালিকা নির্দিষ্ট |
| ২ | Corpus review ও environment | Nafisha corpus প্রস্তুত করবেন; Akram queue/runtime যাচাই করবেন; Farhan বিদ্যমান UI পরীক্ষা করবেন | অনুমোদিত artifact ও চালু environment পাওয়া যাবে |
| ৩ | বাস্তব Q&A baseline | Nafisha → Sojib; Akram integration support; Farhan UI correction | মূল source page-সহ Q&A চলে এবং evaluation report তৈরি হয় |
| ৪ | User validation | Mehedi session আয়োজন; Farhan flow দেখাবেন; Nafisha findings লিখবেন; Akram/Sojib সংশোধন করবেন | Feedback থেকে অগ্রাধিকারযুক্ত correction list পাওয়া যায় |
| ৫ | পরবর্তী feature | Sojib summary; Akram identity/permissions; Farhan সংশ্লিষ্ট screens; Mehedi ও Nafisha acceptance review | Evidence-linked output ও permission checks যাচাই হয় |
| ৬ | নিয়ন্ত্রিত workflow সম্প্রসারণ | Baseline ফলের ভিত্তিতে Sojib agent flow; identity প্রস্তুত হলে Akram approval state ও Farhan review UI | নতুন flow-এর পরীক্ষা, মানব নিয়ন্ত্রণ ও পরিমাপ পাওয়া যায় |

## প্রথম কাজের তালিকা

| সদস্য | প্রথম task |
| --- | --- |
| Mehedi | একটি use case, acceptance checklist ও অগ্রাধিকারযুক্ত source list লিখবেন |
| Akram | Acquisition branch review করে setup/migration/worker checklist ও প্রয়োজনীয় correction দেবেন |
| Sojib | Evaluation runner ও model environment চালিয়ে golden-set format ও baseline run plan প্রস্তুত করবেন |
| Farhan | `/ask` ও `/sources`-এর desktop/mobile checklist এবং UI issue list তৈরি করবেন |
| Nafisha | Existing দুটি PDF-এর review শুরু করে ছয়টি উপযুক্ত নথির inventory ও প্রথম source-labelled প্রশ্ন প্রস্তুত করবেন |

## একসঙ্গে কাজ করার নিয়ম

- প্রতিটি task-এর একজন primary owner থাকবে; input/output ও acceptance criteria
  লিখে নেওয়ার পর implementation শুরু হবে।
- Backend/AI contract পরিবর্তন করার আগে Akram, Sojib ও Farhan request/response
  examples মিলিয়ে নেবেন।
- Feature/fix branch সর্বশেষ `dev` থেকে হবে। সংশ্লিষ্ট feature-এর integration
  সমন্বয় করতে হবে; shared branch history rewrite করা যাবে না।
- PR-এ কী বদলেছে, কেন বদলেছে, কীভাবে যাচাই হয়েছে এবং কী সীমা আছে—তা লিখতে হবে।
- Mehedi integration সমন্বয় করবেন; backend পরিবর্তনে Akram, AI/evaluation পরিবর্তনে
  Sojib, UI পরিবর্তনে Farhan এবং corpus/labels-এ Nafisha-এর review যুক্ত থাকবে।
- প্রতিদিনের update হবে: **সম্পন্ন কাজ, তার evidence, বর্তমান বাধা, পরের task**।
- কোনো কাজ `implemented` হওয়া আর বাস্তব data-তে `verified` হওয়া আলাদা। মাপা হয়নি
  এমন accuracy, সময় সাশ্রয় বা production-readiness দাবি করা যাবে না।
- নথির ভাষা যাচাই ও আইনি ব্যাখ্যার যাচাই আলাদা। প্রয়োজনীয় ব্যাখ্যা সংশ্লিষ্ট
  domain reviewer/কর্মকর্তার কাছে নেওয়ার ব্যবস্থা Mehedi সমন্বয় করবেন।

## একসঙ্গে milestone সম্পূর্ণ ধরা হবে যখন

1. নির্বাচিত কাজের জন্য অনুমোদিত corpus ও reviewed questions থাকবে।
2. কর্মকর্তা ওয়েব অ্যাপ থেকে প্রশ্ন করে সূত্রসহ উত্তর পাবেন এবং মূল পৃষ্ঠা খুলতে পারবেন।
3. তথ্য না পাওয়া, model unavailable ও service failure আলাদা দেখা যাবে।
4. বাস্তব evaluation report এবং প্রয়োজনীয় মানব answer review পাওয়া যাবে।
5. অন্য সদস্য runbook অনুসরণ করে environment চালিয়ে একই flow পুনরুৎপাদন করতে পারবেন।

## প্রয়োজনীয় নির্দেশনা

- [বর্তমান roadmap](docs/status/roadmap.md)
- [যাচাইযোগ্য Q&A runbook](docs/guideline/verified-qa.md)
- [Background collection runbook](docs/guideline/acquisition-jobs.md)
- [Source collection ও OCR review](docs/guideline/source-pipeline.md)
- [Development workflow](docs/guideline/development-workflow.md)
- [Agent design proposal](docs/guideline/agent-design.md)
