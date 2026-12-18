# AI-এর মান ও গতি বাড়ানোর পরিকল্পনা (৳0 cloud-spend pilot)

| | |
| --- | --- |
| তারিখ | ১৩ ডিসেম্বর ২০২৬ (Asia/Dhaka) |
| প্রস্তাবক | Akram |
| রিভিউয়ার | Sojib (retrieval, inference ও evaluation-এর owner) |
| অবস্থা | **প্রস্তাব।** এই PR-এ কোনো কোড বদলানো হয়নি। রিভিউর পর প্রতিটা কাজ আলাদা issue ও PR হবে। |
| সম্পর্কিত | [Production roadmap](government-production-roadmap-bn.md)-এর Phase 4 ও 10, [ফ্রি ডেমো হোস্টিং](../guideline/free-deployment-bn.md), [Accuracy strategy](../status/accuracy-strategy-2026-11-06.md)। কাজের দায়িত্ব §১০-এ। |

Free tier-এর সংখ্যাগুলো ১৩ ডিসেম্বর ২০২৬-এ প্রকাশ্য সূত্র থেকে নেওয়া (§১৩)। অনেকগুলো third-party সূত্র, আর এগুলো প্রায়ই বদলায়। ব্যবহারের দিন প্রতিটা সেবার console-এ মিলিয়ে নিতে হবে। যেখানে "অনুমান" লেখা, সেটা মাপা সংখ্যা নয়। Phase A-তে মাপতে হবে।

## ১. সংক্ষেপে

1. **ধীরগতির মূল কারণ উত্তর তৈরি (generation), সার্চ নয়।** Lexical সার্চে p95 44 ms, hybrid-এ 550 ms লাগে। কিন্তু laptop-এ `qwen2.5:3b`-এর প্রতিটা উত্তরে ৪০–১০০ সেকেন্ড লেগেছে (4 GB-এর GPU), CPU-তে প্রায় ১৫০ সেকেন্ড, আর CPU-তে reranker-এর p95 ৭–১৩ সেকেন্ড। একই model RTX 5090-এ p95 7.6 সেকেন্ডে উত্তর দিয়েছে।
2. **Hosted ডেমোর মানের সবচেয়ে বড় সমস্যা retrieval-এর config।** সেখানে embeddings বন্ধ, তাই ইংরেজি প্রশ্নে সঠিক পৃষ্ঠা আসে মাত্র ২% ক্ষেত্রে। Hybrid চালু করলে ৬৪%, reranker যোগ করলে ১০০% (development data-তে)।
3. **Groq-এর free tier-এর উপর একা ভরসা করা যাবে না।** আমাদের ৬৮ প্রশ্নের run-এ ৩৭টা rate limit-এ আটকেছে। কয়েকটা সূত্র বলছে ১৪ ডিসেম্বর থেকে free tier-এ প্রতি মডেলে দিনে ১০০ request-এর সীমা হবে। Groq এখনো docs-এ এটা নিশ্চিত করেনি।
4. **প্রস্তাব: "উত্তর-সিঁড়ি" (answer ladder)।** প্রথমে প্রমাণ দেখানো (১ সেকেন্ডের কম), তারপর রিভিউ করা উত্তর বা cache, তারপর LLM ছাড়া হুবহু বাক্য বাছাই। LLM থাকবে একদম শেষ ধাপে। এতে বেশিরভাগ প্রশ্নে free quota খরচ হয় না, আর উত্তর থাকে মূল লেখার হুবহু উদ্ধৃতি।
5. **গতির জন্য model host করা বাধ্যতামূলক নয়।** Public নথির জন্য hosted API এমনিতেই দ্রুত (Groq যেখানে আসলেই উত্তর দিয়েছে, সেখানে median 0.9 s)। কিন্তু অপ্রকাশিত নথির জন্য, আর quota শেষ হলেও কাজ চালাতে নিজস্ব model লাগবে। সেটা চালাতে হবে **GPU-তে**। সবসময় চালু থাকে এমন free GPU cloud নেই। তাই ৳0-তে সেরা পথ দলের নিজের GPU মেশিন, নিরাপদ tunnel দিয়ে যুক্ত।
6. **Train: আগে মাপা, তারপর train।** প্রথমে retrieval model (embedding ও reranker) fine-tune করা, কারণ এতে খরচ কম আর লাভ বেশি। তারপর দরকার হলে ছোট (৪B) answer model-কে LoRA দিয়ে শুধু আমাদের কাজটা শেখানো। Training data production-এর guardrail দিয়ে ছাঁকা হবে। এর জন্য GPU পাওয়া যাবে Kaggle-এর free quota-য় বা দলের মেশিনে।
7. **Pilot-এর cloud-spend লক্ষ্য ৳0।** Cost sheet-এ আলাদা করে hardware, বিদ্যুৎ, account verification, maintenance, support ও দলের সময় লিখতে হবে। বাইরের API কেবল §৬.২-এর অনুমোদিত egress path দিয়ে ব্যবহার করা যাবে।

## ২. লক্ষ্য (প্রস্তাব, রিভিউতে চূড়ান্ত হবে)

[Production roadmap §20](government-production-roadmap-bn.md)-এর প্রস্তাবিত লক্ষ্যের সাথে মিলিয়ে এই pilot-এর জন্য:

| মাপকাঠি | এখন (মাপা) | লক্ষ্য | কীভাবে মাপব |
| --- | --- | --- | --- |
| সঠিক পৃষ্ঠার recall@5, বাংলা | 0.93 (lexical), 0.98 (hybrid) | held-out-এ ≥ 0.90 | `npm run eval:phase1:compare`, ভাষা আলাদা করে |
| সঠিক পৃষ্ঠার recall@5, ইংরেজি | 0.02 (lexical, hosted ডেমোর config), 0.64 (hybrid), 1.0 (rerank) | held-out-এ ≥ 0.90 | একই |
| ভুল আত্মবিশ্বাসী উত্তর (উত্তর নেই এমন প্রশ্নে) | কোনোটা দেখা যায়নি | ≤ 1% | `npm run eval:phase1:release` |
| গ্রহণযোগ্য grounded উত্তর (রিভিউ করা, উত্তর আছে এমন প্রশ্নে) | Groq-এ ৬৮-এ ৩ (বেশিরভাগ rate limit-এ আটকে), RTX 5090-এ ২০-এ ৮ | ≥ 90% | Nafisha-র রিভিউ |
| Exception বাদ পড়া (critical set) | মাপা হয়নি | 0 | `eval/inference_compare.py`-এর missed exception, তারপর রিভিউ |
| প্রথম প্রমাণ দেখানোর সময়, p95 | `/ask` শেষ না হওয়া পর্যন্ত (local-এ ১০০ s পর্যন্ত) | ≤ 2 s (stretch: ≤ 1 s) | browser-এ সময় মাপা |
| যাচাই করা উত্তর, warm p95 | local-এ ৪০–১০০ s; Groq-এ median 0.9 s, কিন্তু ৬৮-এর ৩৭টা rate-limited | ≤ 15 s (stretch: p50 ≤ 3 s) | `inference_compare`-এর warm সময় |
| Cloud bill | ৳0 | ৳0 | Mehedi-র cost sheet |

