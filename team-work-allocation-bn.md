# GovCopilot: পাঁচজনের নতুন কাজের পরিকল্পনা

তারিখ: ৭ নভেম্বর ২০২৬ (Asia/Dhaka)। সদস্য: **Mehedi, Akram, Sojib, Farhan ও Nafisha**।

এই ফাইলে আগের allocation সম্পূর্ণ প্রতিস্থাপন করা হয়েছে। নিচের কাজগুলো নতুন
assignment; কাজ দেওয়া মানেই কাজ সম্পন্ন নয়। বিস্তারিত বর্তমান পর্যালোচনা:
[Project review ও local LLM নির্দেশনা](docs/status/project-review-2026-11-07.md)।

## পরবর্তী লক্ষ্য

একই setup থেকে ছয়টি সঠিক সরকারি PDF ও reviewed text index করা, বাস্তব বাংলা
প্রশ্নে উত্তর ও উদ্ধৃতির অর্থগত শুদ্ধতা মাপা, এবং দুইজন কর্মকর্তাকে দিয়ে প্রশ্ন
থেকে মূল PDF যাচাই পর্যন্ত কাজ করানো। নতুন বড় feature-এর আগে এই flow নির্ভরযোগ্য করতে হবে।

## এখন কোথায় আছি

| অংশ | বর্তমান প্রমাণ ও বাকি কাজ |
| --- | --- |
| Q&A, API/MCP, citation, source viewer, acquisition queue | implementation আছে; নতুন করে foundation তৈরির কাজ নেই |
| এই checkout-এর runtime | preflight ব্যর্থ; web/API/MCP ও configured Ollama পাওয়া যায়নি; database unavailable |
| ছয়টি approved register row | hash/text pin আছে; এখানে পাঁচটি expected PDF অনুপস্থিত; reviewed JSON ছয়টিরই আছে, কিন্তু শুধু উপস্থিতি review/hash validity প্রমাণ নয় |
| OCR re-extraction | ৮৪ পৃষ্ঠার finalization recorded; review AI-assisted, স্বাধীন মানব/domain acceptance বাকি; runtime-এ সঠিক version index হয়েছে কি না যাচাই প্রয়োজন |
| Golden questions | active set ২০ answerable + ১০ unanswerable; MOPA-002 coverage ও আলাদা held-out set বাকি |
| পুরোনো Qwen2.5 3B baseline | recall@5 ১৯/২০; grounded ৮/২০; unanswerable abstention ১০/১০; এটি নতুন checkout-এর benchmark নয়, grounded-ও correctness score নয় |
| নতুন code checks | backend ২৮৩ passed/১০ skipped; frontend unit ১৪ passed; lint, typecheck ও build passed |

পুরোনো Nafisha review notes-এর source ID/page/metadata এবং ৩৩-question দাবি
[register correction](docs/status/register-correction-2026-11-06.md)-এর সঙ্গে মেলে না।
সেগুলো সংশোধন না করে নতুন acceptance evidence হিসেবে ব্যবহার করা যাবে না।

## দায়িত্বের সারসংক্ষেপ

| সদস্য | প্রথম deliverable | এরপর development |
| --- | --- | --- |
| **Mehedi** | বাস্তব pilot sessions, issue ownership ও acceptance decision | PII preview acceptance; পরের milestone-এর product scope |
| **Akram** | অন্য সদস্য চালাতে পারেন এমন runtime ও recovery runbook | authentication, role/resource permission, production operations |
| **Sojib** | reviewed corpus reindex, মাপা model comparison ও failure analysis | clause-aware retrieval, reranker integration, grounded summary API |
| **Farhan** | real backend/model/PDF দিয়ে desktop/mobile/browser acceptance | bilingual gaps, summary ও authenticated review UI |
| **Nafisha** | ছয়টি PDF/text/hash package, corrected review records ও labels | held-out questions, claim review, amendment/source relations |

## Mehedi — pilot, integration ও acceptance

