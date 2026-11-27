# GovCopilot ফাইনাল রাউন্ড • জনপ্রশাসন মন্ত্রণালয়

**সক্রিয় বরাদ্দ · ২৬ নভেম্বর–২ ডিসেম্বর ২০২৬ · সাত দিন · ঢাকা সময়।** ফাইনালে একজন প্রশাসন/প্রশিক্ষণ কর্মকর্তা নিজের প্রশ্ন দিয়ে কাজ শুরু করবেন, উত্তরের শর্ত ও ব্যতিক্রম মূল PDF-এ মিলিয়ে দেখবেন এবং একটি কাল্পনিক উচ্চশিক্ষা আবেদনের জন্য উৎসসহ যাচাই-নোট তৈরি করবেন। দ্বিতীয় একজন কর্মকর্তা সেই নোট ফেরত দিতে বা পর্যালোচনা শেষ করতে পারবেন। প্রদর্শনীতে প্রকাশ্য নীতি ও কাল্পনিক আবেদন ব্যবহার হবে। বাস্তব আবেদন চালুর সিদ্ধান্ত সংশ্লিষ্ট কর্তৃপক্ষের।

## কোড দেখে যা পাওয়া গেল

পর্যালোচিত checkout `fix/phase1-verification`, commit `c74db6a`। নিচের benchmark সংরক্ষিত run-এর ফল। ২৬ নভেম্বর আবার চালিয়ে v3-এর ৬৮টি case-এর dataset validation ও web API/citation suite-এর ১৩টি test পাস পাওয়া গেছে। এই দুই পরীক্ষায় live model বা কর্মকর্তার মতামত যাচাই হয় না।

| এখন যা আছে | ফাইনালের আগে যে কাজ বাকি | প্রমাণ |
| --- | --- | --- |
| PolicyLens-এ document filter, বাংলা/ইংরেজি Q&A, quote, page ও মূল PDF খোলার পথ আছে। API থেকে private MCP হয়ে retrieval হয়। | একই staging build-এ সঠিক ধারা, ব্যতিক্রম, উত্তরহীন প্রশ্ন এবং model/service failure যাচাই। | [API routes](apps/api/app/routers/api.py), [প্রশ্নের UI](apps/web/components/ask-workspace.tsx), [PDF viewer](apps/web/components/source-viewer.tsx) |
| Register-এ MOPA-001–005 ও CAB-008 আছে। Reviewed text, hash পরীক্ষা, OCR, SQL acquisition jobs ও আলাদা worker আছে। CAB-008 মন্ত্রিপরিষদ বিভাগের সহায়ক উৎস। | ছয়টির exact PDF restore ও page mapping মিলিয়ে দেখা। MOPA-002 মূলনীতি ও MOPA-001 সংশোধনীর কোন ধারা, কোন তারিখে প্রযোজ্য তা reviewer নিশ্চিত করবেন। | [Source register](data/source_register.csv), [worker](services/ingestion/worker.py), [corpus lock](eval/datasets/phase1-v3/corpus.json) |
| PostgreSQL lexical search, versioned BGE-M3 index, optional reranker এবং উত্তর যাচাই ইতিমধ্যে যুক্ত। ৬৮টি পরিচিত case-এ সামগ্রিক expected-page recall ছিল lexical **৪৭.৭৩%**, hybrid **৮০.৬৮%**, reranking **১০০%**। | Hybrid-এ ইংরেজি recall **৬৩.৬৪%**। সঠিক পৃষ্ঠা পেলেও 3B answer run-এ শেষ হওয়া ৭টি response-এর ৪টি validation-এ আটকে যায়, ৩টিতে মডেল উত্তর থেকে বিরত থাকে। আরও ১টি বাধাপ্রাপ্ত, ৬০টি চালানো হয়নি। গ্রহণযোগ্য উত্তর পাওয়া এখন প্রধান বাধা। | [Retrieval](services/rag/retriever.py), [comparison ও answer run-এর বিবরণ](docs/status/phase1-followup-2026-11-20.md), [actual answers](eval/reports/phase1-v3-local-answers.json) |
| Audit verification, health/readiness, backup ও schema compatibility bridge-এর কোড আছে। PDF reader প্রতিবার স্থানীয় ফাইল পড়ে hash মেলায়। Login ও Simplify পাতা তথ্যমূলক, RTI পাতায় text-redaction preview আছে। | ব্যক্তি ও resource অনুযায়ী permission, স্থায়ী PDF, cited summary, PolicyDiff, case/review state ও operational rehearsal দরকার। ৬৮টি AI label review থাকলেও human approval শূন্য। বর্তমান **`release_approved=false`**। | [মডেল ও টেবিল](services/common/models.py), [PDF reader](services/common/source_files.py), [বর্তমান gate](eval/reports/phase1-v3-local-release-gate.json) |