Roadmap-এর নিয়ম বহাল থাকবে: latency কমাতে access control, citation check বা exception check বন্ধ করা যাবে না। Timeout-কে সফল উত্তর হিসেবে গণনা করা যাবে না।

## ৩. এখনকার অবস্থা: যা মাপা হয়েছে

| পরিমাপ | ফল | সূত্র |
| --- | --- | --- |
| Retrieval, ৬৮ প্রশ্ন, Windows CPU, SQLite | lexical: recall 0.48 (bn 0.93, en 0.02), MRR 0.43, p95 44 ms। hybrid: 0.81 (bn 0.98, en 0.64), MRR 0.79, p95 550 ms। hybrid + rerank: 1.0, MRR 0.99, p95 13.3 s | `eval/reports/phase1-v3-full-comparison-final.json` |
| Groq `qwen/qwen3.8-27b`, lexical, ৬৮ প্রশ্ন | ৩৭টা rate-limited, ১৭টায় কোনো প্রমাণ পাওয়া যায়নি, ৩টা grounded, ৩টা invalid। যে ১৪টায় model আসলেই চলেছে, সেখানে উত্তর ধাপের median 0.86 s, সর্বোচ্চ 14 s | `eval/reports/phase1-review-answers.json` |
| Ollama `qwen2.5:3b`, hybrid + rerank, Windows laptop (model পুরোটা 4 GB GPU-তে) | ৬৮-এর মধ্যে ৮টা চলেছে। সার্চ ধাপে ৬–৯ s, উত্তর ধাপে ৪০–১০২ s। ৭টা সম্পূর্ণ উত্তরের একটাও grounded নয় (৪টা invalid, ৩টা not_found)। Report বলছে একই সময়ে অন্য local কাজও চলছিল, তাই এটা পরিষ্কার capacity মাপ নয় | `eval/reports/phase1-v3-local-answers.json` |
| Ollama `qwen2.5:3b`, RTX 5090 (SSH tunnel), ৩০ প্রশ্ন | উত্তর p50 1.0 s, p95 7.6 s। ২০-এ ৮টা grounded, ১০-এ ১০টা সঠিক abstention | [eval-report](../eval-report.md) |
| Laptop CPU | একটা উত্তরে প্রায় ১৫০ s | `docker-compose.gpu.yml`-এর comment |
| নতুন তুলনার tool (#99, #101) | hybrid, rerank, Ollama ও Groq-এর তুলনা এখনো চালানো হয়নি, কারণ GPU host বা key দরকার | PR #99, #101 |

Retrieval-এর সংখ্যাগুলো SQLite fallback-এ মাপা। Hosted ডেমো চলে PostgreSQL-এ, তাই #99-এর tool দিয়ে সেখানে আবার মাপতে হবে। তবে lexical সার্চে ইংরেজি প্রশ্ন ব্যর্থ হওয়ার কারণ database-এর উপর নির্ভর করে না: বাংলা নথিতে ইংরেজি শব্দ থাকে না।

এখান থেকে পাঁচটা সিদ্ধান্ত:

1. **CPU বা ছোট laptop GPU-তে LLM চালিয়ে ১৫ সেকেন্ডের লক্ষ্য পূরণ হয়নি।** একটা prompt-এ প্রায় ৩,০০০ token থাকে: ৫টা excerpt, প্রতিটা সর্বোচ্চ ১,৬০০ অক্ষর, আর বাংলায় প্রায় ৩ অক্ষরে ১ token। মাপা ফল: laptop CPU-তে প্রায় ১৫০ s, 4 GB laptop GPU-তে ৪০–১০০ s, RTX 5090-এ p95 7.6 s। তাই LLM ছাড়া একটা পথ লাগবে, আর LLM চালাতে হবে desktop বা server-এর GPU-তে, নয়তো hosted API-তে। Laptop GPU-টা অন্য কাজ বন্ধ রেখে Phase A-তে আবার মাপা দরকার; ৪B Q4 model-এর জন্য সেটা development-এ কাজে লাগতে পারে।
2. **Retrieval-এর মান বাড়ানো সহজ।** Hybrid চালু করা শুধু config-এর ব্যাপার। ইংরেজিকে ১০০%-এ নেয় reranker, কিন্তু CPU-তে সেটা ধীর।
3. **Hosted ডেমোতে retrieval সবচেয়ে দুর্বল।** `render.yaml`-এ `ENABLE_EMBEDDINGS=false`, তাই ইংরেজি প্রশ্ন কার্যত কাজ করে না।
4. **Hosted API-তে গতি সমস্যা নয়, সমস্যা free quota।**
5. **UI প্রমাণ দেখায় শুধু `/ask` শেষ হলে।** [`ask-workspace.tsx`](../../apps/web/components/ask-workspace.tsx) শুধু `/ask` ডাকে। অথচ `/api/search` এক সেকেন্ডের মধ্যেই প্রমাণ দিতে পারে।

## ৪. মূল নকশা: উত্তর-সিঁড়ি

প্রতিটা প্রশ্ন নিচের ধাপ থেকে শুরু হয়, আর যে ধাপে নির্ভরযোগ্য উত্তর মেলে সেখানেই থামে। উপরের ধাপগুলো ধীর, খরচ বেশি আর ঝুঁকিও বেশি। তাই LLM শেষ উপায়।

| ধাপ | কী হয় | সময় (লক্ষ্য) | Quota খরচ | কোথায় চলে | অবস্থা |
| --- | --- | --- | --- | --- | --- |
| ০. প্রমাণ | hybrid সার্চের passage, পৃষ্ঠা আর PDF link সাথে সাথে দেখানো | < 1 s | নেই | API host | আছে; UI বদলাতে হবে |
| ১. রিভিউ করা উত্তর | Nafisha-র অনুমোদিত উত্তর আর Simplify cache (#97) | প্রমাণ ও scope যাচাইয়ের পর lookup < 100 ms | নেই | database | আংশিক আছে |
| ২. Answer cache | আগে যাচাই হওয়া উত্তর, একই প্রশ্ন আর একই প্রমাণের জন্য | প্রমাণ ও scope যাচাইয়ের পর lookup < 100 ms | নেই | database | নতুন |
| ৩. Extractive উত্তর | প্রমাণ থেকে হুবহু বাক্য বাছাই, reranker দিয়ে (LLM ছাড়া) বা ছোট model দিয়ে statement ID বেছে | 1–3 s (GPU) | নেই বা খুব কম | API host বা GPU | আংশিক আছে (`policy_clauses`) |
| ৪. Generative উত্তর ও Simplify | LLM দিয়ে সহজ ভাষায় লেখা | 1–10 s | আছে | public নথি: hosted API; অপ্রকাশিত: নিজের GPU | আছে; router বানাতে হবে |

Routing-এর নিয়ম ([access contract](../guideline/access-contract.md) §6 যেমন আছে তেমনই থাকবে):

- অপ্রকাশিত নথি, বা ব্যক্তিগত তথ্যসহ প্রশ্ন, কখনো বাইরের API-তে যাবে না। সেগুলো যাবে নিজের GPU-তে। GPU না থাকলে ধাপ ০–৩-এর উত্তর।
- কোনো hosted provider 429 বা timeout দিলে পরের অনুমোদিত provider-এ যাবে, তারপর নিজের GPU-তে, শেষে শুধু প্রমাণ। সব চেষ্টা মিলিয়ে সময়-বাজেট একটাই (`ANSWER_TIME_BUDGET_SECONDS`)।
- কোন provider আর কোন model আসলে উত্তর দিল, সেটা response-এর `versions`-এ লেখা থাকবে, যাতে audit আর eval-এ ধরা যায়।

**কেন এটা আলাদা:** সাধারণ "PDF chatbot" প্রতিটা প্রশ্নে LLM ডাকে। এখানে বেশিরভাগ উত্তর হয় মানুষের রিভিউ করা, নয়তো এমন হুবহু উদ্ধৃতি যা কোড যাচাই করেছে। এটা আমাদের "উদ্ধৃতি দাও, নাহলে চুপ থাকো" দাবির সরাসরি প্রমাণ, আর একই সাথে free quota বাঁচায়।

## ৫. গতি বাড়ানোর কাজ

"প্রত্যাশিত প্রভাব" অনুমান। Phase A-তে মেপে নিশ্চিত করতে হবে।

| # | কাজ | প্রত্যাশিত প্রভাব | Owner | কোথায় |
| --- | --- | --- | --- | --- |
| S1 | UI `/api/search`-এর প্রমাণ দেখিয়ে সেই response-এর handoff token দিয়ে `/ask` চালাবে | generation শেষ হওয়ার আগেই প্রমাণ দেখা যায় | Rabbani (UI), Akram (API) | `apps/web/components/ask-workspace.tsx` |
| S2 | অল্প সময়ের জন্য server-side evidence snapshot রাখব। `/ask` অনুমোদিত snapshot থেকেই প্রমাণ নেবে | একই প্রশ্নে retrieval ও reranking একবার | Akram | `apps/api/app/routers/api.py` |
| S3 | Ollama-র model গরম রাখা (`OLLAMA_KEEP_ALIVE`; এখন default ৫ মিনিট)। মেপে দেখে `OLLAMA_NUM_CTX` 8192 থেকে 4096 | idle-এর পর model আবার load করার কয়েক সেকেন্ড বাঁচে | Akram (compose), Sojib (মাপা) | `docker-compose.yml`, `services/common/config.py` |
| S4 | বাংলা প্রশ্নে Groq-এও statement-selection prompt চালিয়ে তুলনা (এখন শুধু Ollama-তে চলে)। ভালো হলে default করা | output শত শত token থেকে ২০-এর কমে; invalid citation কমে | Sojib | `services/rag/generator.py` |
| S5 | Reranker: `RERANKER_POLICY=selective`, candidate 30 থেকে 10, `RERANKER_MAX_TOKENS` 256। CPU-তে ONNX int8, নাহলে GPU-তে | CPU-তে ৭–১৩ s থেকে কয়েক সেকেন্ডে; GPU-তে এক সেকেন্ডের অনেক কম (অনুমান) | Sojib | `services/rag/reranker.py` |
| S6 | অনুমোদিত প্রমাণ ও version মিলে গেলে যাচাই করা আগের উত্তর ফেরত দেওয়ার cache | generation লাগে না, lookup-এর সময় আলাদা করে মাপা যাবে | Akram | নতুন migration |
| S7 | Pilot-এর সাধারণ প্রশ্নের উত্তর আর সব Simplify section আগে থেকে তৈরি করে রিভিউ করা | ডেমোর প্রশ্নগুলো সবসময় তাৎক্ষণিক আর রিভিউ করা | Sojib (তৈরি), Nafisha (রিভিউ) | Simplify cache (#97) |
| S8 | Cold start: API সবসময় চালু থাকে এমন host-এ (§৮)। না পারলে UI-তে "server জাগছে" অবস্থা দেখানো | Render-এর প্রায় ১ মিনিটের wake এড়ানো | Mehedi, Rabbani | `render.yaml` |

**Evidence handoff।** `/search` server-signed, স্বল্পমেয়াদি token দেবে। তাতে ব্যবহারকারী ও session, কার্যকর scope, canonical query hash, `top_k`, evidence digest, active index version, expiry এবং nonce বাঁধা থাকবে। `/ask` signature, expiry ও replay যাচাই করে বর্তমান session এবং প্রতিটি নথির অনুমতি পুনরায় পরীক্ষা করবে। একই nonce-এ retry আগের কাজ ফেরত পাবে, নতুন generation শুরু করবে না। অসমর্থিত বা মেয়াদোত্তীর্ণ token থাকলে নতুন search দরকার।

**Answer cache।** Key-তে authorization scope ও grant revision, query hash ও ভাষা, evidence digest, নথি ও index version, prompt version, provider/model revision এবং validator version থাকবে। প্রতিটি hit-এ বর্তমান অনুমতি যাচাই হবে। Raw query cache-এ থাকবে না। Evidence retrieval, authorization, cache lookup এবং end-to-end সময় আলাদা করে মাপব। Tests-এ cross-user reuse, grant revocation, stale index, বদলানো evidence এবং token replay থাকবে।

## ৬. মান বাড়ানোর কাজ

### ৬.১ Retrieval

| # | কাজ | কেন | Owner |
| --- | --- | --- | --- |
| R1 | Hosted ডেমো-সহ সব জায়গায় hybrid সার্চ চালু করা | ইংরেজি recall 0.02 থেকে 0.64, MRR 0.43 থেকে 0.79 | Sojib, Akram (config ও egress) |
| R2 | Hosted-এ query embedding কোথায় হবে: (ক) সবসময় চালু CPU VM-এ `bge-m3`, এতে কোড বদলাতে হয় না, অথবা (খ) Cloudflare Workers AI-র `bge-m3`, এতে নতুন embedding backend আর নতুন index লাগবে | Render free-এর 512 MB RAM-এ `bge-m3` চলে না | Sojib (backend), Akram (egress-এর নিয়ম) |
| R3 | Reranker সবসময় চালু রাখা, কিন্তু S5-এর মতো দ্রুত করে | ইংরেজি recall আর MRR প্রায় ১০০% | Sojib |
| R4 | বাংলা-ইংরেজি প্রশাসনিক পরিভাষার একটা ছোট glossary (যেমন higher education → উচ্চশিক্ষা, deputation → প্রেষণ) দিয়ে lexical query বাড়ানো | LLM ছাড়া, প্রায় শূন্য খরচে ইংরেজি প্রশ্নের lexical recall বাড়ে। embedding বন্ধ থাকলেও কাজ করে | Nafisha (glossary), Sojib |
| R5 | `eval/search_compare.py` (#99) PostgreSQL আর GPU-তে চালিয়ে selective policy কত বার reranker বাদ দেয় আর তাতে কতটা ক্ষতি হয়, মাপা | নতুন tool-টা এখনো চালানো হয়নি | Sojib |

R2-এর (খ) পথে প্রশ্নটা বাইরে যায়। তাই ব্যক্তিগত তথ্যসহ প্রশ্ন, বা অপ্রকাশিত নথির index, বাইরে embed হবে না; সেক্ষেত্রে local embedding বা lexical সার্চ। নতুন backend-এর vector পুরোনো index-এর সাথে মেশানো যাবে না; `npm run index:build` দিয়ে নতুন versioned index লাগবে।

৬৮ প্রশ্নের retrieval ফল `all` split থেকে এবং ৩০ প্রশ্নের RTX ফল ইতিমধ্যে design-এ ব্যবহৃত। এগুলো development baseline। Phase A-তে মূল নথি ও তার সব edition-কে এক group ধরে train, dev ও test-এর versioned manifest lock করব। Model, prompt ও threshold dev-এ বাছাই হবে। স্বাধীন test set কেবল release gate-এ চালাব এবং ভাষা ও নথি অনুসারে sample count, metric ও নথি-ভিত্তিক 95% confidence interval প্রকাশ করব।

### ৬.২ উত্তর

| # | কাজ | কেন | Owner |
| --- | --- | --- | --- |
| A1 | GPU host-এ `eval/inference_compare.py` (#101) চালানো: baseline `qwen2.5:3b`-এর সাথে `qwen3.5:4b`, `qwen3.5:9b`, `gemma4:e4b`, `gemma4:12b` (shortlist: [AIBC readiness](../status/aibc-readiness.md)) আর Groq | কোন model কোন hardware-এ যথেষ্ট, সেটা না মেপে train করার সিদ্ধান্ত নেওয়া যায় না | Sojib, Mehedi (hardware) |
| A2 | LLM ছাড়া extractive উত্তর (ধাপ ৩): প্রমাণের বাক্যগুলো reranker দিয়ে score করা। dev split-এ calibrate করা threshold-এর উপরে থাকলে উত্তর, নাহলে abstain। Reranker বহুভাষিক, তাই ইংরেজি প্রশ্নেও কাজ করবে | উত্তর হুবহু উদ্ধৃতি, তাই বানানো তথ্যের সুযোগ নেই। quota লাগে না, CPU-তেও চলে | Sojib |
| A3 | একটা OpenAI-compatible adapter দিয়ে provider chain। Groq, OpenRouter, Gemini, Workers AI, vLLM আর Ollama সবাই এই ফরম্যাট বোঝে | একটা provider-এর quota শেষ হলেও উত্তর আসে | Sojib (adapter), Akram (egress test, readiness) |
| A4 | Shared budget store-এ minute/day quota ও per-user fairness, usage accounting এবং bounded retry | একাধিক worker থেকেও একই quota প্রয়োগ হবে | Sojib, Mehedi |

**Provider egress।** সব external inference ও embedding adapter একই boundary দিয়ে যাবে। সেখানে evidence classification ও query PII screening, provider/model allowlist, মোট সময়সীমা আর সংবেদনশীল লেখা বাদ দিয়ে telemetry প্রয়োগ হবে। Classification অনিশ্চিত হলে local path চলবে। 429, timeout, malformed response, সীমিত retry এবং private evidence বা PII প্রশ্ন outbound transport-এ না পৌঁছানোর tests পাস করার পরেই chain সক্রিয় হবে।

**A2-এর গ্রহণ শর্ত:** রিভিউ করা set-এ ভুল আত্মবিশ্বাসী উত্তর ≤ 1% আর কোনো exception বাদ না পড়া। শর্ত না মিললে ধাপ ৩ বাছাই করা বাক্যগুলো "প্রাসঙ্গিক অংশ" হিসেবে দেখাবে, উত্তর হিসেবে নয়।

Gemini-র OpenAI-compatible layer-এ `json_schema` নিয়ে মিশ্র রিপোর্ট আছে (§১৩)। Gemini যোগ করলে তার native API-র structured output দিয়ে পরীক্ষা করতে হবে।

## ৭. Model train করা

### ৭.১ কখন train করব (দুটো gate)

Roadmap বলছে নিজস্ব fine-tuning হবে তখনই, যখন training data-র অধিকার নিশ্চিত আর মাপা ঘাটতি আছে। তাই:

- **Gate 1, অধিকার:** `data/source_register.csv`-এ সব ৬টা উৎসের `license_status` এখনো `to-review`। Nafisha যেগুলোর ব্যবহার-অনুমতি নিশ্চিত করবেন, training data হবে শুধু সেগুলো থেকে। আর শুধু রিভিউ করা লেখা (`data/reviewed`) থেকে; OCR-এর ভুলসহ লেখা থেকে নয়, নাহলে model ভুলটাই শিখবে।
- **Gate 2, ঘাটতি:** A1-এর পর আমাদের hardware-এ চলে এমন সেরা model-ও যদি dev split-এ §২-এর উত্তরের লক্ষ্যের নিচে থাকে, তবেই answer model train হবে। Retrieval model-এর training ছোট আর সস্তা, তাই সেটা আগে শুরু হতে পারে।

### ৭.২ Data: guardrail দিয়ে ছাঁকা distillation

1. **প্রশ্ন তৈরি:** একটা বড় open-weight teacher model (Apache-2.0 license-এর, যেমন Qwen বা gpt-oss family) প্রতিটা section থেকে বাংলা আর ইংরেজিতে প্রশ্ন বানাবে: সরাসরি নিয়ম, শর্ত, exception, সংখ্যা বা সময়সীমা, সংশোধনী, আর "কাছাকাছি, কিন্তু উত্তর নেই" (একই বিষয়, ভিন্ন জনগোষ্ঠী বা সময়)। শেষ ধরনটা abstention শেখানোর জন্য জরুরি।
2. **উত্তর:** teacher production-এর ফরম্যাটেই উত্তর দেবে (statement ID বা grounded JSON)।
3. **ছাঁকা:** production-এর validator দিয়ে: `validate_citations`, `check_numbers_supported`, `check_claim_grounding` আর exception coverage। যেগুলো পাস করে, সেগুলো SFT data। একই prompt-এ যেগুলো ফেল করে, সেগুলো DPO-র negative। ফলে model শুধু সেই উত্তরগুলোই শেখে যা production-এর পরীক্ষায় টেকে।
4. **মানুষের যাচাই:** Nafisha একটা stratified sample (যেমন ১০%, কমপক্ষে ১০০টা) রিভিউ করবেন। ভুলের হার বেশি হলে generation prompt ঠিক করে আবার তৈরি।
5. **নথি ধরে split:** যে নথি evaluation-এ আছে, সেটা training-এ থাকবে না। `phase1-v3`-এর validation আর test প্রশ্ন কখনো training-এ যাবে না (dataset-এর holdout note দেখুন)।
6. **Provenance:** dataset-এর SHA-256, teacher model, prompt digest আর validator-এর version একটা manifest-এ থাকবে, এখন eval-এ যেমন রাখা হয়।

**বড় ঝুঁকি, ছোট corpus:** এখন মাত্র ৬টা নথি আর ৮৪ পৃষ্ঠা, তাই model বিষয়বস্তু মুখস্থ করে ফেলতে পারে। তাই শেখানো হবে **দক্ষতা**: হুবহু বাক্য বাছাই করা, দরকারে abstain করা আর exception না হারানো। বিষয়বস্তু নয়। দক্ষতাটা অন্য নথিতেও খাটে কি না দেখতে অন্য public Unicode উৎস (যেমন bdlaws) যোগ করে অদেখা নথিতে মাপা হবে।

### ৭.৩ কোনটা কোন ক্রমে

| ক্রম | কী train হবে | কেন | GPU ও সময় (অনুমান) | সফল হলে |
| --- | --- | --- | --- | --- |
| T1 | `bge-m3` embedding fine-tune (প্রশ্ন, সঠিক passage, কঠিন ভুল passage) | reranker ছাড়াই ইংরেজি recall বাড়ানো | Kaggle-এর free T4/P100 বা দলের GPU; এত ছোট data-য় এক ঘণ্টার কম | held-out-এ hybrid recall দুই ভাষাতেই ≥ 0.90 |
| T2 | `bge-reranker-v2-m3` fine-tune, তারপর ONNX int8-এ export | CPU-তে দ্রুত, মান বজায় রেখে | একই | rerank-এর recall বজায়, CPU-তে p95 ≤ 2 s |
| T3 | ৪B answer model (`qwen3.5:4b` বা `gemma4:e4b`), Unsloth QLoRA দিয়ে: statement selection, grounded JSON আর abstention | সরু কাজে ছোট model-কে বড় model-এর কাছাকাছি নেওয়া, আর নিজের মেশিনে চালানো | 4-bit QLoRA T4 (16 GB)-এ চলার কথা। GGUF export-এ বেশি memory লাগে, সেটা দলের মেশিনে করা ভালো | A1-এর baseline-এর চেয়ে বেশি accepted, কম invalid, আর ভুল আত্মবিশ্বাসী উত্তর ≤ 1% |
| T4 | (ঐচ্ছিক) validator-এ ফেল করা জোড়া দিয়ে DPO | invalid citation আরও কমানো | একই | T3-এর চেয়ে মাপা উন্নতি |

**Release-এর ধাপ:** GGUF Q4_K_M → `ollama create` → digest pin করা (`OLLAMA_MODEL_REVISION` আগে থেকেই আছে) → `npm run eval:phase1:compare` আর `inference_compare` → Nafisha-র রিভিউ → `npm run eval:phase1:release`। Weights repo-তে রাখা হবে না; রাখা হবে private model registry বা release asset-এ। প্রতিটা model-এর একটা model card থাকবে: base model, license, dataset SHA, training config আর eval-এর ফল।

**License:** শুধু Apache-2.0 বা সমান অনুমতির base আর teacher model। Gemma 4 Apache 2.0-এ প্রকাশিত। Qwen 3.5-এর license প্রতিটা model card-এ মিলিয়ে নিতে হবে। কোনো closed API-র output দিয়ে training করা যাবে না, যদি না তার terms সেটা স্পষ্টভাবে অনুমতি দেয়। Non-commercial license-এর model (কিছু reranker এমন) সরকারি product-এ ব্যবহার করা যাবে না।

OCR model-এর training Sojib-এর [accuracy strategy](../status/accuracy-strategy-2026-11-06.md)-তে আলাদা করে আছে; এই plan-এর অংশ নয়।

## ৮. Hosting: model host করা লাগবে কি, আর free-তে কোথায়

### ৮.১ সরাসরি উত্তর

- **শুধু গতির জন্য:** বাধ্যতামূলক না। Public নথির প্রশ্নে hosted API দ্রুত (আমাদের run-এ median 0.9 s)। সমস্যা quota, আর সেটা §৪-এর সিঁড়ি আর §৯-এর নিয়ম দিয়ে সামলানো যায়।
- **অপ্রকাশিত নথি, sovereignty আর quota ছাড়া নির্ভরযোগ্যতার জন্য:** হ্যাঁ, নিজের model লাগবে, আর সেটা **GPU-তে**। CPU-তে LLM আমাদের ১৫ সেকেন্ডের লক্ষ্যে পৌঁছায় না (§৩)।
- **Free GPU কোথায়:** সবসময় চালু থাকে এমন free GPU cloud নেই। Colab আর Kaggle notebook চালানোর জন্য, server চালানোর জন্য নয়। HF ZeroGPU-তে free account-এ দিনে কয়েক মিনিট। Modal-এর মাসিক credit-এর জন্য card লাগে। Cerebras-এর এখন স্থায়ী free tier নেই। **তাই ৳0-তে সেরা পথ দলের নিজের GPU মেশিন:** যেমন eval-এ ব্যবহার করা RTX 5090 (`cail-5090`), যদি lab সেখানে service চালানোর অনুমতি দেয়, নাহলে কোনো সদস্যের 8–12 GB বা তার বেশি VRAM-এর NVIDIA GPU।

### ৮.২ প্রস্তাবিত ৳0 topology

```text
Browser ──> Vercel (Next.js, Hobby)
              │ /api rewrite
              ▼
   API + MCP: এখন Render free; প্রস্তাব: সবসময় চালু CPU VM (Oracle Always Free)
     │  ├─ query embedding: VM-এ bge-m3 (অথবা public-এর জন্য Workers AI)
     │  └─ Neon PostgreSQL + pgvector
     │
     ├─ public নথি ──> hosted LLM chain: Groq → OpenRouter :free → Gemini free
     │                 (quota শেষ হলে পরেরটা, শেষে শুধু প্রমাণ)
     └─ যেকোনো নথি ──> দলের GPU মেশিন: Ollama বা vLLM, সাথে reranker
                       (Tailscale বা Cloudflare Tunnel দিয়ে; কোনো public port নয়)
```

API যদি Oracle VM-এ থাকে, তবে Tailscale দিয়ে GPU মেশিনে পৌঁছাতে কোড বদলাতে হয় না: `OLLAMA_BASE_URL`-এ মেশিনের private ঠিকানা দিলেই হয়। Cloudflare Tunnel ব্যবহার করলে Access service token-এর header পাঠাতে generator-এ ছোট একটা পরিবর্তন লাগবে।

### ৮.৩ বিকল্পগুলো

| বিকল্প | Free-তে কী পাওয়া যায় (১৩ ডিসেম্বর ২০২৬) | এখানে কাজে লাগবে কি | মন্তব্য |
| --- | --- | --- | --- |
| দলের GPU মেশিন + Tailscale বা Cloudflare Tunnel | hardware থাকলে ৳0 (বিদ্যুৎ বাদে) | **হ্যাঁ, LLM আর reranker-এর জন্য সেরা** | মেশিন বন্ধ থাকলে router ধাপ ০–৩-এ নামে। Ollama-র নিজের কোনো authentication নেই, তাই port কখনো খোলা যাবে না |
| Oracle Cloud Always Free (ARM VM) | আগে 4 OCPU ও 24 GB ছিল; জুন ২০২৬ থেকে 2 OCPU ও 12 GB হয়েছে বলে খবর | **হ্যাঁ, API, MCP, embedding আর ONNX reranker-এর জন্য** | সবসময় চালু থাকে, তাই ঘুমানোর সমস্যা নেই। পরিচয় যাচাইয়ে card লাগতে পারে। LLM-এর জন্য ধীর |
| Render free (এখন যা আছে) | 512 MB, ১৫ মিনিট idle থাকলে ঘুমায়, জাগতে প্রায় ১ মিনিট | চলবে, কিন্তু embedding চলবে না | ping দিয়ে জাগিয়ে রাখা চলবে না |
| Cloudflare Workers AI | দিনে 10,000 Neurons; pricing table অনুযায়ী `bge-m3`-এ প্রতি M token প্রায় 1,075 neurons | হ্যাঁ, public query embedding-এর জন্য | এখানকার reranker (`bge-reranker-base`) মূলত ইংরেজি আর চীনার জন্য, বাংলার জন্য নয় |
| Groq free | model অনুযায়ী দৈনিক সীমা; ১৪ ডিসেম্বর থেকে প্রতি model-এ দিনে ১০০ request বলে খবর (নিশ্চিত নয়) | হ্যাঁ, chain-এর প্রথম | শুধু public নথি |
| OpenRouter `:free` model | মিনিটে 20; credit না কিনলে দিনে 50 request | backup | শুধু public নথি; কিছু free endpoint prompt log করতে পারে |
| Gemini API free | model অনুযায়ী সীমা, AI Studio-তে দেখা যায়; free tier-এর data product উন্নয়নে ব্যবহার হতে পারে | backup | শুধু public নথি |
| Kaggle notebook | সপ্তাহে প্রায় ৩০ ঘণ্টা GPU (T4×2 বা P100) | **হ্যাঁ, training আর batch eval-এর জন্য** | server হিসেবে নয় |
| Colab free | T4, সময়ের নিশ্চয়তা নেই | training-এর backup | web UI বা server চালালে session বন্ধ হয়ে যায় |
| HF Spaces ও ZeroGPU | নতুন account-এ free cpu-basic সীমিত বলে রিপোর্ট; ZeroGPU দিনে প্রায় ৫ GPU-মিনিট | না | অনির্ভরযোগ্য |
| Modal | Starter-এ মাসে $30 credit, card লাগে | শুধু ডেমোর দিনে on-demand GPU, যদি card দেওয়া যায় | ৳0 নিশ্চিত নয় |
| Cerebras | স্থায়ী free tier নেই; trial-এ card লাগে | না | |

### ৮.৪ "সেরা cloud কোনটা?"

এক কথায় উত্তর নেই, কারণ প্রতিটা অংশের জন্য আলাদা free সেবা সেরা। ৳0-এর জন্য: web-এ Vercel, API-তে Oracle Always Free (না পেলে Render), database-এ Neon, embedding-এ VM অথবা Workers AI, public নথির LLM-এ Groq-chain, আর private LLM-এ দলের GPU। সরকারি production-এ বেছে নিতে হবে data residency আর অনুমোদন দেখে (সরকারি data centre বা অনুমোদিত cloud), brand দেখে নয়। সেটা roadmap-এর Phase 10-এর কাজ।

## ৯. Free quota টিকিয়ে রাখা

- Provider ও model অনুযায়ী একই shared store-এ requests/minute, tokens/minute এবং daily quota atomically reserve করব। Per-user limit রাখব এবং ফল ফেরার পর measured token usage দিয়ে reservation মিলিয়ে নেব।
- 429-এ `Retry-After` ও মোট সময়সীমা মেনে bounded retry হবে। ধারাবাহিক ব্যর্থতায় circuit breaker খুলবে, cooldown-এর পর একটি probe চলবে। ব্যর্থ হলে অনুমোদিত provider বা local path বেছে নেওয়া হবে।
- External provider সক্রিয় করার আগে তারিখসহ policy matrix-এ terms, retention, region, data-use, request/token limits, অনুমোদিত model এবং account owner লিখে যাচাই করতে হবে। §৮.৩-এর সংখ্যা প্রাথমিক তথ্য হিসেবে ব্যবহৃত হবে।
- ৬৮ প্রশ্নের eval run hosted free quota-তে চালানো হবে না। চলবে GPU মেশিনে, নাহলে কয়েক দিনে ভাগ করে। প্রতিদিন ১০০ request-এর সীমা সত্যি হলে একটা run-এই দিনের quota-র দুই-তৃতীয়াংশ শেষ হয়ে যাবে।
- বাংলা লেখায় token বেশি খরচ হয় (প্রায় ৩ অক্ষরে ১ token)। তাই excerpt ছেঁটে পাঠানো আর ছোট extractive output রাখা।
- **যা করা যাবে না:** quota এড়াতে একাধিক account বা key ঘুরিয়ে ব্যবহার করা (এটা terms ভঙ্গ), Render-কে ping দিয়ে জাগিয়ে রাখা, আর অপ্রকাশিত নথি কোনো free API-তে পাঠানো।

## ১০. সময়সূচি ও দায়িত্ব

২৬ ডিসেম্বরের Congress Day-তে যাওয়া হলে ✱ চিহ্নের কাজগুলো ২২ ডিসেম্বরের মধ্যে শেষ করতে হবে।

### Phase A: মাপা ও দ্রুত লাভ (১৪–২০ ডিসেম্বর)

| কাজ | Owner | শেষ হলে |
| --- | --- | --- |
| ✱ Groq, Gemini আর OpenRouter-এর console দেখে আসল সীমা লিখে রাখা | Mehedi | এই doc-এর §৮.৩ হালনাগাদ |
| ✱ GPU host ঠিক করা (`cail-5090`-এর অনুমতি বা অন্য GPU) আর tunnel বসানো | Mehedi, Akram | API থেকে GPU-র Ollama-তে authenticated call |
| ✱ GPU-তে `search_compare` আর `inference_compare` চালানো (A1, R5) | Sojib | report commit, baseline সংখ্যা |
| ✱ S1: UI-তে আগে প্রমাণ | Rabbani | প্রথম প্রমাণ p95 ≤ 2 s |
| ✱ S3 আর S5: keep-alive আর reranker-এর config | Akram, Sojib | warm p95 মাপা |
| ✱ R1 আর R2: hosted ডেমোতে hybrid | Sojib, Akram | hosted-এ ইংরেজি recall ≥ 0.6 |
| ✱ S7: ডেমোর প্রশ্ন আর Simplify আগে তৈরি ও রিভিউ | Sojib, Nafisha | ডেমোর প্রশ্নের উত্তর cache থেকে আসে |
| স্বাধীন release test set স্থির করা | Sojib, Nafisha | নথি ও edition অনুযায়ী versioned split manifest |

### Phase B: router, cache আর extractive উত্তর (২১ ডিসেম্বর – ৩ জানুয়ারি)

| কাজ | Owner | শেষ হলে |
| --- | --- | --- |
| A3 আর A4: provider chain, usage আর budget | Sojib, Akram | 429 পেলে পরের provider; egress test পাস |
| S2 আর S6: search cache আর answer cache | Akram | সার্চ দুবার চলে না; cache hit আর scope-এর test পাস |
| A2: LLM ছাড়া extractive উত্তর (experiment) | Sojib | dev split-এ calibrate, validation-এ একবার মাপা |
| R4: glossary | Nafisha, Sojib | রিভিউ করা কমপক্ষে ২০০টা শব্দ |
| Gate 1: data-র অধিকার | Nafisha | register-এ permitted use লেখা |

### Phase C: training (৪–২৪ জানুয়ারি)

| কাজ | Owner | শেষ হলে |
| --- | --- | --- |
| T1 আর T2: retrieval model | Sojib | held-out-এ দুই ভাষাতেই recall ≥ 0.90 |
| Data pipeline আর Nafisha-র sample রিভিউ | Sojib, Nafisha | dataset manifest আর রিভিউয়ের ফল |
| T3 (Gate 2 পাস হলে) | Sojib | §৭.৩-এর সফলতার শর্ত পূরণ |

### Phase D: pilot (২৫ জানুয়ারি – ফেব্রুয়ারি)

| কাজ | Owner | শেষ হলে |
| --- | --- | --- |
| GPU path-সহ staging, latency আর quota monitoring | Mehedi, Akram | ব্যবহারকারীর দিক থেকে latency-র SLI |
| অফিসার pilot-এ সময় আর প্রতি কাজের খরচ মাপা | Mehedi | roadmap §17-এর ফরম্যাটে report |

**Phase শুরুর শর্ত।** Provider chain চালু করার আগে §৬.২-এর egress tests ও §৯-এর policy matrix অনুমোদিত হতে হবে। যেকোনো tuning-এর আগে legal data-use approval লাগবে। Officer pilot-এর আগে স্বাধীন release test, rollback rehearsal এবং §২-এর latency SLO পাস করতে হবে। দলের GPU-এর নামযুক্ত owner, health checks, patching, rollback, incident response, ACL, authenticated service access এবং key rotation-এর প্রমাণ staging handoff-এ থাকবে।

## ১১. ঝুঁকি

| ঝুঁকি | প্রভাব | কীভাবে সামলাব |
| --- | --- | --- |
| Free tier হঠাৎ বদলায় | উত্তর তৈরি বন্ধ হয়ে যায় | provider chain, GPU আর ধাপ ০–৩; প্রতি সপ্তাহে console দেখা |
| GPU মেশিন বন্ধ, বা সেটা ধার করা | private path বন্ধ | router নিচের ধাপে নামে; UI-তে অবস্থা দেখায় |
| ছোট corpus-এ overfitting | অদেখা নথিতে খারাপ ফল | দক্ষতা শেখানো, নথি ধরে split, অদেখা নথিতে eval |
| Eval leakage | ভুলভাবে ভালো সংখ্যা | validation আর test training-এ নয়; Nafisha-র held-out set |
| Hosted provider-এ data যাওয়া | গোপনীয়তা ভঙ্গ | egress gate (আছে), ব্যক্তিগত তথ্যের পরীক্ষা, শুধু public নথি |
| License | আইনগত সমস্যা | Apache-2.0 model, model card |
| Extractive উত্তরের threshold ভুল | ভুল আত্মবিশ্বাসী উত্তর | গ্রহণ শর্ত ≤ 1%; না মিললে শুধু "প্রাসঙ্গিক অংশ" হিসেবে দেখানো |

## ১২. রিভিউতে যে সিদ্ধান্তগুলো দরকার

**Sojib-এর কাছে:**

1. §২-এর লক্ষ্যগুলো কি বাস্তবসম্মত?
2. উত্তর-সিঁড়ি (§৪) ঠিক আছে কি? বিশেষ করে A2, মানে LLM ছাড়া extractive উত্তর।
3. R2: hosted embedding কোথায় হবে, CPU VM-এ নাকি Workers AI-তে?
4. A3: `services/rag/groq.py`-কে একটা সাধারণ OpenAI-compatible adapter-এ বদলানো যায় কি?
5. Training-এর ক্রম (§৭.৩) আর Gate 2-এর শর্ত।
6. Phase A-র সময়সীমা কি বাস্তবসম্মত?

**দলের কাছে (Mehedi):** GPU host আর `cail-5090`-এর অনুমতি, Oracle account, আর public নথির জন্য কোন কোন hosted provider অনুমোদিত।

## ১৩. সূত্র

Free tier আর model-এর তথ্য (১৩ ডিসেম্বর ২০২৬-এ দেখা):

- Groq: [rate limits](https://console.groq.com/docs/rate-limits); ১৪ ডিসেম্বরের পরিবর্তনের খবর (third-party, নিশ্চিত নয়): [Activepieces](https://www.activepieces.com/blog/groq-free-tier-daily-request-limits-2026-guide), [AgentDeals](https://agentdeals.dev/vendor/groq)
- Gemini: [rate limits](https://ai.google.dev/gemini-api/docs/rate-limits), [pricing ও data use](https://ai.google.dev/gemini-api/docs/pricing), [OpenAI layer-এ structured output-এর সমস্যা](https://discuss.ai.google.dev/t/structured-output-not-working-via-the-openai-compatible-layer/108341)
- OpenRouter: [limits](https://openrouter.ai/docs/api-reference/limits)
- Cloudflare Workers AI: [pricing](https://developers.cloudflare.com/workers-ai/platform/pricing/), [bge-m3](https://developers.cloudflare.com/workers-ai/models/bge-m3/)
- Oracle: [Always Free resources](https://docs.oracle.com/en-us/iaas/Content/FreeTier/resourceref.htm), [সীমা কমানোর খবর (InfoQ)](https://infoq.com/news/2026/07/oracle-cloud-free-tier-limits/)
- Render: [free services](https://render.com/docs/free)
- Hugging Face: [ZeroGPU](https://huggingface.co/docs/hub/spaces-zerogpu), [free CPU নিয়ে forum-এর অভিযোগ](https://discuss.huggingface.co/t/official-community-complaint-revert-free-cpu-basic-spaces-and-remove-anti-developer-sdk-restrictions/177703)
- Kaggle ও অন্যান্য free GPU (third-party): [gpuperhour](https://gpuperhour.com/blog/free-cloud-gpus-and-credits)
- Colab: [FAQ](https://research.google.com/colaboratory/faq.html)
- Modal: [pricing](https://modal.com/pricing)
- Cerebras: [rate limits](https://inference-docs.cerebras.ai/support/rate-limits)
- Gemma 4-এর license: [Google Open Source Blog](https://opensource.googleblog.com/2026/03/gemma-4-expanding-the-gemmaverse-with-apache-20.html)
- Unsloth: [Gemma 4 training](https://unsloth.ai/docs/models/gemma-4/train), [notebooks](https://unsloth.ai/docs/get-started/unsloth-notebooks)

Repository-র সূত্র: [`services/rag/generator.py`](../../services/rag/generator.py), [`services/rag/retriever.py`](../../services/rag/retriever.py), [`services/rag/reranker.py`](../../services/rag/reranker.py), [`services/rag/groq.py`](../../services/rag/groq.py), [`apps/api/app/routers/api.py`](../../apps/api/app/routers/api.py), [`render.yaml`](../../render.yaml), [`eval/inference_compare.py`](../../eval/inference_compare.py), [`eval/search_compare.py`](../../eval/search_compare.py), [`eval/reports/`](../../eval/reports/)।
