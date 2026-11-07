# Background source collection চালানোর নির্দেশনা

Updated: 2026-11-04 (Asia/Dhaka). Implementation: `feat/acquisition-jobs`.

সরকারি নথি খোঁজা, download, extraction এবং optional বাংলা OCR এখন একটি durable
SQL queue দিয়ে চালানো যায়। API request শুধু job তৈরি করে; network/OCR কাজ আলাদা
worker চালায়। ফল approved register বা trusted index-এ স্বয়ংক্রিয়ভাবে যায় না।

## Local setup

1. Database চালু করে migration `0003` প্রয়োগ করো:

   ```powershell
   npm.cmd run db:migrate
   ```

2. Root `.env`-এ operator feature চালু করো:

   ```dotenv
   ENABLE_ACQUISITION_JOBS=true
   ACQUISITION_MAX_PENDING=100
   ```

3. API/MCP restart করে app চালাও; অন্য terminal-এ worker চালাও:

   ```powershell
   npm.cmd run dev
   ```

   ```powershell
   npm.cmd run acquisition:worker
   ```

   একটি job attempt চালিয়ে বের হওয়ার জন্য `npm.cmd run acquisition:once`। Native OCR
   ব্যবহার করলে Tesseract এবং `ben`/`eng` language data install থাকতে হবে।

4. `http://127.0.0.1:3000/sources` খোলো। Cabinet বা MoPA বেছে page limit দাও।
   Result থেকে candidate নির্বাচন করে source ID এবং প্রয়োজন হলে OCR বেছে download
   job দাও। Manual download-এ exact official detail page ও তার linked PDF URL লাগে।

API, MCP এবং worker-কে একই database ও data directory ব্যবহার করতে হবে। Redis এই
queue-এর dependency নয়। Migration না হলে queue enable করার আগে সেটি প্রয়োগ করো।

## Docker

`.env`-এ feature enable করে:

```powershell
docker compose --profile app --profile acquisition up --build -d
docker compose --profile acquisition logs -f acquisition-worker
```

Worker OCR tools image ব্যবহার করে; model download-এর প্রয়োজন collection-এর জন্য নেই।
`migrate` service queue schema প্রয়োগের পরে worker শুরু করে। Worker চালু না থাকলে
jobs queue-তে থাকবে। Database সাময়িকভাবে বন্ধ হলে loop mode-এর worker বন্ধ হয় না:
সর্বোচ্চ ৩০ সেকেন্ড পর্যন্ত অপেক্ষা করে আবার চেষ্টা করে, database ফিরলে নিজে থেকেই কাজ
শুরু করে। সেই সময়ে চলমান job পরের claim-এ recover হয়। `--once` mode database না পেলে
exit code 1 দেয়। Docker-এ অন্য অপ্রত্যাশিত crash হলে (যেমন OCR-এর সময় memory শেষ)
`restart: on-failure` worker-কে নিজে থেকে আবার চালু করে; feature বন্ধ থাকলে worker
exit code 0 দিয়ে একবারই থামে, বারবার restart হয় না। Native `npm.cmd run acquisition:worker`
crash করলে হাতে আবার চালাতে হবে।

## State ও অগ্রগতি

- `queued`: worker বা retry deadline-এর অপেক্ষায়।
- `running`: publisher check, discovery, PDF download, extraction অথবা OCR চলছে।
- `succeeded`: bounded discovery শেষ; candidate পাওয়া যেতে পারে, শূন্যও হতে পারে।
- `needs_review`: PDF সংগ্রহ হয়েছে; source/text এখনও মানুষকে যাচাই করতে হবে।
- `failed`: validation/processing ব্যর্থ, অথবা retry/interruption budget শেষ।
- `cancelled`: শুরু হওয়ার আগে job বাতিল হয়েছে।

Queue default সর্বোচ্চ ১০০টি active job নেয়। সীমা `.env` থেকে বদলানো যায়। একই চলমান
payload একটি job-এ মেলে। Client-এর `idempotency_key` duplicate request-এর ফল স্থায়ীভাবে
ফেরত দেয়, এমনকি আলাদা key-তে একই active job-এ মিলে যাওয়ার পরেও। একই key অন্য payload-এর
জন্য ব্যবহার করলে conflict হয়। নতুন freshness check-এর জন্য নতুন request key দাও।

প্রতি job-এ সর্বোচ্চ তিনটি worker attempt। Network failure ও নির্দিষ্ট transient HTTP
failure-এ bounded backoff হয়; source-policy, changed edition বা processing rejection
স্বয়ংক্রিয়ভাবে বারবার চালানো হয় না। Collector-এর নিজের bounded HTTP retries-ও থাকে।

## Worker recovery ও collector serialization