## কার হাতে কোন কাজ

| সদস্য | নিজে যা তৈরি ও যাচাই করবেন | কাকে কী দেবেন |
| --- | --- | --- |
| **Akram — পরিচয়, তথ্যের অনুমতি ও স্থাপত্য** | Officer, reviewer ও source-admin-এর session এবং server-side role/resource checks বসাবেন। Search-এর আগেই অনুমোদিত document scope নির্ধারণ করবেন। একই scope API, MCP tool, PDF/page, case ও export-এ লাগবে। Private durable PDF storage ও case/review schema-এর migration এবং rollback নির্ধারণ করবেন। | দিন ২-এ Farhan ও Mehedi-কে role matrix, test accounts, request/response ও denied examples। দিন ৫-এ পৃথক user দিয়ে access test, restart ও rollback ফল। |
| **Sojib — retrieval, model ও inference speed** | আগের ব্যর্থ answer-গুলোর কারণ বের করবেন। একই প্রশ্নে gold passage বনাম retrieved passage দিয়ে দেখে extraction, retrieval, generation ও validator-এর ভুল আলাদা করবেন। নিচের পরীক্ষায় সবচেয়ে দ্রুত সেই configuration বাছবেন যেটি উভয় ভাষার quality gate পেরোয়। | দিন ২-এ failure cases Nafisha-কে, দিন ৪-এ pinned candidate ও বাস্তব response Mehedi/Farhan-কে। দিন ৬-এ সম্পূর্ণ comparison, answer report, latency ও release-check ফল। |
| **Mehedi — UI ও DevOps** | Login থেকে প্রশ্ন, citation, summary, তুলনা, checklist, review ও export একটানা ব্যবহারযোগ্য করবেন। বাংলা default, English switch, keyboard focus, mobile PDF, loading/timeout ও permission-denied অবস্থা পরীক্ষা করবেন। একই tagged build-এ staging, HTTPS, secrets, private MCP/worker, readiness, metrics ও rollback চালাবেন। | দিন ২-এ staging URL ও build SHA, দিন ৪-এ সম্পূর্ণ browser flow, দিন ৬-এ deploy/restore runbook ও load report। দিন ৭-এ আরেক সদস্য সেই নির্দেশনা দিয়ে সেবা তুলবেন। |
| **Farhan — আবেদন, নিয়ম ও নথির business logic** | একটি উচ্চশিক্ষা আবেদনে ঘটনার তারিখ, প্রয়োজনীয় তথ্য, সংযুক্তির page ও কর্মকর্তার correction সংরক্ষণ করবেন। Reviewer-যাচাইকৃত অল্প কয়েকটি নিয়মে শর্ত পূরণ/ঘাটতি/অপর্যাপ্ত তথ্য দেখাবেন। একই evidence থেকে Simplify খসড়া, PolicyDiff ও ActionDesk নোট তৈরি করবেন। | দিন ২-এ synthetic fixtures ও UI contract, দিন ৩-এ cited checklist ও summary, দিন ৪–৫-এ দুই পৃষ্ঠার রেফারেন্সসহ diff, review history ও export। Nafisha-এর expected ফলের বিপরীতে API tests। |
| **Nafisha — উৎস, স্বাধীন মূল্যায়ন ও কর্মকর্তা যাচাই** | ছয় PDF-এর পরিচয়, hash, পৃষ্ঠা ও সন্দেহজনক OCR মূলের সঙ্গে মেলাবেন। একটি amendment mapping এবং সহজ/ব্যতিক্রম/তথ্য-অনুপস্থিত case-এর expected checklist তৈরি করবেন। স্বাধীন domain reviewer ও দুই কর্মকর্তার session দিন ১ থেকেই ঠিক করবেন। | দিন ২-এ verified source pack Farhan/Sojib-কে। নতুন গোপন প্রশ্ন ও উত্তরসূচি evaluator-এর কাছে থাকবে। দিন ৬–৭-এ claim-by-claim review, officer task time, correction, অসম্মতির কারণ ও স্বাক্ষরিত/নথিভুক্ত সিদ্ধান্ত। |

## সাত দিনের কাজের ক্রম