1. বিদ্যমান [pilot scope](docs/product/pilot-scope-bn.md),
   [session form](docs/product/user-validation-bn.md) ও [demo runbook](docs/demo-script.md)
   ব্যবহার করে অন্তত দুইজন সংশ্লিষ্ট কর্মকর্তার session আয়োজন করুন। প্রস্তুত template
   আবার লেখার পরিবর্তে actual task, feedback ও ফল লিখুন।
2. প্রত্যেক failure-এর প্রশ্ন, trace ID, corpus/model version ও primary owner backlog-এ
   রাখুন। Akram/Sojib/Farhan/Nafisha-এর evidence একত্র করে AC-01..10-এর ফল লিখুন।
3. Nafisha ও domain reviewer-এর সঙ্গে accepted answer, wrong clause, unsupported claim
   এবং useful abstention-এর অর্থ আগে ঠিক করুন। Benchmark-এর পরে সুবিধামতো মানদণ্ড বদলাবেন না।
4. বিদ্যমান PII preview synthetic cases-এ যাচাই করুন; Akram security review দেবেন।
   preview-কে secure vault বা সম্পূর্ণ PDF redaction হিসেবে উপস্থাপন করবেন না।
5. বাস্তব demo rehearsal করুন; reliability ও officer feedback দেখে summary,
   PolicyDiff বা ActionDesk-এর পরবর্তী কাজের অগ্রাধিকার লিখুন।

**সম্পূর্ণ হওয়ার শর্ত:** দুইটি actual session record ও acceptance decision থাকবে;
ব্যবহারকারী না পাওয়া গেলে pending কারণ লিখতে হবে। প্রতিটি open blocker-এর owner থাকবে।
**হস্তান্তর:** acceptance ফল সবাইকে; পরের feature-এর scope Akram/Sojib/Farhan-কে।

## Akram — runtime, identity ও operations

1. API/MCP/worker-এর একই database/data volume, migrations, Ollama connectivity ও
   configured models যাচাই করুন। Nafisha-এর missing PDF package restore করার পথ
   runbook-এ রাখুন; original hash বজায় রাখতে হবে।
2. আরেক সদস্যকে setup দিয়ে `corpus:status`, `demo:check`, health এবং বাস্তব MCP
   round trip চালাতে দিন। Native ও Docker command আলাদা করে লিখুন।
3. PostgreSQL integration, Docker OCR এবং opt-in Windows/Docker fencing checks
   উপযুক্ত environment-এ চালিয়ে evidence দিন; native suite-এর skipped tests-কে pass বলবেন না।
4. worker restart, database outage/recovery এবং backup থেকে restore drill যাচাই করুন।
   নতুন bug থাকলে সীমিত fix করুন; আগের hardening আবার implementation task নয়।
5. পরের development: login/session, server-side roles ও document/resource permission
   API, MCP এবং PDF access-এ প্রয়োগ করুন। Farhan-কে contract ও denied-access examples দিন।
6. shared deployment-এর জন্য HTTPS, secrets handling, monitoring ও measured concurrency
   ঠিক করুন; অনুমতিসহ durable draft/review/approval state পরের workflow milestone-এ দিন।

**সম্পূর্ণ হওয়ার শর্ত:** অন্য সদস্যের reproducible setup, failure/recovery ও restore
record থাকবে। Identity milestone-এ unauthorized API/MCP/PDF request প্রত্যাখ্যাত হবে।
**হস্তান্তর:** runtime Sojib/Farhan-কে; permission contract Farhan-কে; test limits Mehedi-কে।

## Sojib — answer quality, retrieval ও model comparison

1. Nafisha-এর সঠিক PDF/text/hash package এবং Akram-এর runtime পেয়ে reviewed text
   reindex করুন। BGE-M3 vectors সত্যিই তৈরি হয়েছে কি না ও search `hybrid` কি না দেখুন;
   শুধু `.env`-এ true থাকাই যথেষ্ট নয়। Corpus lock নিন।
