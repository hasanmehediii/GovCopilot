# GovCopilot: ফ্রি ডেমো হোস্টিং ও AI মডেলের পরিকল্পনা

যাচাইয়ের তারিখ: **১২ নভেম্বর ২০২৬ — Asia/Dhaka**।

এই নোট বর্তমান repository এবং সেবাদাতাদের প্রকাশিত তথ্য দেখে লেখা। এটি একটি deployment পরিকল্পনা; এখানে বর্ণিত cloud AI, object storage ও authentication পরিবর্তনগুলো এখনো এই কাজের অংশ হিসেবে বাস্তবায়ন বা live পরীক্ষা করা হয়নি। Free quota, model availability ও account eligibility বদলাতে পারে; deploy করার দিন dashboard মিলিয়ে নেবেন।

## ১. আপনার জন্য প্রস্তাবিত প্রথম সেটআপ

**সীমিত ব্যবহারসহ ব্যক্তিগত/শিক্ষামূলক ডেমোর জন্য: Vercel + Render API + Render MCP + Neon + Gemini API Free।** শুরুতে embeddings এবং cloud acquisition worker বন্ধ রাখুন। নিজের কম্পিউটারে OCR/ingestion করে অনুমোদিত ছোট corpus প্রস্তুত করুন। PDF-এর স্থায়ী কপি রাখুন object storage-এ।

| অংশ | কোথায় রাখবেন | এখনকার সিদ্ধান্ত |
| --- | --- | --- |
| Next.js web | Vercel Hobby | ব্যক্তিগত/non-commercial ডেমোর জন্য |
| FastAPI API | Render Free Web Service | GHCR Python image, API startup command |
| MCP server | আরেকটি Render Free Web Service | একই GHCR image, MCP startup command; authentication যোগ করতে হবে |
| PostgreSQL ও document chunks | Neon Free | API ও MCP একই database ব্যবহার করবে |
| Vector search | Neon-এর pgvector | extension থাকবে; প্রথমে embeddings বন্ধ |
| উত্তর তৈরির AI | Gemini API Free | provider adapter যোগ করার পর; Groq বিকল্প |
| মূল PDF ও reviewed OCR artifacts | Neon Object Storage | S3-compatible storage adapter যোগ করতে হবে |
| OCR ও acquisition | নিজের PC/Docker | ডেমোর জন্য আগে থেকে corpus প্রস্তুত করুন |
| Redis | আপাতত বাদ; দরকার হলে Upstash Free | বর্তমান Q&A-তে বাধ্যতামূলক নয় |
| MongoDB Atlas | এখন প্রয়োজন নেই | বর্তমান codebase MongoDB ব্যবহার করে না |

Free allowance-এর মধ্যে cloud bill শূন্য রাখা সম্ভব; **সব feature-সহ সারাক্ষণ চালু, স্থায়ী ও নির্ভরযোগ্য production service এই পরিকল্পনার দাবি নয়**। নিজের PC ব্যবহার করলে বিদ্যুৎ ও ইন্টারনেটের খরচ থাকবে।

## ২. কোন সেবার কী সীমা আছে

### Vercel: web