| দিন | একসঙ্গে চলা কাজ | দিনের শেষে অন্য সদস্য যা পরীক্ষা করবেন |
| --- | --- | --- |
| **১ · ২৬ নভে** | Nafisha কর্মকর্তার সঙ্গে উচ্চশিক্ষার একটি আবেদনধরন, manual baseline ও reviewer ঠিক করবেন। Farhan সম্পূর্ণ, অসম্পূর্ণ ও পরস্পরবিরোধী তিনটি কাল্পনিক আবেদন লিখবেন। Akram permission ও data flow আঁকবেন। Mehedi staging তুলবেন। Sojib ছয় নথি ও পুরোনো failure পুনরুৎপাদন করবেন। | একটি বাস্তব PDF তার hash দিয়ে খোলে, একটি প্রশ্নের trace পাওয়া যায়। Reviewer, hardware, model budget, latency লক্ষ্য ও অমীমাংসিত dependency লিখিত থাকে। |
| **২ · ২৭ নভে** | Akram session/resource contract দেবেন। Mehedi login ও citation UI যুক্ত করবেন। Farhan fixtures দিয়ে case API শুরু করবেন। Nafisha মূল নথি ও page mapping দেবেন এবং স্বাধীন পরীক্ষার প্রশ্ন reviewer-এর কাছে রাখবেন। Sojib dev প্রশ্নে সঠিক পৃষ্ঠা সরাসরি দিয়ে উত্তর পরীক্ষা করবেন ও প্রতিটি ধাপের সময় মাপবেন। | দুই account দিয়ে অনুমোদিত PDF খোলা এবং নিষিদ্ধ resource প্রত্যাখ্যান। Case contract দিয়ে Mehedi UI ও Farhan API স্বাধীনভাবে পরীক্ষা করতে পারেন। |
| **৩ · ২৮ নভে** | Akram স্থায়ী PDF ও case migration staging-এ তুলবেন। Farhan তারিখভিত্তিক checklist ও summary দেবেন। Sojib একটি ছোট ও একটি শক্তিশালী generator তুলনা করবেন। Nafisha সংখ্যা, ব্যতিক্রম ও edition যাচাই করবেন। Mehedi draft ও citation একই view-তে দেখাবেন। | Release candidate-এর প্রথম পূর্ণ flow-তে কাল্পনিক আবেদনের ঘাটতি ও তার উৎস খুলে দেখা যায়। Database/worker restart-এর পর draft ও PDF মেলে। |
| **৪ · ২৯ নভে** | Farhan verified amendment diff, নোট সম্পাদনা ও review transition যুক্ত করবেন। Akram duplicate submit ও concurrent edit পরীক্ষা করবেন। Sojib dev ফল দিয়ে model/prompt/index স্থির করবেন। Mehedi review/export ও failure states যুক্ত করবেন। | দ্বিতীয় reviewer নোট ফেরত দেবেন। সংশোধিত version আবার জমা দিলে পুরোনো approval প্রযোজ্য হবে না। Nafisha অপরিচিত প্রশ্ন খোলার আগে candidate SHA লিখবেন। |
| **৫ · ৩০ নভে** | Feature freeze। Nafisha ও পৃথক reviewer স্থির build-এ blind evaluation শুরু করবেন। Sojib isolated answer runner চালাবেন। Mehedi load test করবেন। Akram ও Farhan permission, storage, audit ও case regression চালাবেন। | API → PDF → review → export-এর trace, actual বনাম expected, latency ও failures জমা। ফলের পাশে সংশ্লিষ্ট case/commit থাকবে। |
| **৬ · ১ ডিসে** | Mehedi ও Akram backup থেকে আলাদা staging restore ও rollback করবেন। Nafisha দুই কর্মকর্তাকে দিয়ে নির্দেশনা ছাড়া মূল কাজটি করাবেন। Sojib release gate চালাবেন। Farhan ও সংশ্লিষ্ট owner blocking bug ঠিক করবেন। | প্রত্যেক blocker-এর owner ও retest ফল থাকবে। Candidate বদলালে সংশ্লিষ্ট benchmark/review আবার করতে হবে। দেখা প্রশ্ন পরের স্বাধীন পরীক্ষায় পুনর্ব্যবহার করা যাবে না। |
| **৭ · ২ ডিসে** | Mehedi fresh login দিয়ে rehearsal চালাবেন। সরকারি যাচাইকারীরা নিজেরা তিনটি scenario বাছবেন। Farhan evidence export দেবেন, Sojib ও Akram quality/operations ফল বোঝাবেন, Nafisha সিদ্ধান্ত ও অসম্পূর্ণতা নথিভুক্ত করবেন। | একই build-এর evidence pack, খোলা issue ও release decision জমা। Quality বা access gate ব্যর্থ হলে সীমিত evidence-viewer demonstration চালানো যাবে। Production promotion স্থগিত থাকবে। |

