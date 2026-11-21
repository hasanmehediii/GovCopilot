# GovCopilot / ধারা: সরকারি পর্যায়ের production system তৈরির roadmap

**তারিখ:** ২০ নভেম্বর ২০২৬ · **অবস্থা:** প্রস্তাবিত product ও engineering roadmap

**প্রস্তাবিত প্রথম প্রতিষ্ঠান:** জনপ্রশাসন মন্ত্রণালয়ের একটি প্রশাসন/প্রশিক্ষণ শাখা। এই নির্বাচন এখনো সংশ্লিষ্ট প্রতিষ্ঠানের সম্মতিতে নিশ্চিত হয়নি।

**প্রথম কাজের প্রস্তাব:** প্রশিক্ষণ বা উচ্চশিক্ষাসংক্রান্ত একটি নির্দিষ্ট ধরনের আবেদনের নীতিভিত্তিক প্রাথমিক যাচাই, ঘাটতি শনাক্তকরণ এবং উৎসসহ নোট প্রস্তুতি। Phase 0-তে একটি আবেদনধরন, কাজের প্রকৃত মালিক এবং সিদ্ধান্তদাতা নির্ধারণ করতে হবে।

**অর্থায়নের লক্ষ্য:** সরকারি বাজেটে বিবেচনাযোগ্য, প্রমাণভিত্তিক প্রকল্প প্রস্তাব প্রস্তুত করা। এই নথি অর্থায়ন অনুমোদন, সরকারি চাহিদা নিশ্চিতকরণ বা production certification-এর প্রমাণ নয়। সব সংখ্যাগত লক্ষ্য প্রস্তাবিত; baseline ও প্রতিষ্ঠানের সম্মতি অনুযায়ী সংশোধনযোগ্য।

## 1. আমরা কোন ফল তৈরি করতে চাই

একজন দায়িত্বপ্রাপ্ত কর্মকর্তা একটি আবেদন ও অনুমোদিত সংযুক্তি নিয়ে কাজ শুরু করবেন। সিস্টেম দেখাবে:

1. আবেদনের প্রাসঙ্গিক তথ্য এবং প্রতিটি তথ্য কোন পৃষ্ঠা থেকে এসেছে।
2. নির্বাচিত ঘটনার তারিখে কোন নীতি, সংশোধনী ও অনুমোদিত নিয়ম প্রযোজ্য।
3. কোন শর্ত যাচাই হয়েছে, কোনটি মেলেনি এবং কোনটির জন্য তথ্য অপর্যাপ্ত।
4. কোথায় সংযুক্তির তথ্য পরস্পরবিরোধী বা মানুষের ব্যাখ্যা প্রয়োজন।
5. উৎসসহ সম্পাদনাযোগ্য নোট ও প্রয়োজনীয় কাগজপত্রের তালিকা।
6. কে কী সংশোধন করেছেন, কোন সংস্করণ পর্যালোচিত হয়েছে এবং কে চূড়ান্ত সিদ্ধান্ত দিয়েছেন।
7. পরবর্তী নীতিসংশোধনীতে কোন চলমান আবেদন পুনঃপর্যালোচনা প্রয়োজন হতে পারে।

**Product success:** কর্মকর্তা একটি নির্দিষ্ট কাজ কম সময়ে এবং কম সংশোধনে শেষ করতে পারবেন; সিদ্ধান্তের ভিত্তি অন্য কর্মকর্তা পরে যাচাই করতে পারবেন।

**সীমা:** AI আবেদন অনুমোদন/প্রত্যাখ্যান করবে না, সরকারি রেকর্ডের সত্যতা নিজে ঘোষণা করবে না এবং আইনগত কর্তৃত্বের দ্বন্দ্ব নিজে নিষ্পত্তি করবে না।

### 1.1 বিদ্যমান সরকারি ব্যবস্থার সঙ্গে অবস্থান