Hobby personal/non-commercial ব্যবহারের জন্য। একটি সরকারি প্রতিষ্ঠানের বাস্তব কার্যক্রমে ব্যবহার শুরু হলে শুধু “ব্যবহারকারী কম” বলে Hobby উপযুক্ত ধরে নেবেন না। বর্তমান allowance-এ মাসে 100 GB Fast Data Transfer আছে; অন্যান্য resource-এর আলাদা সীমা আছে। [Hobby plan](https://vercel.com/docs/plans/hobby), [ব্যবহারের শর্ত](https://vercel.com/legal/terms)

Vercel-এ এই Next.js app Git source থেকে deploy করুন। GHCR-এর `govcopilot-web` image এই deployment flow-তে প্রয়োজন হবে না।

### Render: API এবং MCP

Free instance-এ 512 MB RAM। ১৫ মিনিট inbound traffic না থাকলে service sleep করে; আবার চালু হতে প্রায় এক মিনিট লাগতে পারে। Free service-এ persistent disk ও incoming private-network traffic নেই। দুই service-এর মধ্যে public HTTPS URL ব্যবহার করতে হবে। [Compute pricing](https://render.com/pricing), [Free service limits](https://render.com/docs/free)

**মাসে 750 free instance-hours পুরো workspace-এর জন্য, প্রতিটি service-এর জন্য আলাদা নয়।** উদাহরণ: ৩০ দিনের মাসে API ও MCP দুটিই সবসময় চললে প্রায় `2 × 24 × 30 = 1440` instance-hours লাগবে। কম ব্যবহার ও sleep থাকলে ডেমো চলতে পারে; quota শেষ হলে service suspend হতে পারে। মাসিক bandwidth/build usage-ও আলাদা করে দেখুন। [Render Free](https://render.com/docs/free)

তাই free quota ধরে রাখতে কৃত্রিম keep-alive ping দিয়ে service সারাক্ষণ জাগিয়ে রাখাকে এই পরিকল্পনার অংশ করবেন না।

### Neon: PostgreSQL, pgvector এবং PDF storage

বর্তমান pricing অনুযায়ী Free project-এ **1 GB database storage**, মাসে **100 CU-hours compute**, এবং **5 GB Object Storage** আছে। পুরোনো নথিতে 0.5 GB database quota দেখা যেতে পারে; ২ অক্টোবর ২০২৬-এর ঘোষণায় সেটি 1 GB হয়েছে। Compute scale-to-zero হওয়ায় প্রথম connection-এ বিলম্ব হতে পারে। [বর্তমান pricing](https://neon.com/pricing), [quota পরিবর্তনের ঘোষণা](https://neon.com/blog/neon-free-plan-1-gb-per-project)

pgvector সমর্থিত। আলাদা vector database কেনার দরকার নেই। PDF binary database table-এ না রেখে object storage-এ রাখুন; database-এ metadata, page text/chunks এবং প্রয়োজন হলে embeddings রাখুন। [pgvector documentation](https://neon.com/docs/extensions/pgvector)

### Upstash: প্রয়োজন হলে Redis

বর্তমান Free plan: 256 MB data, মাসে 500K commands এবং 10 GB bandwidth। বর্তমান backend `redis.asyncio` ব্যবহার করে; তাই provider-এর **TLS Redis connection URL**, অর্থাৎ `rediss://...`, প্রয়োজন। HTTP REST URL/token সরাসরি `REDIS_URL` হিসেবে কাজ করবে না। [Upstash pricing](https://upstash.com/pricing/redis), [Redis connection URL](https://redis.io/docs/latest/develop/clients/connection-urls/)

এই repository-তে Redis মূলত optional dependency diagnostic। Acquisition queue PostgreSQL-এ থাকে; Redis যোগ করলেই worker চালু হবে না। শুরুতে Upstash account তৈরি না করলেও Q&A চালানোর পরিকল্পনা করা যায়।

### MongoDB Atlas: এখন বাদ

বর্তমান application SQLAlchemy, PostgreSQL, pgvector এবং SQL job queue ব্যবহার করে। MongoDB connection বা MongoDB-নির্ভর feature নেই। শুধু architecture বড় দেখানোর জন্য দ্বিতীয় database যোগ করলে migration, backup ও consistency-এর কাজ বাড়বে।

## ৩. AI মডেল: আপনার মূল প্রশ্নের উত্তর

**শুরুতে free hosted inference API ব্যবহার করুন। Render Free-তে Ollama/Qwen model host করার পরিকল্পনা করবেন না।** বর্তমান Qwen মডেলের weights ও runtime-এর জন্য 512 MB RAM বাস্তবসম্মত নয়; MCP server নিজে LLM host নয়। Hosted API ব্যবহার করলে model provider compute চালায়, আপনার API শুধু প্রয়োজনীয় প্রশ্ন ও source excerpts পাঠায়।

| বিকল্প | ফ্রি সুযোগ | এই প্রকল্পে ব্যবহার |
| --- | --- | --- |
| Gemini Developer API | নির্বাচিত model-এর free input/output, quota সাপেক্ষে | প্রথমে পরীক্ষা করার পছন্দ |
| GroqCloud Free | account/model অনুযায়ী request ও token limits | দ্বিতীয় provider হিসেবে পরীক্ষা |
| Cloudflare Workers AI Free | দিনে 10,000 neurons; সব model free নয় | আরও একটি বিকল্প |
| নিজের PC-তে Ollama | cloud inference bill নেই | স্থানীয় ডেমো ও private/local processing |

### প্রথম পছন্দ: Gemini API Free

[Google AI Studio](https://aistudio.google.com/) থেকে API key নিন। যাচাইয়ের সময় pricing page-এ `gemini-3.8-flash`-এর Standard input/output free দেখানো হয়েছে। Deploy করার দিন নিজের account-এ model access এবং free quota দেখে model ID নির্বাচন করবেন। বাংলাদেশ supported region-এর তালিকায় আছে; account verification/অন্যান্য eligibility প্রযোজ্য হতে পারে। [Pricing](https://ai.google.dev/gemini-api/docs/pricing), [Supported regions](https://ai.google.dev/gemini-api/docs/available-regions)

Free মানে unlimited নয়। RPM, input tokens/minute এবং requests/day—যেকোনো একটি quota আগে শেষ হতে পারে। নির্দিষ্ট “প্রতিদিন এতজন ব্যবহারকারী” প্রতিশ্রুতি দেওয়া যাচ্ছে না; প্রশ্নের দৈর্ঘ্য, excerpts ও account limit অনুযায়ী সক্ষমতা বদলাবে। নিজের project-এর active limits দেখুন। [Rate limits](https://ai.google.dev/gemini-api/docs/rate-limits)

Free tier-এর content product improvement-এ ব্যবহার হতে পারে। এই demo-তে শুধু প্রকাশ্য সরকারি নথি ও synthetic প্রশ্ন রাখুন; ব্যক্তিগত, গোপন বা অফিসের অপ্রকাশিত তথ্য পাঠাবেন না। Hosted API ব্যবহার করলে নির্বাচিত excerpts provider-এর কাছে যাবে—বর্তমান local-only processing-এর বৈশিষ্ট্য বদলাবে। [Data-use তথ্য](https://ai.google.dev/gemini-api/docs/pricing)

### দ্বিতীয় পছন্দ: GroqCloud Free

Groq console-এর Free tier-এ model access ও **আপনার account-এর** limits দেখে নিন। বর্তমান catalog-এ `qwen/qwen3.8-27b` এবং `openai/gpt-oss-20b` আছে। এগুলো candidate; বাংলায় সরকারি নথির জন্য কোনটি ভালো, এই repository-তে তা live benchmark করা হয়নি। [Model catalog](https://console.groq.com/docs/models), [Limits](https://console.groq.com/docs/rate-limits), [Free/Developer tiers](https://console.groq.com/docs/billing-faqs)

পুরোনো tutorial দেখে model ID কপি করবেন না। উদাহরণস্বরূপ কিছু Llama ও পুরোনো Qwen model Free/Developer ব্যবহারের জন্য ইতিমধ্যে deprecate হয়েছে। [Deprecations](https://console.groq.com/docs/deprecations)

### তৃতীয় বিকল্প: Cloudflare Workers AI

Free plan-এ দিনে 10,000 neurons; neurons মানে requests নয়—model ও token usage অনুযায়ী খরচ হয়। কিছু বড় model paid billing method চায়। Free-compatible model বেছে JSON output ও বাংলার মান পরীক্ষা করতে হবে। [Pricing](https://developers.cloudflare.com/workers-ai/platform/pricing/), [Model catalog](https://developers.cloudflare.com/workers-ai/models/)

### নিজের PC-তে Ollama রাখলে

বর্তমান code-এর সঙ্গে সবচেয়ে কাছাকাছি পথ হলো নিজের PC-তে Ollama চালানো। কিন্তু cloud API থেকে `localhost:11434` আপনার PC-তে পৌঁছায় না। Cloud থেকে ব্যবহার করতে authenticated secure connectivity, PC uptime ও পর্যাপ্ত upload দরকার হবে। কেবল public port খুলে Ollama প্রকাশ করবেন না। প্রথম cloud demo-র জন্য hosted free API তুলনামূলক সহজ; পুরো local demo-র জন্য বর্তমান Ollama flow রাখুন।

Chat website-এর free account পাওয়া আর application থেকে ব্যবহারযোগ্য free API quota পাওয়া আলাদা বিষয়। এই app-এর জন্য API access প্রয়োজন।

## ৪. Generation এবং embeddings আলাদা রাখুন

উত্তর লেখার model এবং passage খোঁজার embedding model আলাদা কাজ করে। Gemini/Groq-তে generation চালু করলেই বর্তমান BGE-M3 embeddings-এর বিকল্প তৈরি হয় না।

প্রথম deployment-এ API, MCP এবং ingestion environment-এ রাখুন:

```dotenv
ENABLE_EMBEDDINGS=false
ENABLE_ACQUISITION_JOBS=false
ASK_MAX_CONCURRENT=1
```

এতে PostgreSQL lexical/full-text retrieval থাকবে। অর্থের মিল আছে কিন্তু শব্দের মিল কম—এমন প্রশ্নে retrieval দুর্বল হতে পারে; sample Bangla প্রশ্ন দিয়ে পরীক্ষা করুন। Model-কে নিজের জ্ঞান থেকে উত্তর বানাতে দিয়ে এই ঘাটতি ঢাকবেন না।

পরে multilingual embeddings যোগ করতে চাইলে query ও document—দুই দিকেই একই model/version/dimensions ব্যবহার করুন। বর্তমান schema ও ingestion 1024-dimensional BGE-M3 ধরে; অন্য dimension-এর model শুধু env বদলে বসানো যাবে না। Adapter/schema পরিবর্তন ও corpus reindexing লাগতে পারে।

বর্তমান implementation: [retrieval](../../services/rag/retriever.py), [embeddings](../../services/rag/embeddings.py), [ingestion](../../services/ingestion/embed_and_index.py)।

## ৫. প্রস্তাবিত request flow

```text
ব্যবহারকারীর browser
        |
        v
Vercel: Next.js web + /api rewrite
        |
        v
Render: FastAPI + LangGraph ------> Gemini / Groq API
        |                          শুধু প্রশ্ন + নির্বাচিত excerpts
        v
Render: MCP server
        |
        v
Neon PostgreSQL: metadata + chunks + SQL search

Render API ----> Object Storage: hash-verified source PDF
নিজের PC -----> OCR/review/ingestion ----> Neon + Object Storage
```

AI provider-কে সরাসরি MCP tool চালানোর ক্ষমতা দেওয়ার প্রয়োজন নেই। বর্তমান retrieval → generation → citation validation flow বজায় রাখুন।

## ৬. বর্তমান কোডে যেসব পরিবর্তন আগে লাগবে

**শুধু hosting account এবং কয়েকটি environment variable বসালেই বর্তমান V1 এই পরিকল্পনায় পুরো কাজ করবে না।**

| পরিবর্তন | কেন লাগবে | বর্তমান অবস্থা |
| --- | --- | --- |
| Hosted LLM provider adapter | বর্তমান generator `/api/chat` Ollama format ব্যবহার করে | করতে হবে |
| Provider অনুযায়ী readiness | health এখন `/api/tags` দিয়ে Ollama পরীক্ষা করে | করতে হবে |
| Provider অনুযায়ী model metadata/UI | cloud provider চললেও local Ollama label দেখানো ঠিক হবে না | করতে হবে |
| MCP authentication ও API-side credentials | Free Render MCP public URL-এ থাকবে | করতে হবে |
| API-তে demo access control ও request limits | public AI quota অনিয়ন্ত্রিতভাবে খরচ ঠেকাতে | করতে হবে |
| PDF storage adapter অথবা verified startup restore | source viewer এখন স্থানীয় `data/raw` পড়ে | করতে হবে |
| Durable/shared audit anchor | anchor এখন স্থানীয় file; আলাদা ephemeral server-এ স্থায়ী নয় | পূর্ণ audit assurance-এর আগে করতে হবে |
| Cold-start handling | বর্তমান MCP call budget 30s; discovery budget 5s | demo deployment-এ পরীক্ষা/সমন্বয় দরকার |

Generator adapter-এ বর্তমান `answer` + `citations` JSON contract, Pydantic validation, source quote check, unsupported number/claim check ও abstention বজায় রাখুন। Gemini structured output ব্যবহার করা যায়, তবে JSON schema সঠিক হওয়া তথ্য সত্য হওয়ার প্রমাণ নয়। Quota/timeout হলে evidence দেখিয়ে `model_unavailable` ফেরান; স্বয়ংক্রিয়ভাবে paid endpoint-এ যাবেন না। [Structured output](https://ai.google.dev/gemini-api/docs/structured-output)

প্রস্তাবিত configuration-এর উদাহরণ:

```dotenv
# প্রস্তাবিত: বর্তমান Settings-এ এখনো এগুলো যোগ করা নেই।
# এই block কপি করলেই Gemini চালু হবে না।
LLM_PROVIDER=gemini
LLM_MODEL=gemini-3.8-flash
GEMINI_API_KEY=<server-side-secret>
```

বর্তমান Pydantic settings অজানা env field উপেক্ষা করে। তাই `LLM_PROVIDER` বা `GEMINI_API_KEY` বসিয়েই কাজ হচ্ছে ধরে নেওয়া বিশেষভাবে ভুল হবে। `OLLAMA_BASE_URL`-এ Gemini/Groq endpoint বসালেও তাদের request/response format ও authentication মেলে না।

সম্পর্কিত code: [generator](../../services/rag/generator.py), [settings](../../services/common/config.py), [readiness](../../apps/api/app/routers/api.py), [MCP client](../../apps/api/app/services/mcp_client.py), [PDF reader](../../services/common/source_files.py), [audit](../../services/mcp_server/audit.py)।

## ৭. ধাপে ধাপে deployment checklist

### ধাপ ১: Neon database ও storage

1. Free project তৈরি করুন; Render-এর কাছাকাছি region বেছে নিন, যেখানে account-এ পাওয়া যায়।
2. API ও MCP-এর জন্য একই database/branch রাখুন। Connection string-এর TLS parameters সংরক্ষণ করুন; SQLAlchemy URL-এ `postgresql+psycopg://` driver ব্যবহার করুন।
3. Runtime-এ pooled endpoint ব্যবহার করা যায়; migrations/backup-এর জন্য direct endpoint আলাদা রাখুন। Provider-এর সম্পূর্ণ TLS parameters কপি করুন, password URL-encode হওয়া নিশ্চিত করুন। [Connection details](https://neon.com/docs/connect/connect-from-any-app)
4. নিজের PC থেকে সঠিক deployment revision checkout করে **একবার** migration চালান; API এবং MCP একসঙ্গে migration শুরু করবে না।

```powershell
# <...> বদলে Neon dashboard-এর direct connection string বসান।
# terminal output বা repository-তে আসল secret রাখবেন না।
$env:DATABASE_URL = "postgresql+psycopg://<user>:<encoded-password>@<direct-host>/<db>?sslmode=require"
npm run db:migrate
```

Migration বর্তমানে `CREATE EXTENSION IF NOT EXISTS vector` চালায়। Migration শেষে schema revision পরীক্ষা করুন।

5. Neon Object Storage-এ মূল PDF ও reviewed artifacts upload করুন। বর্তমানে 5 GB free allowance দেখানো হয়েছে; bucket/endpoint ও scoped S3 credentials dashboard/API থেকে নিন। [Storage allowance](https://neon.com/pricing), [Storage authentication](https://github.com/neondatabase/website/blob/main/content/docs/storage/authentication.md)
6. বর্তমান local PDF reader-এর জন্য object-storage adapter অথবা hash-verified local restore লাগবে। Adapter না হওয়া পর্যন্ত PDF viewer কাজ করছে বলবেন না। API response-এ শুধু storage URL বসিয়ে hash verification বাদ দেবেন না।

বিকল্প: Supabase Storage Free-তে 1 GB file storage আছে; inactivity-তে project pause হতে পারে। Neon storage আপনার account/region-এ ব্যবহারযোগ্য না হলে এটি বিবেচনা করুন। দ্বিতীয় PostgreSQL database চালু করার দরকার নেই। [Supabase pricing](https://supabase.com/pricing), [Pausing](https://supabase.com/docs/guides/platform/free-project-pausing)

### ধাপ ২: ছোট reviewed corpus প্রস্তুত করুন

নিজের PC-তে acquisition/OCR চালিয়ে human review শেষ করুন। Cloud demo database-এ পুরো বড় corpus-এর বদলে নির্বাচিত public documents index করুন। সরকারি উৎস, page numbers ও SHA-256 বজায় রাখুন।

```powershell
# DATABASE_URL এখানে demo Neon database; ভুল database-এ চালাবেন না।
$env:ENABLE_EMBEDDINGS = "false"
npm run ingest
```

Ingestion-এ manifest থেকে বাদ পড়া source-এর indexed rows সরানো হতে পারে। তাই যে database-এ কাজ করবেন, তার সঙ্গে মেলে এমন approved manifest ব্যবহার করুন; গুরুত্বপূর্ণ data থাকলে আগে backup নিন।

PDF এবং text local PC-তে backup রাখুন। Render restart-এর পরও viewer-এর একই PDF খুলছে কি না পরীক্ষা করুন। **বর্তমান GHCR images-এ আপনার local PDFs/corpus থাকে না**; `.dockerignore`-এ raw/processed/local data বাদ দেওয়া আছে।

### ধাপ ৩: Render-এ MCP

Free **Web Service** তৈরি করুন। এই ধাপে আলাদা MCP package বাধ্যতামূলক নয়; Python image-এ server code আছে। Role নির্ধারণ করে startup command। [Prebuilt image deployment](https://render.com/docs/deploying-an-image)

```text
Image: ghcr.io/hasanmehediii/govcopilot-api:<reviewed-release-tag>
```

Hosted AI/storage/auth পরিবর্তনসহ reviewed নতুন release ব্যবহার করুন; বর্তমান `v1`-এ ওই পরিবর্তনগুলো নেই। Private GHCR package হলে Render-এ প্রয়োজনীয় read-only registry credential দিন।

Docker Command:

```sh
/bin/sh -c 'export MCP_HOST=0.0.0.0 MCP_PORT="$PORT"; exec python -m services.mcp_server.server'
```

`$PORT` shell-এ expand করতে `/bin/sh -c` ব্যবহৃত হয়েছে। Environment field-এ literal `$PORT` লিখলেই expansion হবে ধরে নেবেন না। [Docker command configuration](https://render.com/docs/docker)

বর্তমানে সমর্থিত environment-এর উদাহরণ:

```dotenv
DATABASE_URL=postgresql+psycopg://<user>:<encoded-password>@<pooled-host>/<db>?sslmode=require
MCP_ALLOWED_HOSTS=["govcopilot-mcp.onrender.com","govcopilot-mcp.onrender.com:*","127.0.0.1:*"]
ENABLE_EMBEDDINGS=false
ENABLE_ACQUISITION_JOBS=false
```

Domain নিজের service অনুযায়ী বদলাবেন। Host/Origin checks authentication নয়। Client credential/authentication middleware বাস্তবায়ন করে তারপর internet-facing MCP tool access দিন; browser-এ MCP secret দেবেন না।

### ধাপ ৪: Render-এ API

দ্বিতীয় Free Web Service-এ একই reviewed Python image ব্যবহার করুন। Docker Command:

```sh
/bin/sh -c 'exec python -m uvicorn app.main:app --host 0.0.0.0 --port "$PORT" --no-access-log'
```

বর্তমানে সমর্থিত environment-এর উদাহরণ:

```dotenv
DATABASE_URL=postgresql+psycopg://<user>:<encoded-password>@<pooled-host>/<db>?sslmode=require
MCP_URL=https://govcopilot-mcp.onrender.com/mcp
API_ALLOWED_HOSTS=["govcopilot-api.onrender.com","127.0.0.1","localhost"]
CORS_ORIGINS=["https://govcopilot.vercel.app"]
ENABLE_EMBEDDINGS=false
ENABLE_ACQUISITION_JOBS=false
ASK_MAX_CONCURRENT=1
```

Provider adapter যোগ করার পরে Gemini key/model settings **API service-এর server-side secrets** হিসেবে দিন। Generation API-তে হয়; MCP-তে ওই key দেওয়ার প্রয়োজন নেই। Object storage access-ও যে process প্রয়োজন, শুধু তাকে দিন।

Health path হিসেবে এই repository-তে `/api/health` আছে। এটি dependency খারাপ হলেও HTTP 200-সহ `degraded` দিতে পারে; deploy success-কে functional readiness ভাববেন না। আলাদাভাবে `/api/ready`, একটি আসল query এবং citations পরীক্ষা করুন। Provider-aware readiness না হলে Gemini কাজ করলেও পুরোনো Ollama check ব্যর্থ থাকবে।

Render Free-এ paid pre-deploy command ধরে migration পরিকল্পনা করবেন না। উপরের local migration step ব্যবহার করুন। [Pre-deploy availability](https://render.com/docs/deploys)

### ধাপ ৫: Vercel-এ web

1. Repository import করুন; framework **Next.js**, Root Directory **`apps/web`**।
2. npm workspaces/root lockfile পাওয়া নিশ্চিত করুন; প্রয়োজন হলে “Include source files outside of the Root Directory in the Build Step” চালু রাখুন। Next.js-এর detected install/build settings দিয়ে শুরু করুন; build log যাচাই করুন। [Monorepo guide](https://vercel.com/docs/monorepos), [Root-directory FAQ](https://vercel.com/docs/monorepos/monorepo-faq)
3. Vercel project-এ নিচের variable দিন, তারপর redeploy করুন:

```dotenv
API_URL=https://govcopilot-api.onrender.com
```

এটি `/api` ছাড়া base URL; `next.config.ts` নিজে `/api/:path*` যোগ করে। বর্তমান rewrite destination build configuration-এ ব্যবহৃত হয়, তাই API URL বদলানোর পর redeploy করুন।

4. Web domain API-এর allowlist/CORS settings-এ মিলিয়ে দিন। API key, database URL, Redis password বা MCP credential কোনো `NEXT_PUBLIC_*` variable-এ দেবেন না।

### ধাপ ৬: Upstash চাইলে

API service-এ provider-এর Redis TLS connection string দিন:

```dotenv
REDIS_URL=rediss://<user>:<encoded-password>@<redis-host>:<port>
```

Provider-এর আসল username, port ও TLS settings ব্যবহার করুন; certificate verification বন্ধ করবেন না। Redis optional হওয়ায় এই ধাপ বাদ থাকলে diagnostic-এ unavailable দেখাতে পারে, কিন্তু তাকে required dependency বানানোর প্রয়োজন নেই।

## ৮. Free deployment-এ যেসব বিষয় আলাদা করে পরীক্ষা করবেন

### Cold start ও timeout

দুই Render service ঘুমিয়ে থাকলে প্রথম request-এ API এবং MCP দুটিই জাগতে হবে। বর্তমান MCP discovery timeout 5s, tool-call budget 30s; Render wake-up তার চেয়ে বেশি হতে পারে। Demo শুরুতে service জেগেছে কি না দেখুন; UI-তে bounded retry ও স্পষ্ট warm-up state যোগ করা ভালো। এক request অনির্দিষ্ট সময় অপেক্ষা করবে না।

Vercel external rewrite-এর সর্বোচ্চ timeout **120s**। Repository-র Next.js `proxyTimeout=180000` Vercel platform limit বাড়ায় না। Cold start + inference 120s ছাড়ালে request ব্যর্থ হতে পারে। প্রয়োজন হলে কাজ submit/poll করার flow বা সরাসরি authenticated API request বিবেচনা করতে হবে। [Vercel limits](https://vercel.com/docs/limits)

### PDF ও audit persistence

Neon database টিকে থাকলেও Render-এর local file টিকে থাকে না। PDF viewer ও audit anchor আলাদা সমস্যা: PDF object storage থেকে পড়া/restore করা যায়, কিন্তু concurrent audit anchor update-এর জন্য shared durable storage এবং সঠিক locking/atomic update design দরকার। শুধু একই path দুই service-এ দিলেই file shared হয় না।

Audit assurance সম্পূর্ণ না হওয়া পর্যন্ত demo-র সীমাবদ্ধতা প্রকাশ করুন। Audit verification “পাস” করাতে warning গোপন করা বা প্রতিবার startup-এ anchor reset করা এই পরিকল্পনার অংশ নয়।

### Model ও quota পরীক্ষা

২০–৩০টি representative Bangla প্রশ্ন দিয়ে retrieval, ঠিক PDF page, exact quote, unsupported প্রশ্নে abstention এবং provider timeout পরীক্ষা করুন। এটি ছোট acceptance sample; model-এর সরকারি/আইনি নির্ভুলতা প্রমাণের benchmark নয়। Token budget সীমিত রাখুন, একই request-এর অনিয়ন্ত্রিত retry বন্ধ রাখুন এবং quota শেষ হলে evidence-only ফল দিন।

## ৯. Cloud-এ সব feature এখনই চালাতে চাইলে

Free Render-এর স্থায়ী worker/disk ধরে continuous acquisition/OCR চালানো এই পরিকল্পনায় নেই। প্রথম ডেমোতে public upload/collection trigger বন্ধ রাখুন; PC-তে corpus refresh করে আবার index করুন।

একটি Free Render service-এ API ও MCP colocate করলে shared free-hours-এর চাপ কমতে পারে। তবে বর্তমান startup command দিয়ে তা হয় না—ASGI mounting বা process supervision, internal routing, health handling ও resource measurement লাগবে। এটি পরের একটি implementation option; এই নোটে তৈরি করা হয়নি।

যদি সব feature, continuous background processing, persistent audit এবং নির্ভরযোগ্য uptime একসঙ্গে দরকার হয়, free-only constraint শিথিল করতে হবে অথবা নিজের নির্ভরযোগ্য hardware চালাতে হবে।

## ১০. পরে production-এ যাওয়ার ক্রম

| অগ্রাধিকার | পরবর্তী কাজ |
| --- | --- |
| ১ | Authentication/authorization, protected MCP ও request/rate limits |
| ২ | Paid always-on compute; API/MCP memory ও latency মেপে sizing |
| ৩ | Durable PDF storage, আলাদা durable audit anchor, backup/restore drill |
| ৪ | Reviewed corpus ও বাংলা retrieval/answer evaluation |
| ৫ | প্রয়োজনমতো multilingual embeddings, schema/index migration |
| ৬ | Background OCR worker, job monitoring ও recovery |
| ৭ | Paid inference/data-use terms, secret rotation, monitoring ও budget controls |

প্রথম লক্ষ্য রাখুন: **ছোট public corpus থেকে cited Bangla Q&A-এর কার্যকর demo**। MongoDB ও Redis যোগ করার আগে hosted AI adapter, source PDF persistence, MCP access control এবং cold-start আচরণ ঠিক করলেই আপনার প্রস্তাবিত stack দিয়ে অগ্রগতি হবে।