## যে স্থাপত্য পরিবর্তনগুলো কাজে লাগবে

1. **পরিচয় ও তথ্যের সীমা।** Next.js → FastAPI → private MCP → PostgreSQL/pgvector পথেই Akram authenticated identity ও office/resource scope বহন করবেন। Model-এ পাঠানোর আগেই অনুমতি যাচাই হবে। Demo-তে public policy ও synthetic case ব্যবহার হবে। বাস্তব case চালুর আগে ministry-approved hosting, identity ও inference/data-egress সিদ্ধান্ত প্রয়োজন।
2. **PDF ও version।** Akram বিদ্যমান PDF reader-এর পেছনে versioned private storage বসাবেন। PDF hash, reviewed-text hash, page map ও index ID একসঙ্গে pin করবেন। Copy শেষে byte/hash ও page count মেলাবেন। পুরোনো সংস্করণের citation আগের PDF-ই খুলবে। Mehedi staging-এ authorised range request ও প্রথম পৃষ্ঠা খোলার সময় মাপবেন। Acquisition/OCR/index build বিদ্যমান worker-এ চলবে, download শেষে document review queue-তে যাবে।
3. **Case ও human review।** Farhan-এর case, source-linked fact, rule version, draft revision ও review event একটিমাত্র PostgreSQL transaction-এ প্রয়োজনমতো লিখবেন। Akram Alembic migration ও permission review করবেন। Draft → submitted → returned/reviewed transition-এ actor, revision ও সময় ধরবেন। নিজের draft review বন্ধ, duplicate submit idempotent, stale edit প্রত্যাখ্যাত হবে। Metadata-only audit chain ও আলাদা anchor দিয়ে Mehedi restore-এর পরে integrity যাচাই করবেন।
4. **বদলটি ফেরানো যায় কি না।** Shared database-এ `0005` দেওয়ার আগে Akram staging-এ `0004/0005` compatibility bridge-এর deployed marker ও backup যাচাই করবেন। এরপর candidate migration, smoke, পুরোনো compatible build-এ rollback ও আবার PDF/ask চালাবেন। নতুন case migration-ও আগের build-এর সঙ্গে rehearsal পেরোবে। Model/index বদলালে আলাদা index build ও validation শেষে atomically activate করবেন। [Rollout runbook](docs/guideline/phase1-runbook.md)

## মডেলের মান ও সাড়া দেওয়ার সময়

**Sojib-এর পরীক্ষার ক্রম।** প্রথমে dev split-এ একই প্রশ্ন, উৎস ও decoding budget রেখে শুধু একটি জিনিস বদলাবেন। (১) ভুল পৃষ্ঠা পেলে page-preserving baseline-এর পাশে ধারা/উপধারা ও table heading ধরে chunk পরীক্ষা করবেন। (২) পৃষ্ঠা ঠিক, উত্তর ভুল হলে ছোট evidence context, exact quote, শর্ত/ব্যতিক্রমসহ structured answer দিন। Pinned 3B-এর সঙ্গে hardware-এ চলা একটি শক্তিশালী বাংলা/ইংরেজি candidate তুলনা করুন। (৩) Hybrid ও ১০ candidate/২৫৬-token reranker তুলনা করুন। Reranking ব্যয়বহুল হলে শুধু অনিশ্চিত retrieval-এ চালানোর নিয়ম dev-এ পরীক্ষা করে freeze করুন। প্রতিটি variant-এ quote, সংখ্যা ও claim validation একই থাকবে। পুরোনো v3 test-এর ফল দিয়ে prompt tune করবেন না।

**কী মাপতে হবে।** একই hardware, corpus/index, prompt/model digest, build ও concurrency লিখুন। প্রতি ভাষায় expected-page recall@5, answerable প্রশ্নে validated answer coverage, মানুষের বিচারে সম্পূর্ণ সঠিক উত্তর, wrong-clause ও unsupported প্রশ্নে ভুল আত্মবিশ্বাসী উত্তর numerator/denominator-সহ দিন। Missing condition-ও ভুল ধরুন। আলাদা holdout-এ দুই ভাষা, amendment, উত্তরহীন ও ambiguous প্রশ্ন রাখুন। অনুবাদজোড়া একই split-এ থাকবে। Nafisha নতুন dataset version ও reviewer identity/সময়/hash সংরক্ষণ করবেন। অসম্পূর্ণ run-এর timeout, failure ও unrun সংখ্যা দৃশ্যমান থাকবে।