সরকারি কর্মচারী ব্যবস্থাপনায় [GEMS](https://www.gems.gov.bd/) বিদ্যমান। a2i-এর [ডি-নথির বিবরণে](https://a2i.gov.bd/pages/static-pages/6922e124933eb65569e2a7d0) AI ও OCR ব্যবহারের কথাও আছে। তাই file tracking, login বা OCR-কে একক প্রধান উদ্ভাবন হিসেবে উপস্থাপন করা হবে না।

প্রস্তাবিত স্বাতন্ত্র্য হলো **নির্দিষ্ট ঘটনার জন্য প্রযোজ্য নীতি, উৎস-সংযুক্ত তথ্য, পরীক্ষাযোগ্য নিয়ম এবং সিদ্ধান্তের সম্পূর্ণ প্রমাণ একত্র করা**। বিদ্যমান ব্যবস্থায় এই সক্ষমতার কতটা আছে তা Phase 0-তে যাচাই করতে হবে। API access, SSO integration বা সরকারি data sharing আগে থেকেই পাওয়া যাবে ধরে নেওয়া যাবে না।

## 2. বর্তমান কোডে কী আছে, আর কী নেই

| অংশ | বর্তমান ভিত্তি | Production-এর জন্য প্রয়োজন |
| --- | --- | --- |
| ওয়েব ও API | Next.js interface, same-origin proxy, FastAPI | authenticated workspace, access control, reliability ও accessibility যাচাই |
| প্রশ্নোত্তর | দুই ধাপের LangGraph workflow; MCP দিয়ে retrieval; Groq/Ollama generation | authorization-aware retrieval, case context, durable state ও নিরাপদ failure handling |
| অনুসন্ধান | PostgreSQL full-text; optional BGE-M3/pgvector/RRF code | বাংলা/ইংরেজি benchmark; approved corpus-এ hybrid search ও reranker-এর প্রভাব মাপা |
| বর্তমান demo configuration | Groq answer provider; embeddings ও acquisition jobs বন্ধ | শ্রেণিভিত্তিক model routing; অনুমোদিত private inference ও managed worker |
| ডেটা | Document metadata, page chunks, audit events ও SQL acquisition queue | document versions, policy clauses, rule versions, case facts, reviews ও outbox |
| মূল PDF | server-এর `data/raw` থেকে পড়া ও hash যাচাই | durable private object storage, authorized streaming ও lifecycle policy |
| source approval | source register, approved/verified flag, PDF/text hash checks | দায়িত্বপ্রাপ্ত reviewer-এর পরিচয়, attestation, authority ও approval history |
| citation যাচাই | quote match, number ও claim-এর heuristic checks | স্বাধীন answer-quality evaluation, diagnostic reason codes এবং release gates |
| audit | metadata hash chain এবং পৃথক local anchor | durable independent anchor, actor identity, retention ও recovery verification |
| ব্যবহারকারীর পরিচয় | পূর্ণ login/RBAC নেই | SSO/OIDC, MFA ও server-side authorization |
| আবেদন যাচাই/অনুমোদন | পূর্ণ workflow নেই | case state machine, reviewer assignment, separation of duties |
| hosting | Render Free configuration; ephemeral local files | অনুমোদিত স্থায়ী hosting, monitoring, backups ও disaster recovery |

কোডের সূত্র: [models](../../services/common/models.py), [retriever](../../services/rag/retriever.py), [generator](../../services/rag/generator.py), [workflow](../../apps/api/app/agents/compliance_graph.py), [PDF reader](../../services/common/source_files.py), [hosted startup](../../services/ops/hosted_demo.py), [Render config](../../render.yaml)।

**সতর্ক পার্থক্য:** register-এ `approved` থাকা এবং সংশ্লিষ্ট নীতির ব্যাখ্যা domain expert দ্বারা আনুষ্ঠানিকভাবে অনুমোদিত হওয়া এক বিষয় নয়। বিদ্যমান review evidence পরীক্ষা করে নতুন governance প্রক্রিয়ায় আনতে হবে।

## 3. লক্ষ্য architecture এবং প্রযুক্তি নির্বাচনের নিয়ম

```mermaid
flowchart TD
    Officer[কর্মকর্তা ও পর্যালোচক] --> Web[Next.js workspace]
    Web --> Identity[OIDC / প্রতিষ্ঠানের অনুমোদিত পরিচয় ব্যবস্থা]
    Web --> API[FastAPI: পরিচয় ও অনুমতি যাচাই]
    API --> Cases[Case service: অবস্থা ও পর্যালোচনা]
    Cases --> Flow[LangGraph: নির্দিষ্ট ও স্থায়ী workflow]
    Flow --> MCP[MCP: সীমিত ও অনুমতিনির্ভর tools]
    MCP --> Retrieval[তারিখ ও অনুমতি অনুযায়ী retrieval]
    Retrieval --> PG[(PostgreSQL + pgvector)]
    Flow --> Rules[সংস্করণযুক্ত deterministic rules]
    Flow --> Model[Data policy অনুযায়ী inference gateway]
    Flow --> Evidence[উৎস যাচাই ও প্রমাণপত্র]
    API --> Objects[(Private object storage)]
    Worker[আলাদা ingestion / OCR worker] --> Objects
    Worker --> PG
    Evidence --> Reviewer[মানুষের পর্যালোচনা ও সিদ্ধান্ত]
    Reviewer --> Audit[Audit events + স্বাধীন সংরক্ষিত anchor]
    API --> Telemetry[PII বাদ দেওয়া metrics / traces / logs]
```

- বিদ্যমান Next.js, FastAPI, SQLAlchemy, Alembic, Psycopg ও LangGraph ভিত্তি বজায় রাখতে হবে।
- প্রথমে পরিষ্কার module boundary ও আলাদা worker; শুধু presentation-এর জন্য microservices তৈরি করা হবে না।
- PostgreSQL-এ নথির সম্পর্ক ও সময়ভিত্তিক policy graph দিয়ে শুরু; graph database কেবল measured query/scale প্রয়োজন হলে।
- Redis শুধু justified cache/rate-limit কাজে; authoritative case state, approval ও durable jobs PostgreSQL-এ থাকবে।
- model provider, embedding model, reranker ও storage adapter পরিবর্তনযোগ্য হবে। Lockfile ও compatibility tests দিয়ে নির্দিষ্ট dependency version pin করতে হবে।
- Docker image দিয়ে শুরু; প্রয়োজন ও পরিচালনক্ষমতা প্রমাণ ছাড়া Kubernetes বাধ্যতামূলক করা হবে না।
- বর্তমান Neon/Groq/Vercel/Render demo থেকে production hosting-এর সিদ্ধান্ত আলাদা; sensitive data-র অনুমোদিত অবস্থান ও egress policy অনুযায়ী নির্বাচন করতে হবে।

## 4. বাস্তবায়নের ক্রম ও gates

| ক্রম | কাজ | মূল dependency | পরের ধাপে যাওয়ার প্রমাণ |
| --- | --- | --- | --- |
| 0 | দপ্তরের সমস্যা, workflow ও data access নিশ্চিত করা | দায়িত্বপ্রাপ্ত সরকারি counterpart | নির্দিষ্ট scope, baseline ও acceptance owner |
| 1 | বর্তমান Q&A ও evaluation শক্ত করা | Phase 0-এর নমুনা প্রশ্ন | reviewed regression benchmark |
| 2 | পরিচয়, অনুমতি ও data classification | অনুমোদিত data policy | isolation ও egress পরীক্ষায় পাস |
| 3 | স্থায়ী document storage ও versioning | Phase 2 | checked restore, authorized PDF access |
| 4 | তারিখ ও সংস্করণ অনুযায়ী policy retrieval | Phase 1–3 | expert-reviewed applicability tests |
| 5 | case intake ও তথ্য extraction | Phase 2–4 | source-linked verified facts |
| 6 | নিয়মভিত্তিক checklist ও যাচাই | Phase 4–5 | rule tests ও reviewer sign-off |
| 7 | নোট, review ও decision evidence | Phase 5–6 | সম্পূর্ণ case rehearsal |
| 8 | সংশোধনীর প্রভাব বিশ্লেষণ | Phase 4, 6–7 | affected-case evaluation |
| 9 | বিদ্যমান ব্যবস্থার সঙ্গে সংযোগ | প্রয়োজনীয় চুক্তি ও access; Phase 2, 7 | sandbox contract ও duplicate/retry tests |
| 10 | নিরাপদ model deployment | Phase 1–2; private case data ব্যবহারের আগেই | local benchmark, egress ও capacity evidence |
| 11 | production operations ও independent assurance | আগের প্রযোজ্য gates | restore drill, load test, security review |
| 12 | নিয়ন্ত্রিত pilot, অর্থায়নের evidence ও rollout | নিরাপদ pilot-এর সব gate | ব্যবহারকারীর ফল ও কর্তৃপক্ষের অনুমোদন |

এই ক্রম dependency নির্দেশ করে। Security ও operations design প্রথম থেকেই চলবে; Phase 10-এর প্রস্তুতি Phase 2 থেকে শুরু হবে। Private case workflow চালুর জন্য শেষের phase number পর্যন্ত অপেক্ষা করে control যোগ করা যাবে না। নির্দিষ্ট সময়সীমা Phase 0 শেষে team capacity ও data access দেখে অনুমোদন করতে হবে।

## 5. Phase 0 — প্রকৃত ব্যবহারকারী, একটি কাজ ও baseline

**Feature/output:** একটি শাখার একটি আবেদনধরনের service map ও pilot charter।

**Technology:** বর্তমান interview form; version-controlled process map; anonymized/synthetic case fixtures; issue tracker।

**Process:**

1. কাজের মালিক, নিয়মের reviewer, ICT owner ও তথ্যের custodian নির্ধারণ।
2. অন্তত ৩–৫ জন ব্যবহারকারীর সঙ্গে exploratory session-এর লক্ষ্য নির্ধারণ; অংশগ্রহণ না হলে pending লেখা।
3. বর্তমান ধাপ, ব্যবহৃত নথি, নিয়মের অস্পষ্টতা, সংশোধনের কারণ ও সময় মাপা।
4. GEMS/ডি-নথি/প্রাসঙ্গিক ব্যবস্থায় কী আছে তা সংশ্লিষ্ট দলের সঙ্গে যাচাই।
5. প্রথম application subtype নির্বাচন; কোন তথ্য দেখা/সংরক্ষণ/বাইরে পাঠানো যাবে তা লিখিতভাবে নির্ধারণ।
6. সংবেদনশীল তথ্যের অনুমতি না পাওয়া পর্যন্ত public documents ও synthetic case ব্যবহার।

**Owner:** product lead + মনোনীত শাখা কর্মকর্তা + domain reviewer।

**Exit gate:** scope, counterpart, sample-access route ও baseline পরিমাপের পদ্ধতি নথিবদ্ধ। সাক্ষাৎকার বা সরকারি সমর্থন কল্পনা করে পূরণ করা যাবে না।

## 6. Phase 1 — বর্তমান ভিত্তিকে পরীক্ষাযোগ্য ও নির্ভরযোগ্য করা

**যাচাইয়ের অবস্থা (২১ নভেম্বর ২০২৬):** runtime/index/evaluation code এবং বাস্তব lexical/hybrid/reranker comparison আছে; Phase 1-এর exit gate এখনো পাস হয়নি। স্বাধীন human/domain label/answer review, unseen holdout, passing answer-quality evidence এবং deployed compatibility bridge যাচাই বাকি। [Follow-up evidence ও deployment বাধা](../status/phase1-followup-2026-11-20.md) দেখুন।

**পরবর্তী কাজ:** [Follow-up evidence](../status/phase1-followup-2026-11-20.md)-এ
corrected v3 labels-এর ৬৮টি AI review, quota-safe evaluation, verified compatibility
bridge এবং local model comparison-এর অগ্রগতি আছে। Human/domain sign-off পৃথক।

**Feature:** ভালো বাংলা/ইংরেজি retrieval, কার্যকর abstention, স্পষ্ট failure diagnostics ও reproducible benchmark।

**Technology:** বিদ্যমান pytest/eval tooling, PostgreSQL full-text + pgvector, BGE-M3 candidate, optional cross-encoder reranker, versioned golden set।

**Process:**

1. প্রতিটি approved document-এর source/page labels ও answerable/unanswerable প্রশ্ন review করা।
2. held-out evaluation-কে development prompt/examples থেকে আলাদা রাখা; একই নথি/সংশোধনীর leakage বিবেচনা করা।
3. lexical baseline-এর সঙ্গে hybrid এবং reranking তুলনা; উন্নতি প্রমাণিত হলেই default বদলানো।
4. embedding model/dimensions/version পাল্টালে নতুন index তৈরি ও controlled migration; incompatible vector একত্র না করা।
5. `not_found`, retrieval failure, model timeout ও citation failure আলাদা diagnostic code-এ মাপা; public response/log-এ sensitive text না রাখা।
6. invalid answer-এর জন্য ঐচ্ছিক সর্বোচ্চ একটি repair attempt একই evidence ও time budget-এর মধ্যে পরীক্ষা; citation check শিথিল করা যাবে না।
7. prompt injection, বানানো quote, বাংলা সংখ্যা, swapped units, ভুল document ID ও irrelevant evidence নিয়ে adversarial tests।

**Exit gate:** baseline report, failure taxonomy, model/prompt/index version এবং reviewer-approved release benchmark। Citation match মানেই সম্পূর্ণ উত্তর সঠিক—এমন দাবি করা যাবে না।

## 7. Phase 2 — পরিচয়, অনুমতি ও তথ্যের নিয়ন্ত্রণ

**Feature:** দায়িত্বভিত্তিক workspace এবং প্রতিটি request-এর server-side authorization।

**Technology:** প্রতিষ্ঠানের অনুমোদিত OIDC identity provider; self-hosted Keycloak একটি candidate; PostgreSQL RLS + application authorization; secret manager; TLS; MFA। [OIDC reference](https://www.keycloak.org/securing-apps/oidc-layers), [RLS reference](https://www.postgresql.org/docs/current/ddl-rowsecurity.html)।

**Process:**

1. অন্তত case officer, reviewer, policy curator, auditor ও platform operator-এর কাজ আলাদা করা।
2. প্রতিটি case/document-এর organization, department, classification ও access grant সংরক্ষণ।
3. UI, API, MCP tools, retrieval, object download, export, background job ও cache—সব পথে একই authorization context কার্যকর করা।
4. retrieval-এর আগে corpus access filter; response তৈরি হওয়ার পরে শুধু লুকিয়ে রাখা যথেষ্ট নয়।
5. RLS-bypass ক্ষমতাসম্পন্ন account দিয়ে runtime চালানো যাবে না; migration role আলাদা; transaction-local tenant context ও pooled-connection leakage test করা।
6. data class অনুযায়ী external model access allow/deny; অজানা classification-এ external egress বন্ধ রাখা।
7. case/document ID বদলে অন্য দপ্তরের তথ্য পাওয়া যায় কি না—negative tests চালানো।

**Exit gate:** access matrix, cross-department isolation report, MFA/revocation tests এবং অনুমোদিত egress policy। MCP protocol নিজে authentication বা authorization-এর বিকল্প নয়।

## 8. Phase 3 — স্থায়ী নথিভাণ্ডার, provenance ও দ্রুত PDF access

**Feature:** অনুমোদিত, সংস্করণযুক্ত নথি ও private PDF viewer; restart-এ নথি হারাবে না।

**Technology:** PostgreSQL metadata; private S3-compatible object storage; object versioning; SHA-256; isolated PDF/OCR workers; authorized HTTP Range streaming।

**Process:**

1. source register-এর অনুমোদিত নথি ও reviewed text durable storage-এ স্থানান্তর; source-to-object manifest তৈরি।
2. প্রতিটি ingestion-এ content type/size, malware ও sandbox/resource-limit checks; OCR output আলাদাভাবে সংরক্ষণ।
3. source URL, fetch time, byte hash, object version, page map, reviewer identity ও approval time সংরক্ষণ।
4. page chunk-কে নির্দিষ্ট document version-এর সঙ্গে যুক্ত করা; বদলানো PDF দিয়ে পুরোনো citation প্রতিস্থাপন না করা।
5. role/case permission যাচাই করে API streaming অথবা স্বল্পমেয়াদি signed access; sensitive PDF public CDN-এ cache নয়।
6. document list ও page text-এর cache key-তে authorization scope এবং corpus version রাখা; approval/withdrawal-এ invalidate করা।
7. database/object storage-এর consistent backup manifest ও restore test।

**Exit gate:** একটি service restart ও redeploy-এর পর একই authorized PDF/পৃষ্ঠা/hash পাওয়া যায়; unauthorized object access ব্যর্থ হয়। মূল PDF সাধারণত relational database-এর BLOB হিসেবে নয়, object storage-এ থাকবে।

## 9. Phase 4 — সময়ভিত্তিক policy knowledge ও retrieval

**Feature:** “কোন নীতি, কোন ঘটনার তারিখে, কোন ক্ষেত্রে প্রযোজ্য?”—এর যাচাইযোগ্য সহায়তা।

**Technology:** PostgreSQL document-version/section/relation tables; effective intervals ও recorded time; policy relation graph; hybrid search; explicit applicability filters।

**Process:**

1. issue date, publication date, effective date এবং system-এ জানা হওয়ার সময় আলাদা field করা।
2. amendment, supersedes, refers-to, exception ও transitional provision-এর সম্পর্ক domain reviewer দিয়ে নিশ্চিত করা।
3. AI সম্পর্কের candidate বের করতে পারে; প্রকাশিত applicability ও authority সম্পর্ক মানুষ অনুমোদন করবেন।
4. ঘটনার তারিখ ও প্রযোজ্য scope অনুসারে clause খোঁজা; অস্পষ্ট date/authority-তে `needs_review` দেখানো।
5. মূল বিধান ও সংশোধনী পাশাপাশি দেখানো; কেন clause নেওয়া/বাদ দেওয়া হয়েছে তা প্রকাশ।
6. backdated change এলে পূর্বের review result overwrite নয়; নতুন evaluation snapshot তৈরি।

**Exit gate:** সংশোধনীর আগে/পরে, unknown date, overlapping scope ও বিরোধপূর্ণ উৎসের expert-authored tests পাস। URL, ফাইলের নাম বা কেবল নতুন publication date দেখে আইনগত প্রাধান্য নির্ধারণ করা যাবে না।

## 10. Phase 5 — case intake ও source-linked fact extraction

**Feature:** আবেদন এবং সংযুক্তি থেকে যাচাইযোগ্য তথ্য সংগ্রহ; missing information ও cross-document inconsistency শনাক্ত।

**Technology:** case forms, typed Pydantic schema, isolated OCR, structured model output, page/region coordinates, human correction UI।

**Process:**

1. একটি অনুমোদিত application schema নির্ধারণ; কোন field বাধ্যতামূলক ও কেন তা দেখানো।
2. প্রতিটি extracted value-এর সঙ্গে original text, page/region, extraction method ও version সংরক্ষণ।
3. সংযুক্তি না থাকলে `missing`; অস্পষ্ট হলে `uncertain`; AI অনুমান দিয়ে পূরণ করবে না।
4. বাংলা/ইংরেজি সংখ্যা, তারিখ ও প্রতিষ্ঠানের নাম normalize করলেও raw value ধরে রাখা।
5. field-specific validation এবং documents-এর মধ্যে একই তথ্যের অমিল দেখানো।
6. কর্মকর্তা extracted fact নিশ্চিত/সংশোধন করলে পরিচয়, সময় ও পুরোনো value সংরক্ষণ।

**Exit gate:** required fact-এর source coverage ও field accuracy মাপা; অনিশ্চিত তথ্য স্বয়ংক্রিয়ভাবে verified হয় না। OCR confidence বা LLM-এর নিজের score-কে সিদ্ধান্তের নির্ভুলতার নিশ্চয়তা বলা যাবে না। অমিল শনাক্ত করা নথি জাল প্রমাণ করার সমতুল্য নয়।

## 11. Phase 6 — পরীক্ষাযোগ্য policy rules ও checklist

**Feature:** প্রতিটি অনুমোদিত শর্তের পাশে `satisfied`, `not_satisfied`, `insufficient_information` বা `requires_interpretation`।

**Technology:** ছোট deterministic Python rule evaluator; validated declarative rule schema; PostgreSQL rule versions; unit/property tests; rule-review UI।

**Process:**

1. domain expert-এর সহায়তায় policy clause থেকে নিয়ম লেখা; AI তৈরি candidate সরাসরি execute করা যাবে না।
2. প্রতিটি rule-এ inputs, effective interval, source clause, exceptions, owner ও approved version রাখা।
3. rule change-এর জন্য পৃথক author/reviewer; regression ও impact tests ছাড়া প্রকাশ নয়।
4. output-এ ব্যবহৃত fact, rule, calculation এবং ঘাটতি দেখানো।
5. facts বদলালে result পুনর্গণনা; পুরোনো result snapshot বজায় রাখা।
6. অজানা বা discretionary বিষয় মানুষের পর্যালোচনায় পাঠানো; LLM-এর মতামতকে authoritative rule result না করা।

**Exit gate:** boundary dates, missing values, exceptions, amended rule ও invalid inputs-এর tests পাস; rule owner-এর sign-off পাওয়া। এটি সিদ্ধান্তের প্রস্তুতি, স্বয়ংক্রিয় আবেদন প্রত্যাখ্যান বা অনুমোদন নয়।

## 12. Phase 7 — নোট, মানব পর্যালোচনা ও সিদ্ধান্তের প্রমাণপত্র

**Feature:** editable official-template draft, review comments, ফেরত/সংশোধন এবং evidence pack export।

**Technology:** LangGraph durable checkpoints; PostgreSQL authoritative case transitions; optimistic locking; approved DOCX templates/PDF export; independently anchored audit events। [Persistence reference](https://docs.langchain.com/oss/python/langgraph/persistence)।

**Process:**

1. case state নির্ধারণ: `draft → facts_verified → checks_complete → under_review → returned / reviewed → decided`।
2. কে কোন transition করতে পারবেন তা server-side নির্ধারণ; নিজে প্রস্তুত করা ফাইল নিজে চূড়ান্ত করার নিয়ম প্রতিষ্ঠানের policy অনুযায়ী সীমিত করা।
3. verified facts ও reviewed evidence থেকে AI খসড়া তৈরি; unsupported বাক্য চিহ্নিত/প্রত্যাখ্যান করা।
4. human edits, comments, rule version ও reviewed draft version রেকর্ড করা; পরিবর্তিত draft-এ পুরোনো approval বহাল না রাখা।
5. evidence pack-এ document/rule versions, selected facts, quotations, outputs, reviewer edits, actor/time ও integrity manifest রাখা।
6. prompt template hash, model identifier/parameters, retrieval version ও response snapshot সংরক্ষণ; sensitive content-এর retention নিয়ন্ত্রণ করা।
7. signed audit checkpoint স্বাধীন durable storage-এ রাখা; প্রয়োজনে retention-approved WORM storage। [Object Lock reference](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock.html)।

**Exit gate:** prepared case ফেরত আসা, পুনঃসম্পাদনা, reviewer বদল, concurrent edit ও crash recovery-সহ সম্পূর্ণ rehearsal পাস। সংরক্ষিত output পুনরুদ্ধারযোগ্য হতে হবে; একই LLM call পরে চালালে byte-for-byte একই output আসবে—এমন প্রতিশ্রুতি নয়। সরকারি digital signature integration আলাদা অনুমোদন ও acceptance-এর বিষয়।

## 13. Phase 8 — নীতিসংশোধনীর case impact analysis

**Feature:** অনুমোদিত নীতি বদলালে কোন চলমান case বা rule পুনঃপর্যালোচনা দরকার তার তালিকা।

**Technology:** document/clause diff, reviewed policy relation graph, versioned rule dependencies, queued re-evaluation, notification outbox।

**Process:**

1. bounded official-source monitoring নতুন/বদলানো document candidate তৈরি করবে।
2. hash/text diff ও AI সারাংশ reviewer-এর কাছে যাবে; সরাসরি কার্যকর নীতি হিসেবে publish নয়।
3. অনুমোদিত change-এর সঙ্গে সংশ্লিষ্ট rules ও case snapshots-এর dependency মিলানো।
4. pending cases-এ নতুন evaluation draft তৈরি; আগের সিদ্ধান্ত বা approval overwrite নয়।
5. reviewer-কে reason, changed clause ও affected facts দেখানো; verified account-এ অনুমোদিত channel দিয়ে notification।
6. notification delivery ও acknowledgement মাপা; পুনরায় চললে duplicate alert এড়ানো।

**Exit gate:** চিহ্নিত পরিবর্তনের held-out cases-এ affected-case recall/precision মাপা; ভুল তারিখ, exception ও ইতোমধ্যে decided case-এ নিরাপদ আচরণ প্রমাণ। নতুন নীতিতে পুরোনো সিদ্ধান্ত বাতিল হবে কি না, সিস্টেম নিজে ঘোষণা করবে না।

## 14. Phase 9 — বিদ্যমান ব্যবস্থার সঙ্গে অনুমোদিত সংযোগ

**Feature:** কর্মকর্তাকে একই তথ্য বারবার লিখতে না দেওয়া; case summary, evidence ও status বিনিময়।

**Technology:** versioned adapters, OpenAPI contracts, scoped service credentials, signed webhooks, idempotency keys, transactional outbox ও reconciliation jobs।

**Process:**

1. প্রথমে প্রতিষ্ঠানের অনুমোদিত CSV/file import ও export; ক্ষেত্রের mapping ও provenance বজায় রাখা।
2. data-sharing ও integration agreement পাওয়া গেলে নির্দিষ্ট read-only sandbox integration।
3. UI-তে imported data-র উৎস, সময় ও verification status দেখানো।
4. বাহ্যিক write কেবল উপযুক্ত actor-এর অনুমোদিত action থেকে; model-selected tool call থেকে নয়।
5. retries, timeout, duplicate delivery, out-of-order event ও partial failure পরীক্ষা।
6. “exactly once” দাবি না করে idempotency ও reconciliation দিয়ে business effect যাচাই।

**Exit gate:** counterpart team-এর sandbox acceptance ও operation runbook। GEMS/ডি-নথির কোনো অপ্রকাশিত API বা access permission আগে থেকে আছে বলে দাবি করা যাবে না।

## 15. Phase 10 — private inference, model governance ও খরচ নিয়ন্ত্রণ

**Feature:** তথ্যের শ্রেণি অনুযায়ী অনুমোদিত inference; model বদলালেও একই product contract।

**Technology:** inference adapter/gateway; existing Ollama for development; benchmark-সমর্থিত private serving হিসেবে vLLM বা উপযুক্ত runtime; model registry; request/token limits; secrets ও egress controls।

**Process:**

1. public, internal ও restricted data-র অনুমোদিত processing location ও provider policy প্রতিষ্ঠান দিয়ে নির্ধারণ।
2. restricted case data external provider-এ পাঠানো নিষিদ্ধ রাখা, যতক্ষণ না স্পষ্ট অনুমোদন ও controls আছে; regex masking একা যথেষ্ট নয়।
3. বাংলা policy QA, structured extraction ও citation quality benchmark দিয়ে serving model নির্বাচন; model licence ও dependency পরীক্ষা।
4. representative input length ও concurrency মেপে GPU/RAM/latency/cost sizing করা; model size বা GPU সংখ্যা আগে থেকে স্থির নয়।
5. inference budget, timeout, bounded retry, cancellation, circuit breaker ও admission control।
6. model unavailable হলে evidence-only view/queued retry দেখানো; অনুমোদনহীন external fallback নয়।
7. version change-এ evaluation, approval, canary rollout ও rollback। নিজস্ব fine-tuning শুধু verified training-data rights ও measured gap থাকলে।

**Exit gate:** approved model card, data-flow record, network egress test, capacity benchmark ও cost report। একটি local model চালানো মানেই নিরাপদ বা সরকার-অনুমোদিত system নয়।

## 16. Phase 11 — production operations ও স্বাধীন যাচাই

**Feature:** স্থায়ী সেবা, পর্যবেক্ষণ, recovery এবং পরীক্ষিত security controls।

**Technology:** approved hosting; isolated API/MCP/worker/inference deployment; container registry; CI/CD; dependency scanning/SBOM; encrypted backup; secrets manager; OpenTelemetry, metrics ও alerts।

**Process:**

1. demo/free-tier architecture থেকে অনুমোদিত environment-এ migration plan; development/staging/production আলাদা।
2. public ingress শুধু প্রয়োজনীয় API/web-এ; MCP ও database private; workload identity ও least privilege।
3. readiness/liveness ছাড়াও user-facing SLI: error, timeout, latency, stale corpus, queue delay ও model rejection মাপা।
4. logs/traces-এ raw application text, NID, token বা secret না রাখা; controlled diagnostic access ও retention নির্ধারণ।
5. database, object versions, rule/model metadata, audit anchors ও key recovery একসঙ্গে restore drill।
6. backup restore, worker crash, database outage, inference outage ও integration failure নিয়ে rehearsal।
7. independent security review, penetration test এবং OWASP ASVS requirement mapping; critical/high finding অনুযায়ী release block।
8. incident response, patching owner, service desk, rollback ও escalation roster প্রস্তুত।
9. বাংলা UI, keyboard-only use, screen reader, slow network ও interruption recovery যাচাই।

**Exit gate:** documented operational acceptance, tested runbooks এবং independent review। [OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/), [NIST AI RMF](https://www.nist.gov/itl/ai-risk-management-framework) ও [OpenTelemetry](https://opentelemetry.io/docs/what-is-opentelemetry/) engineering reference; এগুলো উল্লেখ করা কোনো certification বা বাংলাদেশের বাধ্যতামূলক শর্ত পূরণের দাবি নয়।

## 17. Phase 12 — নিয়ন্ত্রিত pilot, সরকারি বাজেটের evidence ও rollout

**Feature/output:** একটি শাখায় পর্যবেক্ষণযোগ্য pilot এবং পরবর্তী বিনিয়োগের সিদ্ধান্তের উপযোগী dossier।

**Technology:** current user-validation form বিস্তৃত করা; reviewed case set; aggregate analytics; issue register; cost model ও acceptance report।

**Process:**

1. counterpart-এর সঙ্গে pilot scope, participants, duration, allowable data ও stop criteria অনুমোদন।
2. প্রথমে shadow mode: product-এর ফল বিদ্যমান সিদ্ধান্তপ্রক্রিয়া বদলাবে না; কর্মকর্তারা তুলনা করবেন।
3. একই ধরনের case বর্তমান পদ্ধতি, প্রতিষ্ঠানের অনুমোদিত general AI baseline এবং GovCopilot দিয়ে তুলনা। সমপর্যায়ের নথি, প্রশিক্ষণ ও data policy বজায় রাখা।
4. কাজের সময়, missing-condition detection, unsupported claim, factual correction ও draft-edit effort মাপা।
5. ব্যর্থতা, সহায়তা-নির্ভর ব্যবহার, user refusal ও unanswerable case রিপোর্ট থেকে বাদ না দেওয়া।
6. baseline ও pilot ফল থেকে অনুমানসহ cost/benefit হিসাব; saved staff time-কে সরাসরি cash saving বলা যাবে না।
7. সংশ্লিষ্ট কর্তৃপক্ষের গ্রহণযোগ্যতা ও প্রযোজ্য পর্যালোচনা শেষে limited production; এরপর অন্য case type বা দপ্তর।

**Exit gate:** real-user evidence, accepted residual risks, support budget, government-side owner ও লিখিত rollout decision। অর্থায়ন নিশ্চিত হবে—এমন পূর্বঘোষণা নয়।

## 18. প্রস্তাবিত data model পরিবর্তন

| Entity | প্রয়োজনীয় তথ্য/সম্পর্ক |
| --- | --- |
| Organization / Department / User / Role | scope, identity mapping, grants, revocation ও delegation |
| DocumentVersion | source, authority, issue/effective/recorded dates, hash, object version, classification, approval |
| PolicyClause / PolicyRelation | stable clause identity, version, page/region; amendment/supersession/exception links ও reviewer |
| RuleVersion | inputs, deterministic condition, source clauses, effective interval, approval ও tests |
| Case / CaseDocument | case type, department, state, actor assignments, attached immutable versions |
| CaseFact | raw/normalized value, source span, verification state, human correction history |
| CaseEvaluation | fact snapshot, rule/corpus/model/prompt versions, results ও abstention reasons |
| Review / Decision | reviewed draft hash, comments, actor, time, permission ও decision reference |
| EvidencePack | artifact versions, integrity manifest, access policy ও export history |
| AuditCheckpoint / IntegrationOutbox | independent anchor reference; delivery state, idempotency key ও reconciliation |

Alembic দিয়ে additive migration, staging rehearsal ও rollback/forward-fix পরিকল্পনা করতে হবে। পুরোনো chunk/citation ভেঙে যাবে এমন in-place overwrite নয়। Retention, withdrawal ও deletion-এর সঙ্গে object copies, checkpoints, logs ও model-related artifacts-এর সম্পর্কও নির্ধারণ করতে হবে।

## 19. একটি সম্পূর্ণ case-এর production process

1. Login → organization/department/case permission নিশ্চিত।
2. অনুমোদিত case intake → document quarantine ও validation।
3. Extraction → source-linked facts → কর্মকর্তার confirmation।
4. Relevant event date → reviewed policy/version selection।
5. Authorized retrieval → deterministic rule evaluation।
6. Missing/ambiguous information → নির্দিষ্ট তথ্যের অনুরোধ বা expert referral।
7. Verified evidence → নোটের draft → citation/claim checks।
8. Reviewer edits → নির্দিষ্ট version-এর review → দায়িত্বপ্রাপ্ত ব্যক্তির সিদ্ধান্ত।
9. Evidence pack → authorized export/integration → independent audit checkpoint।
10. Approved policy change → affected-case draft re-evaluation → মানুষের পুনঃপর্যালোচনা।

প্রতিটি ধাপে unauthorized, timeout, missing data, stale policy ও provider failure-এর আলাদা result থাকতে হবে। Notification বা task তৈরি সফল হওয়া এবং মূল কাজ সম্পন্ন হওয়া আলাদা state।

## 20. গ্রহণযোগ্যতার প্রস্তাবিত পরিমাপ

নিচের সংখ্যা **অর্জিত ফল নয়**। Phase 0/1 শেষে scope, criticality, user baseline ও infrastructure budget অনুযায়ী কর্তৃপক্ষের সঙ্গে স্থির করতে হবে।

| বিষয় | প্রস্তাবিত লক্ষ্য | প্রমাণের পদ্ধতি |
| --- | --- | --- |
| Evaluation set | অন্তত ৩০০ reviewed প্রশ্ন/case-check; অন্তত ২০% unanswerable/insufficient-information | dataset manifest, reviewer agreement ও held-out split |
| Retrieval | relevant-page recall@5 অন্তত ৯০% | ভাষা, document type ও amendment অনুযায়ী আলাদা ফল |
| Published citation integrity | reference, version ও quote-এর mechanical checks-এ ১০০% pass | publication gate; এটি semantic correctness-এর দাবি নয় |
| Answer quality | reviewed answerable subset-এ অন্তত ৯০% acceptable grounded answer | স্বাধীন reviewer rubric, coverage ও correction counts |
| False confident answer | unanswerable subset-এ সর্বোচ্চ ১% প্রস্তাবিত সীমা | sample size ও confidence interval-সহ report; ছোট sample-এ এই সীমা প্রমাণিত বলা যাবে না |
| Critical rule cases | release suite-এর critical fixtures-এ শূন্য observed wrong pass/fail; প্রয়োজন হলে abstain | rule-by-rule test ও reviewer sign-off; সর্বজনীন শূন্য ভুলের দাবি নয় |
| Access isolation | release suite-এ শূন্য observed unauthorized retrieval/export | adversarial tenant/role tests ও penetration review |
| Case processing benefit | baseline-এর তুলনায় অন্তত ২৫% median preparation-time reduction-এর hypothesis | comparable cases; error ও reviewer-edit effort না বাড়িয়ে |
| Warm latency | metadata/page text p95 ≤ ২ সেকেন্ড; AI answer p95 ≤ ১৫ সেকেন্ডের initial target | ঘোষিত network, corpus, input length ও ২৫ concurrent active-user workload-এ load test |
| Availability | controlled pilot ৯৯.৫%; limited production ৯৯.৯% মাসিক initial target | user-facing SLI; endpoint live থাকাই যথেষ্ট নয়; SLA প্রতিষ্ঠান অনুমোদন করবে |
| Recovery | initial production RPO ≤ ১৫ মিনিট, RTO ≤ ৪ ঘণ্টার proposal | database + documents + anchors + keys-এর restore drill; খরচ দেখে চূড়ান্ত করা |

কম latency পেতে access control বাদ দেওয়া, citation check বন্ধ করা বা timeout-কে সফল উত্তর হিসেবে গণনা করা যাবে না। Rule accuracy, answer correctness এবং citation integrity আলাদা metric থাকবে।

## 21. অগ্রাধিকারভিত্তিক feature backlog

| অগ্রাধিকার | Deliverable | তৈরি হলে কী দেখাতে হবে |
| --- | --- | --- |
| P0 | counterpart, একটি case type, benchmark ও data policy | বাস্তব সমস্যা ও পরীক্ষার ভিত্তি |
| P0 | identity, access isolation ও safe inference routing | অনুমোদন ছাড়া case data প্রকাশ হয় না |
| P0 | durable versioned corpus ও object storage | restart-এ নথি/প্রমাণ বজায় থাকে |
| P1 | date-aware policy selection ও verified case facts | ঘটনার তারিখ ও তথ্যের উৎস দৃশ্যমান |
| P1 | deterministic checklist ও editable note | একটি case review-এর জন্য প্রস্তুত হয় |
| P1 | review history, evidence pack ও durable audit | সিদ্ধান্তের ভিত্তি ও পরিবর্তন পরিদর্শনযোগ্য |
| P2 | amendment impact analysis | reviewer কোন case আবার দেখবেন তা শনাক্ত |
| P2 | অনুমোদিত external-system adapter | duplicate entry কমে; failure reconcile হয় |
| P3 | aggregated planning/simulation | আলাদা ব্যবহারকারী-চাহিদা ও validation পেলে; hypothetical scenario-কে actual eligibility বলে দেখানো নয় |
| P3 | অন্য মন্ত্রণালয় বা নিজস্ব fine-tuning | প্রথম workflow-এর ফল ও data rights প্রমাণিত হলে |

## 22. সরকারি বাজেটের জন্য প্রস্তুত করার dossier

1. **সমস্যা ও scope:** কোন শাখা, কোন কাজ, কত case, কোথায় সময়/সংশোধন বেশি—উৎসসহ।
2. **সরকারি counterpart:** দায়িত্বপ্রাপ্ত owner, access route ও pilot-এ অংশগ্রহণের রেকর্ড; অনুমতি ছাড়া endorsement দাবি নয়।
3. **বিদ্যমান সিস্টেমের তুলনা:** feature overlap, নতুন মূল্য ও integration সীমা; যাচাইয়ের তারিখ ও ব্যক্তি।
4. **প্রযুক্তিগত প্রমাণ:** benchmark, failure analysis, security tests, restore drill ও reviewed demonstration।
5. **অর্থনৈতিক ভিত্তি:** baseline বনাম pilot ফল; assumptions ও uncertainty-সহ cost per completed case।
6. **তথ্য ও পরিচালনার নিয়ন্ত্রণ:** hosting location, access, retention, inference egress, incident response ও vendor exit/export plan।
7. **বাস্তবায়ন ব্যবস্থা:** milestone, দায়িত্বপ্রাপ্ত দল, acceptance owner, support ও maintenance plan।
8. **অর্থের ব্যবহার:** ফলের সঙ্গে সম্পর্কিত work package; কর্তৃপক্ষ অনুমোদন করলে evidence-based milestone acceptance।

### 22.1 Budget model-এর কাঠামো

| খাত | কী হিসাব করতে হবে |
| --- | --- |
| মানুষ | product/domain review, frontend/backend, AI evaluation, QA/security, infrastructure ও support person-month |
| ডেটা | source review, OCR correction, case anonymization, annotation ও policy-rule maintenance |
| infrastructure | approved hosting, database, storage, inference/GPU, bandwidth, backup ও observability |
| assurance | security review, penetration test, accessibility, load/recovery tests ও remedial কাজ |
| adoption | কর্মকর্তা প্রশিক্ষণ, onboarding, documentation ও service desk |
| operation | annual maintenance, patching, model/corpus update, incident response ও contingency |

**হিসাব:** annual TCO = annualized implementation cost + annual hosting/inference/storage + support + domain review/update + assurance/contingency। খরচের প্রতিটি উপাদানের assumption ও quotation basis আলাদা রাখতে হবে।

**উপকারের হিসাব:** মাসিক case সংখ্যা × case-প্রতি সাশ্রয় হওয়া সময় = মুক্ত হওয়া কর্মঘণ্টা। Cash saving, backlog reduction ও service-quality improvement আলাদা করে প্রমাণ করতে হবে। সরকারি বাজেট বা ক্রয়প্রক্রিয়ার নির্দিষ্ট পথ দায়িত্বপ্রাপ্ত কর্তৃপক্ষ যাচাই করবেন; এই roadmap সেই অনুমোদনের বিকল্প নয়।

## 23. দল ও দায়িত্ব

| ভূমিকা | প্রধান দায়িত্ব |
| --- | --- |
| সরকারি process owner | scope, বাস্তব ব্যবহার, acceptance ও operational authority |
| Domain/policy reviewer | applicability, exceptions, rules ও test labels |
| Product lead | discovery, priority, baseline, adoption ও benefit measurement |
| Backend/data engineer | schema, case state, authorization, storage ও adapters |
| AI/retrieval engineer | retrieval, extraction, inference adapters ও evaluation |
| Frontend engineer | বাংলা workspace, source viewer, corrections ও review UX |
| QA/security reviewer | negative tests, independent checks ও release evidence |
| Platform/operations owner | deployment, secrets, monitoring, backup ও incidents |

একজন ব্যক্তি একাধিক কাজ করতে পারেন; author/reviewer বা operator/auditor-এর প্রয়োজনীয় স্বাধীনতা নষ্ট করা যাবে না। ব্যক্তির নাম, capacity ও সরকারি দায়িত্ব Phase 0-তে নিশ্চিত করতে হবে।

## 24. প্রথম শক্তিশালী demonstration-এর script

1. **সম্পূর্ণ synthetic আবেদন:** extraction → confirmed facts → date-aware rules → উৎসসহ checklist → editable note → review → evidence export।
2. **ত্রুটিযুক্ত আবেদন:** missing document, বাংলা সংখ্যার অস্পষ্টতা ও দুই সংযুক্তিতে অমিল → নির্দিষ্ট clarification; বানানো তথ্য নয়।
3. **নীতিসংশোধনী:** reviewer-approved change → একটি pending case পুনঃপর্যালোচনায় আসে; অন্য unaffected case কেন অপরিবর্তিত তা দেখানো।
4. **অননুমোদিত ব্যবহারকারী:** অন্য বিভাগের case/PDF খোলার চেষ্টা → server-side refusal ও audit event।
5. **সেবা ব্যর্থতা:** inference outage/worker restart → evidence ও case state অক্ষত; approved recovery-এর পরে কাজ চালানো।

Recorded demo ও live run আলাদা চিহ্নিত করতে হবে। প্রতিটি দাবির সঙ্গে commit, dataset/corpus/rule version, trace ID ও test report যুক্ত থাকবে।

## 25. অবিলম্বে শুরু করার ক্রম

- [ ] Phase 0-এর counterpart ও একটি application subtype নিশ্চিত করা।
- [ ] বর্তমান pilot scope ও এই production roadmap-এর মধ্যে scope change অনুমোদন করা।
- [ ] নির্বাচিত workflow-এর reviewed benchmark ও baseline measurement তৈরি করা।
- [ ] বর্তমান retrieval/citation failure-গুলোর কারণভিত্তিক backlog ও tests তৈরি করা।
- [ ] identity/data-classification design review সম্পন্ন করা।
- [ ] durable object storage ও document-version migration-এর staging rehearsal করা।
- [ ] একটি ছোট expert-approved rule set এবং synthetic case workspace তৈরি করা।
- [ ] প্রথম সম্পূর্ণ case demonstration শেষে expansion-এর সিদ্ধান্ত নেওয়া।

## 26. সূত্র ও সংযুক্তি

**Repository evidence:** [বর্তমান pilot scope](pilot-scope-bn.md), [user-validation form](user-validation-bn.md), [source register](../../data/source_register.csv), [architecture ও বর্তমান সীমা](../../README.md), [model configuration](../../services/common/config.py), [audit implementation](../../services/mcp_server/audit.py)।

**সরকারি ব্যবস্থার প্রকাশ্য সূত্র:** [GEMS](https://www.gems.gov.bd/), [জনপ্রশাসন মন্ত্রণালয়ের e-services](https://mopa.gov.bd/pages/static-pages/694139d5c4774958d7b525fc), [a2i-এর ডি-নথি বিবরণ](https://a2i.gov.bd/pages/static-pages/6922e124933eb65569e2a7d0)। প্রকাশ্য বিবরণ দিয়ে অভ্যন্তরীণ feature completeness বা integration access নিশ্চিত করা যায় না।

**Engineering references:** [OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/), [NIST AI RMF](https://www.nist.gov/itl/ai-risk-management-framework), [OpenTelemetry](https://opentelemetry.io/docs/what-is-opentelemetry/), [PostgreSQL RLS](https://www.postgresql.org/docs/current/ddl-rowsecurity.html), [Keycloak OIDC](https://www.keycloak.org/securing-apps/oidc-layers), [LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence), [S3 Object Lock](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock.html), [vLLM serving](https://docs.vllm.ai/en/latest/serving/online_serving/)।

সূত্র দেখা হয়েছে ২০ নভেম্বর ২০২৬। Implementation-এর সময় নির্বাচিত version, hosting capability, official requirements ও প্রতিষ্ঠানের অনুমোদন আবার যাচাই করতে হবে।