2. বর্তমান `qwen2.5:3b` baseline পুনরায় মাপুন। একই corpus/questions-এ আগে
   `qwen2.5:7b`, তারপর hardware সাপোর্ট করলে `qwen2.5:14b` তুলনা করুন।
   এগুলো comparison candidate; বাংলা accuracy improvement এখনো মাপা হয়নি।
3. model tag/digest, Ollama version, hardware, prompt/settings, corpus/golden hash,
   timeout ও p50/p95 latency সংরক্ষণ করুন। আলাদা output-এ প্রতিটি run রাখুন।
4. Nafisha-এর সঙ্গে প্রতিটি failed case ভাগ করুন: missing/wrong text, wrong passage,
   wrong clause, malformed JSON, citation mismatch, unsupported claim, over-abstention
   অথবা timeout। Human correctness ও automatic grounded count আলাদা রিপোর্ট করুন।
5. বর্তমান chunker page-preserving character windows ব্যবহার করে। Clause/heading-aware
   chunking ও `services/rag/reranker.py`-কে retrieval path-এ opt-in হিসেবে যুক্ত করে
   top-1/page recall, wrong-clause rate ও latency মাপুন। Improvement না হলে baseline রাখুন।
6. ছোট, প্রাসঙ্গিক evidence context, answer length/token limit ও context budget পরীক্ষা করুন।
   JSON schema, quote validation, unsupported-number checks ও abstention বজায় রাখুন।
7. নতুন model নিলে thinking control, context size ও structured-output compatibility
   পরীক্ষা করুন; বর্তমান generator explicit `think`/`num_ctx`/`num_predict` দেয় না।
8. আলাদা held-out set-এ ফল নিশ্চিত হওয়ার পর source/page-সহ concise summary API
   implement করুন; frontend contract Farhan-কে দিন। Fine-tuning পরে বিবেচনা করুন।

**সম্পূর্ণ হওয়ার শর্ত:** নতুন snapshot, retrieval/answer reports, held-out ফল ও
human claim review থাকবে; missing artifacts বা down services থাকলে benchmark দাবি নয়।
**হস্তান্তর:** model/setup recommendation Akram-কে; real response cases Farhan-কে;
quality report ও limitations Mehedi-কে।

## Farhan — বাস্তব browser flow ও পরের UI

1. একই live corpus/runtime-এ `/ask` document filter, বাংলা/ইংরেজি answer,
   citation jump, highlighted quote ও সঠিক মূল PDF/page পরীক্ষা করুন।
2. বাস্তব grounded, evidence-সহ abstention, invalid citation, model timeout এবং service
   unavailable response দেখুন। বিদ্যমান synthetic regression checks-এর সঙ্গে এই
   integration evidence যোগ করুন।
3. `/sources`-এ discover → download → queued/running/completed/cancelled/failed flow
   পরীক্ষা করুন। completed download-এর পর manual review boundary স্পষ্ট থাকতে হবে।
4. Bangla-only source/viewer copy dictionary-তে আনুন; mobile PDF behaviour, long
   Bengali text/title, keyboard focus এবং screen-reader labels বাস্তব device/browser-এ যাচাই করুন।
5. Sojib-এর summary contract ও Akram-এর auth contract পাওয়ার পর `/simplify`, login
   ও permission-aware screens implement করুন। বর্তমান informational page-কে completed feature নয়।

**সম্পূর্ণ হওয়ার শর্ত:** desktop/mobile, browser, trace ID, actual result ও remaining
issue-সহ acceptance record থাকবে; UI tests, lint, typecheck ও production build pass করবে।
**হস্তান্তর:** API/timeout findings Akram/Sojib-কে; wording/device ফল Mehedi/Nafisha-কে।

## Nafisha — corpus provenance, labels ও মানব review

1. `data/source_register.csv`-এর ছয় source-এর original PDF সংগ্রহ/restore করুন:
   MOPA-001..005 এবং CAB-008। এখানে MOPA-002/003/004/005 ও CAB-008-এর expected
   PDF নেই। Original bytes না মিললে register/hash নীরবে বদলাবেন না; নতুন version review করুন।