**কোথায় সময় যাচ্ছে।** একই trace-এ Mehedi ও Sojib API/MCP, DB, query embedding, rerank, generation, validation ও PDF delivery সময় মাপবেন। সংরক্ষিত শেষ local run-এ retrieval p95 ছিল lexical ৪৪ ms, hybrid ৫৫০ ms, reranker ১৩,২৭৫ ms। একই সময়ে অন্য কাজ চলেছিল। Staging-এ আগে contention ছাড়া cold/warm baseline নিন, পরে পাঁচ concurrent officer-এর পর্যায় নিন। সবচেয়ে ধীর ধাপ অনুযায়ী একবারে একটি পরিবর্তন করুন। যেমন generation ধীর হলে evidence/token budget ছোট করুন, DB ধীর হলে Akram query plan দেখবেন, model startup ধীর হলে warm worker ও bounded queue ব্যবহার করুন। Evidence শূন্য হলে শূন্য generation call। Timeout ও overload-এর আলাদা ফল UI-তে যাবে।

**প্রস্তাবিত pilot লক্ষ্য।** পাঁচ concurrent user-এ অন্তত ১০০টি representative warm request; বাংলা/ইংরেজি, document filter, উত্তরহীন প্রশ্ন ও uncached PDF অন্তর্ভুক্ত করুন। Search p95 ≤ ২ সেকেন্ড, সম্পূর্ণ যাচাইকৃত answer p95 ≤ ১২ সেকেন্ড, PDF প্রথম পৃষ্ঠা p95 ≤ ৩ সেকেন্ড, technical error ≤ ১%। প্রতি route-এর sample count, p50/p95, cold-start সময়, timeout ও throughput দিন। এগুলো সাত দিনের লক্ষ্য। কোনো variant দ্রুত হলেও ভাষাভিত্তিক quality gate হারালে সেটি চালু করবেন না।

## ফাইনালে কীভাবে যাচাই হবে

- **উত্তর ও উৎস — Sojib + Nafisha।** Isolated DB ও local model বা dedicated evaluation quota দিয়ে `eval:phase1:validate` → `compare` → answer-producing `smoke` → hash-bound `review` → `release` চালান। একই candidate-এর নতুন report path ব্যবহার করুন। Gate অনুযায়ী সামগ্রিক ও বাংলা/ইংরেজি recall ≥ ৯০%, test-এ উভয় ভাষায় ≥ ৯০%, answerable coverage ≥ ৯০%, false-confident rate ≤ ১%। Independent unseen holdout, পূর্ণ human label/answer review, valid citations ও শূন্য failed row প্রয়োজন। [সঠিক command ও arguments](docs/guideline/phase1-runbook.md), [gate implementation](eval/phase1.py)
- **কর্মকর্তার তিনটি কাজ — Nafisha + Farhan।** (১) বাংলা প্রশ্নের শর্ত ও ব্যতিক্রম মূল PDF-এ দেখান। (২) MOPA-001/002-এর যাচাইকৃত পরিবর্তন ও দুই page reference দেখে synthetic আবেদনের তারিখভিত্তিক checklist তৈরি করুন। তারিখ/প্রযোজ্যতা অনিশ্চিত হলে reviewer-এর সিদ্ধান্ত চান। (৩) তথ্যহীন আবেদনে নির্দিষ্ট ঘাটতি দেখিয়ে draft ফেরত দিন, correction-এর পরে নতুন revision ও evidence export মিলিয়ে নিন। দুই কর্মকর্তার completion, manual বনাম assisted সময়, ভুল ও feedback লিখুন। অংশগ্রহণ না হলে ফল pending থাকবে। [Session form](docs/product/user-validation-bn.md)
- **অধিকার ও recovery — Akram + Mehedi।** Direct API/PDF/MCP-তে অনুমতিহীন access প্রত্যাখ্যান, expired session, model outage, worker restart, duplicate submit ও restore-এর পরে hash/audit যাচাই করুন। Logs-এ raw আবেদন, token বা ব্যক্তিগত তথ্য থাকবে না। অন্য সদস্য একই tag থেকে `corpus:status`, `demo:check`, PostgreSQL integration, backend/web tests, lint, typecheck ও production build চালাবেন। Skips-এর কারণ লিখবেন।
- **হস্তান্তর — Mehedi।** এক জায়গায় staging build SHA, corpus/model/index/rule versions, reviewer-এর জন্য test accounts পাওয়ার পদ্ধতি, তিনটি task, প্রত্যাশিত page, trace IDs, review ও load report, restore ফল ও known issues দিন। Reviewer একটি নতুন প্রশ্নও করতে পারবেন। প্রতিটি pilot feature-এর পাশে owner, pass/fail/pending এবং evidence link থাকবে। সরকারি মতামত ও প্রকৌশল release decision আলাদাভাবে নথিভুক্ত করুন।