সব supported CLI/worker source writer প্রথমে shared `data/local/acquisition.runtime/`
directory-তে runtime ownership যাচাই করে, তারপর `data/local/acquisition.lock` ধরে কাজ করে।
Runtime fence একবারের exclusive directory creation দিয়ে `windows` বা `posix` owner
রাখে। Windows এবং Docker Desktop-এর OS locks একে অন্যকে না দেখলেও directory creation
দুই পাশেই একই owner নির্ধারণ করে; অন্য runtime কাজ শুরুর আগেই স্পষ্ট error দিয়ে থামে।
অসম্পূর্ণ/অজানা ownership-ও fail closed করে। Timeout দিয়ে ownership বদলায় না, তাই দীর্ঘ
OCR চলাকালে অন্য runtime ঢুকতে পারে না ([#11](https://github.com/hasanmehediii/GovCopilot/issues/11))।

OS lock process বন্ধ হলে ছাড়ে; runtime ownership থেকে যায়। Replacement worker lock
নেওয়ার পর পুরোনো running
job recover করে। Network বা OCR চলার সময় database transaction lock ধরে রাখা হয় না।
Queue admission/transition SQLite-তে brief write transaction, PostgreSQL-এ advisory
transaction lock দিয়ে serialize হয়।

একই data filesystem-এ exclusive directory creation ও OS locking সমর্থন থাকতে হবে।
প্রথম upgrade-এর আগে সব পুরোনো CLI/worker বন্ধ করো; পুরোনো code runtime fence মানে না।
Collectors/workers একই runtime environment-এ চালাও। Windows native থেকে Docker বা উল্টো
দিকে বদলাতে **সব native ও Docker collectors/workers বন্ধ আছে নিশ্চিত করে** শুধু
`data/local/acquisition.runtime/` directory মুছে পছন্দের runtime চালাও। চলমান collector
থাকলে directory মুছবে না; `acquisition.lock` কখনো মুছবে না। Runtime conflict-এ service
worker diagnostic দিয়ে exit 0 করে (Docker restart loop হয় না), `--once` exit 2 করে।
Runtime owner তৈরি হওয়ার মাঝে crash হলে অসম্পূর্ণ directory-ও একইভাবে offline reset করতে হয়।
ভিন্ন filesystem-এ একই database-এর worker replicas চালালে এই serialization guarantee
প্রযোজ্য নয়। Direct Python collector function calls lock নেয় না; supported CLI/worker ব্যবহার করো।

## Review ও output

Existing collector-এর PDF, provenance, native extraction ও pending candidate CSV layout
বজায় আছে; [source pipeline](source-pipeline.md) দেখো। Optional OCR-এ latest extraction
report আপডেট হয়; acquisition provenance প্রাথমিক extraction সংরক্ষণ করে।

Discovery job response সর্বোচ্চ ২০০টি candidate রাখে; UI প্রথম ২০টি দেখায়। সম্পূর্ণ
bounded discovery output `data/processed/<publisher>.discovery.json`-এ পাওয়া যাবে।
সংগ্রহের scope static HTML ও configured page limit; শূন্য ফল মানে সরকারি archive খালি
এমন সিদ্ধান্ত নয়। Scheduled crawler বা conditional HTTP freshness check এখনো নেই।

PDF/OCR review করে hash pin, approval ও indexing আগের নিয়মে আলাদা করে করতে হবে। এই
worker approved `data/source_register.csv` লিখে না এবং LangGraph Q&A-তে write tools দেয় না।

## API ও MCP

```text
GET  /api/acquisition/jobs?limit=20
POST /api/acquisition/jobs
GET  /api/acquisition/jobs/{job_id}
POST /api/acquisition/jobs/{job_id}/cancel
```

Discovery body:

```json
{"kind":"discover","site":"cabinet","max_pages":3,"idempotency_key":"operator-request-001"}
```

Download body-তে `kind=download`, `site`, `source_page_url`, `pdf_url`, `source_id` এবং
optional `run_ocr=true` লাগে। Exact URL সরকারি discovery result থেকে নাও।

MCP: `request_source_acquisition`, `list_source_acquisitions`, `get_source_acquisition`,
`cancel_source_acquisition`। নতুন job `201`; duplicate `200`; disabled `503`;
queue full বা ২৪ ঘণ্টার সীমা (`ACQUISITION_MAX_DAILY`, `daily_limit`) `429`; invalid request `422`; missing job `404`; conflicting key বা running
job cancellation `409`। প্রত্যেক API error-এ request trace ID থাকে।

Feature default-off। এটি authentication-এর বিকল্প নয়। বর্তমান localhost operator
mode শুধু public/synthetic sources-এর জন্য; public deployment ও private records-এর আগে
identity, role/resource permission, rate limits ও operational hardening প্রয়োজন।