2. PDF checksum, reviewed JSON checksum, complete original page mapping এবং provenance
   যাচাই করুন। AI-assisted extraction review ও নিজে করা মানব review আলাদা করে লিখুন।
3. `data/ocr_review_log.md` ও নিজের পুরোনো status note-এর ভুল title, page range,
   metadata এবং question count সংশোধন করুন। MOPA-006-কে Conduct Rules 1979 ধরবেন না;
   নতুন নথি আনলে সঠিক নতুন identity দিন।
4. active ৩০টি golden প্রশ্নের expected page/answer points cross-check করুন;
   MOPA-002-এর প্রশ্ন এবং অন্তত ১০টি আলাদা held-out প্রশ্ন (answerable ও unanswerable)
   লিখুন। Held-out ফল দেখে সেই set-এ prompt tune করবেন না।
5. Sojib-এর নতুন উত্তরগুলো PDF-এর সঙ্গে claim ধরে মিলান, বিশেষ করে সংখ্যা, শর্ত,
   ব্যতিক্রম, wrong clause এবং amendment/base-policy সম্পর্ক। ভুলের case ID ও correction দিন।
6. pilot প্রয়োজন নিশ্চিত হলে Conduct Rules বা নতুন official source যোগ করুন;
   source ID, publisher URL, hash ও review ছাড়া pending প্রশ্ন active করবেন না।

**সম্পূর্ণ হওয়ার শর্ত:** অন্য সদস্য একই PDF/text package restore করতে পারবেন;
review notes প্রকৃত পৃষ্ঠার সঙ্গে মিলবে; labels ও claim-review record পাওয়া যাবে।
**হস্তান্তর:** corpus/labels Sojib-কে; wording/page feedback Farhan-কে; review decision Mehedi-কে।

## কাজের ক্রম ও milestone

| ধাপ | কাজ | Owner ও dependency | শেষ হওয়ার প্রমাণ |
| --- | --- | --- | --- |
| ১ | সঠিক artifacts restore + runtime প্রস্তুত | Nafisha + Akram, একসঙ্গে শুরু | ছয়টি source-এর valid files; migrated DB; API/MCP/Ollama ready |
| ২ | reviewed reindex + corpus lock + baseline | Sojib; ধাপ ১ | corpus status/preflight pass; version-pinned evaluation |
| ৩ | model/retrieval comparison + মানব claim review | Sojib + Nafisha; ধাপ ২ | held-out comparison, latency ও correctness findings |
| ৪ | real browser/PDF/source-job acceptance | Farhan; ধাপ ১ থেকে শুরু, ধাপ ৩-এর responses ব্যবহার | desktop/mobile evidence ও resolved failures |
| ৫ | rehearsal + officer sessions + সিদ্ধান্ত | Mehedi; ধাপ ১–৪, session recruitment আগে শুরু | AC-01..10 results ও next milestone |
| ৬ | identity, summary ও operations | Akram + Sojib + Farhan; প্রয়োজনমতো parallel, release scope Mehedi ঠিক করবেন | permission tests, cited summary, restore/monitoring evidence |

এরপরের backlog: **PolicyDiff**, **ActionDesk-এর durable human review/approval**,
**সম্পূর্ণ RTI ও secure PII vault/PDF redaction**, **আরও source adapters ও version refresh**।
Workload prediction ও legislative drafting-এর আগে উপযুক্ত data ও domain validation লাগবে।

## সবার কাজ জমা দেওয়ার নিয়ম

- প্রতিটি task-এ objective, owner, dependency, changed files, commands, actual result ও
  limitations লিখুন। পুরোনো experiment result নতুন runtime-এর result নয়।
- Human approval, source review, officer interview ও benchmark score বানিয়ে পূরণ নয়।
- `grounded` অর্থ citation/heuristic checks pass; উত্তর অর্থগতভাবে ঠিক কি না reviewer বলবেন।
- বর্তমান branch `dev`; repository workflow অনুযায়ী task branch ও review evidence দিন।
  এই allocation update কোনো commit/push/merge বা release approval নয়।