## সরকারি production roadmap থেকে দলের দায়িত্ব

২৭ নভেম্বরের পর্যালোচনায় roadmap-এর Phase 0–12 একই উচ্চশিক্ষা আবেদন ধরে বরাদ্দ করা হয়েছে। চূড়ান্ত সপ্তাহে প্রকাশ্য নথি ও কাল্পনিক case দিয়ে নিচের প্রমাণগুলো সংগ্রহ করবেন। শাখার process owner, ICT দায়িত্বপ্রাপ্ত ব্যক্তি ও তথ্যের custodian-এর নাম এবং তাঁদের সিদ্ধান্ত Nafisha লিখবেন। আনুষ্ঠানিক সিদ্ধান্তের অপেক্ষায় থাকা ঘরে `pending` থাকবে। [মূল roadmap, ধাপ, নির্ভরতা ও গ্রহণযোগ্যতার শর্ত](docs/product/government-production-roadmap-bn.md)

| ধাপ ও সময় | দায়িত্ব ও হস্তান্তর | যাচাইকারী কী দেখতে পাবেন |
| --- | --- | --- |
| **Phase 0 · দিন ১–২ · কাজের পরিধি** | **Nafisha** শাখা কর্মকর্তার সঙ্গে এক পাতায় আবেদনের ধরন, বর্তমান ধাপ, কোন পর্যায়ে কত সময়/সংশোধন লাগে, তথ্য ব্যবহারের অনুমতি ও চূড়ান্ত সিদ্ধান্তদাতার ভূমিকা লিখবেন। **Farhan** এই ধাপগুলো তিনটি fixture-এর সঙ্গে মেলাবেন। | বর্তমান পদ্ধতির একটি মাপা baseline এবং GEMS/ডি-নথিতে কর্মকর্তা ইতিমধ্যে কোন কাজ করতে পারেন তার তারিখসহ নোট। বৃহত্তর চাহিদা যাচাইয়ে ৩–৫ জন ব্যবহারকারীর লক্ষ্য থাকবে। ফাইনালের দুই session-এর ফল আলাদাভাবে গণনা হবে। |
| **Phase 1 ও 10 · দিন ২–৫ · মডেলের মান ও তথ্য পাঠানোর নিয়ম** | **Sojib** একই build-এ ভুল একক, বাংলা সংখ্যা, বানানো উদ্ধৃতি ও অপ্রাসঙ্গিক passage-এর ফল নেবেন। মডেলের সংস্করণ, লাইসেন্স, প্রতি উত্তরে token, সময় ও খরচ এক পাতায় দেবেন। **Akram** public/internal/restricted ও অজ্ঞাত শ্রেণির জন্য কোন provider অনুমোদিত তা নথিভুক্ত করবেন। | কাল্পনিক restricted ও অজ্ঞাত শ্রেণির request-এ বাইরের provider call-এর সংখ্যা শূন্য। Model বন্ধ করলে অনুমোদিত evidence খুলবে। বাস্তব case ব্যবহারের আগে custodian-এর অনুমোদিত data-flow ও private inference capacity report লাগবে। |
| **Phase 2–3 · দিন ২–৬ · পরিচয় ও স্থায়ী নথি** | **Akram** office, role ও document grant ধরে permission matrix দেবেন। Migration ও runtime account পৃথক রাখবেন। **Mehedi** দুই দপ্তরের staging account দিয়ে একই connection pool, PDF/page cache, worker ও export পরীক্ষা করবেন। | এক দপ্তরের request-এর পরে অন্য দপ্তরের session-এ তার তথ্য ফেরে কি না এবং grant প্রত্যাহারের পরে পুরোনো access বন্ধ হয় কি না দেখা যাবে। Restore manifest-এ PDF object version, hash, page map ও reviewer থাকবে। বাস্তব rollout-এর আগে প্রতিষ্ঠানের SSO/MFA ও account revocation যাচাই করতে হবে। |
| **Phase 4–6 · দিন ২–৪ · প্রযোজ্য নীতি, তথ্য ও নিয়ম** | **Nafisha** MOPA-001/002 থেকে একটি ধারার জারি, প্রকাশ ও কার্যকর হওয়ার তারিখ এবং উৎস যাচাই করবেন। **Farhan** সিস্টেমে তথ্য নথিভুক্তির সময়, কাঁচা ও স্বাভাবিকীকৃত field value, source page, কর্মকর্তা কী সংশোধন করেছেন এবং ব্যবহৃত rule version সংরক্ষণ করবেন। **Sojib** extraction-এর ভুল field চিহ্নিত করবেন। | সংশোধনীর আগে/পরে, অজানা তারিখ, বিরোধপূর্ণ সংযুক্তি ও ব্যতিক্রমে প্রত্যাশিত ফলের পাশে actual ফল থাকবে। Checklist-এ শর্ত পূরণ, অপূর্ণ, তথ্য অপর্যাপ্ত ও বিশেষজ্ঞের ব্যাখ্যা প্রয়োজন বোঝা যাবে। Reviewer-এর sign-off-সহ critical fixture-এ ভুল pass/fail শূন্য হওয়া চাই। |
| **Phase 7 · দিন ৪–৬ · review ও প্রমাণপত্র** | **Farhan** case-এর facts, rule ও document version, quote, draft hash, পরিবর্তন, reviewer ও সময় evidence pack-এ রাখবেন। **Mehedi** সেই revision-টি UI থেকে export করাবেন। **Akram** সংরক্ষিত audit checkpoint দিয়ে pack যাচাই করবেন। | Reviewer বদল বা worker restart-এর পরে দ্বিতীয় কর্মকর্তা একই সংরক্ষিত revision উদ্ধার করতে পারবেন। আগের revision-এর review ও সংশোধিত draft দুটিই শনাক্ত করা যাবে। |
| **Phase 11 · দিন ৫–৭ · পরিচালনা** | **Mehedi** queue delay, stale corpus, timeout ও model rejection-এর alert এবং incident হলে কার সঙ্গে যোগাযোগ করতে হবে তা runbook-এ দেবেন। **Akram** backup থেকে database, object, model/rule metadata, audit anchor ও key recovery একসঙ্গে পরীক্ষা করবেন। | Restore-এ বাস্তবে কত সময় লেগেছে ও সর্বশেষ কত সময়ের তথ্য উদ্ধার হয়েছে, দুই মাপই থাকবে। বাংলা screen reader, ধীর নেটওয়ার্ক ও মাঝপথে বিচ্ছিন্ন হলে কাজ আবার শুরু করার ফল থাকবে। পরবর্তী rollout-এর জন্য স্বাধীন security review ও গুরুতর findings-এর নিষ্পত্তির owner থাকবেন। |
| **Phase 12 · দিন ৬–৭ · pilot ও বাজেট** | **Nafisha** manual ও assisted case-এর সময়, missed condition, correction এবং draft সম্পাদনার শ্রম তুলনা করবেন। **Mehedi** hosting/support, **Sojib** inference এবং **Farhan** data/rule রক্ষণাবেক্ষণের খরচ দেবেন। **Akram** hosting, retention ও provider বদলালে data export-এর পদ্ধতি যুক্ত করবেন। | যাচাইকারীর প্যাকেটে scope, counterpart, অনুমতি, সম্পন্ন case-পিছু খরচ, বার্ষিক মোট ব্যয়ের অনুমান ও তার ভিত্তি থাকবে। Shadow pilot শুরুর আগে সরকারি owner সময়কাল, stop criteria ও support budget ঠিক করবেন। সহায়তা লেগেছে বা শেষ হয়নি এমন case-ও ফলাফলে থাকবে। |

**বড় pilot-এর জন্য প্রস্তাবিত মাপকাঠি।** এই সপ্তাহের পাঁচ-user load test ও v3-এর ৬৮টি case প্রাথমিক প্রমাণ। পরবর্তী বিনিয়োগের সিদ্ধান্তের আগে নিচের লক্ষ্যগুলো শাখা ও ICT owner-এর সঙ্গে স্থির করতে হবে। [Roadmap-এর গ্রহণযোগ্যতার মাপকাঠি ও বাজেটের ভিত্তি](docs/product/government-production-roadmap-bn.md)

- **Nafisha ও Sojib** অন্তত ৩০০টি reviewed প্রশ্ন/case-check প্রস্তুত করবেন, যার অন্তত ২০% উত্তরহীন বা তথ্য-অপর্যাপ্ত। প্রকাশিত citation-এর যান্ত্রিক যাচাইয়ে লক্ষ্য ১০০%, স্বাধীন reviewer-এর বিচারে উত্তরযোগ্য প্রশ্নে গ্রহণযোগ্য উত্তর অন্তত ৯০%। ভুল আত্মবিশ্বাসী উত্তরের হারের সঙ্গে sample size ও confidence interval দেবেন।
- **Mehedi ও Akram** ২৫ concurrent user-এ warm metadata/page text ও পূর্ণ AI উত্তরের p95 যথাক্রমে ≤২ ও ≤১৫ সেকেন্ড মাপবেন। প্রস্তাবিত মাসিক availability controlled pilot-এ ৯৯.৫%, limited production-এ ৯৯.৯%। Recovery drill-এ লক্ষ্য সর্বোচ্চ ১৫ মিনিটের data loss (RPO) ও ৪ ঘণ্টায় service recovery (RTO)।
- **Nafisha ও Farhan** সমমানের case-এ প্রচলিত পদ্ধতি, অনুমতি থাকলে প্রতিষ্ঠানের general AI, এবং GovCopilot-এর ফল তুলনা করবেন। যাচাইয়ের প্রশ্ন হবে median প্রস্তুতির সময় অন্তত ২৫% কমে কি না এবং ভুল বা reviewer-এর সম্পাদনা বাড়ে কি না। সময় সাশ্রয় ও আর্থিক সাশ্রয়ের হিসাব পৃথক থাকবে।

## সাত দিনের পরও যে feature-গুলোর মালিক থাকবে

| Feature | এই সপ্তাহে যাচাইযোগ্য অংশ | পূর্ণ ব্যবহারের আগে পরের কাজ ও মালিক |
| --- | --- | --- |
| RTI ও PII | Mehedi ও Nafisha synthetic text-এ বিদ্যমান preview ও human-review নির্দেশনা পরীক্ষা করবেন। | Akram private vault, retention ও access; Farhan case/deadline logic এবং সত্যিকারের PDF redaction; Nafisha অনুমোদিত নিয়ম ও exported PDF-তে গোপন তথ্য পুনরুদ্ধার করা যায় কি না যাচাই করবেন। |
| Phase 8 · Source refresh ও সংশোধনীর প্রভাব | Nafisha একটি যাচাইকৃত amendment pair, একটি প্রভাবিত pending case ও একটি অপ্রভাবিত case-এর প্রত্যাশিত ফল দেবেন। | Farhan অনুমোদিত পরিবর্তন থেকে নতুন evaluation draft করবেন। Akram outbox-এ duplicate notification ঠেকাবেন। Mehedi পরিবর্তিত ধারাসহ review queue দেখাবেন। Nafisha আলাদা case-এ precision/recall মাপবেন এবং নিষ্পত্তি হওয়া case-এর সিদ্ধান্ত অক্ষত আছে কি না মিলিয়ে দেখবেন। |
| Phase 9 · সরকারি integration | Farhan কাল্পনিক case দিয়ে CSV/file field mapping ও provenance দেখাবেন। | লিখিত data-sharing অনুমতি ও sandbox পেলে Akram scoped read-only adapter যুক্ত করবেন। Farhan duplicate, out-of-order ও partial delivery-এর পরে reconciliation পরীক্ষা করবেন। Mehedi imported record-এর উৎস/সময় দেখাবেন। Nafisha counterpart-এর sandbox acceptance সংগ্রহ করবেন। বাহ্যিক write চালুর জন্য দায়িত্বপ্রাপ্ত কর্মকর্তার স্পষ্ট অনুমোদন লাগবে। |
| Workload prediction ও legislative drafting | ফাইনালের feature তালিকায় গবেষণার অবস্থা দেখানো হবে। | Nafisha অনুমোদিত ঐতিহাসিক data ও বিশেষজ্ঞ reviewer সংগ্রহ করবেন। Sojib prediction backtest, Farhan evidence-linked drafting prototype, Mehedi reviewer UI দেবেন। [পূর্ণ সরকারি production roadmap](docs/product/government-production-roadmap-bn.md) |

---

<details>
<summary>৭ নভেম্বরের পূর্ববর্তী বরাদ্দ ও তৎকালীন প্রমাণ (আর্কাইভ)</summary>

## পাঁচজনের পূর্ববর্তী কাজের পরিকল্পনা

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

</details>
