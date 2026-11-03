# যাচাইযোগ্য Q&A: টিমের চালানোর নির্দেশনা

Updated: 2026-11-04 (Asia/Dhaka).
Implementation branch: `feat/verified-qa-workspace`.

এই milestone-এ existing MCP server-এর ওপর document-scoped Q&A, source viewer,
readiness check এবং evaluation runner যোগ হয়েছে। সরকারি নথির মানব review ও বাস্তব
উত্তরের মান যাচাই আলাদা কাজ; কোনো নথি স্বয়ংক্রিয়ভাবে approve করা হয়নি।

## ১. Corpus-এর অবস্থা দেখো

Repository root থেকে:

```powershell
npm.cmd run corpus:status
```

Report-এ approved source, candidate status, indexed document, hash mismatch এবং
database readiness পাওয়া যাবে। Exit `0` মানে approved artifact ও index মিলে আছে;
exit `2` মানে প্রস্তুতির কাজ বাকি। এটি legal accuracy বা OCR accuracy-এর score নয়।
Pending register বদলানো, source approve করা বা index update করা এই command-এর কাজ নয়।

## ২. নথি review ও index করো

[Source pipeline runbook](source-pipeline.md) অনুসরণ করো:

1. মূল PDF এবং publisher page যাচাই করো।
2. সম্পূর্ণ extracted/OCR text মূল পৃষ্ঠার সঙ্গে মিলিয়ে সংশোধন করো।
3. Reviewed artifact আলাদা রাখো এবং তার SHA-256 register-এ pin করো।
4. মানুষের review শেষে register row verified/approved করো।
5. প্রয়োজনীয় database, migration, MCP ও local model চালু করো; root README দেখো।
6. `npm.cmd run ingest` চালাও, তারপর আবার `npm.cmd run corpus:status` দেখো।

নতুন edition-এর জন্য নতুন source ID দাও। অজানা issue/effective date অনুমান করো না।

## ৩. ওয়েব অ্যাপে প্রশ্ন করো

`npm.cmd run dev` দিয়ে frontend/API/MCP চালিয়ে `/ask` খোলো।

- একটি নথি অথবা সব indexed নথি নির্বাচন করো। তালিকা refresh করা যায়।
- বাংলা বা ইংরেজিতে প্রশ্ন করো। Document filter API → graph → MCP → retrieval পর্যন্ত যায়।
- পাওয়া সব অংশ ও উত্তরে ব্যবহার করা যাচাইকৃত উদ্ধৃতি আলাদা দেখা যাবে।
- **মূল পৃষ্ঠা দেখুন** চাপলে stored source version-এর PDF ও indexed page excerpts দেখা যাবে।
- PDF-এর path, size এবং SHA-256 যাচাই হয়। Missing/changed snapshot ফিরিয়ে দেওয়া হয় না।
- সরকারি website-এর fallback link আছে; সেখানে সংস্করণ বদলে থাকতে পারে।
- **উত্তরটি কীভাবে পাওয়া গেল**-তে অনুসন্ধান ও উত্তর যাচাইয়ের সময়/ফল দেখা যায়।

`grounded` শুধু উদ্ধৃতি মেলার কথা বলে; উত্তরের প্রতিটি বক্তব্যের সঠিক অর্থ বা
আইনি সিদ্ধান্ত নিশ্চিত করে না। Invalid citation বা unavailable model হলে evidence
থাকলে সেটি দেখা যায়। Missing MCP/database একটি service error; সেটি `not_found` নয়।

Source PDF endpoint বর্তমান shared public/synthetic development corpus-এর জন্য।
Private records যোগ করার আগে authentication এবং API/tool/file permission প্রয়োজন।
PDF endpoint সর্বোচ্চ বিদ্যমান ingestion limit পর্যন্ত bytes memory-তে পড়ে যাচাই করে;
বড় corpus-এর range/streaming/object-storage কাজ এই milestone-এর পরের বিষয়।

## ৪. Golden questions লেখো

`eval/golden_qa.jsonl`-এ প্রতি লাইনে একটি JSON object। প্রথম baseline-এ ২০টি
উত্তরযোগ্য ও ১০টি উত্তরহীন প্রশ্ন রাখো। নিচেরটি শুধু format বোঝানোর placeholder;
প্রকৃত source ID, page, প্রশ্ন ও answer points দিয়ে প্রতিস্থাপন করতে হবে:

```json
{"id":"Q01","question":"REPLACE_WITH_REVIEWED_QUESTION","language":"bn","document_id":"REPLACE_WITH_SOURCE_ID","answerable":true,"expected_pages":[{"document_id":"REPLACE_WITH_SOURCE_ID","page":1}],"expected_points":["REPLACE_WITH_HUMAN_REVIEWED_ANSWER_POINT"],"top_k":5}
{"id":"Q02","question":"REPLACE_WITH_UNANSWERABLE_QUESTION","language":"bn","answerable":false,"expected_pages":[],"top_k":5}
```

- `document_id` বাদ দিলে পুরো indexed corpus-এ search হবে।
- Answerable প্রশ্নে অন্তত একটি expected page থাকতে হবে।
- Unanswerable প্রশ্নে expected page থাকবে না।
- একই case ID, blank question, unknown field বা selected document-এর বাইরের label গ্রহণ করা হয় না।
- `expected_points` মানব review-এর সহায়ক; runner নিজে semantic correctness score বানায় না।
- Development-এর প্রশ্ন ও final held-out প্রশ্ন আলাদা রাখো।

## ৫. Corpus lock এবং evaluation

API চালু থাকা অবস্থায়:

```powershell
npm.cmd run eval:snapshot
npm.cmd run eval:retrieval
npm.cmd run eval:answers
```

Snapshot `eval/results/corpus-lock.json`-এ indexed source IDs, PDF hash, reviewed text
hash, embedding model ও indexed page coverage রাখে। Lock তৈরি source approval নয়।
নথি/পৃষ্ঠা label review করার পরই lock নাও। Data বদলালে labels আবার review করে নতুন
lock নিতে হবে। Run চলাকালীন corpus বদলালেও ফল প্রত্যাখ্যান হয়।

Custom API বা question file-এর জন্য:

```powershell
npm.cmd run eval:retrieval -- --api-url http://127.0.0.1:8000 --questions eval/golden_qa.jsonl
```

Outputs: `eval/results/retrieval.json` এবং `eval/results/answers.json`। Results-এ
প্রশ্ন, labels, answer/citation, configuration, golden-set hash, warnings ও latency
থাকে। এই ফাইলগুলো git-ignored; public/synthetic reviewed প্রশ্ন ব্যবহার করো।

Metrics আলাদা অর্থ বহন করে:

- `mean_expected_page_recall_at_k`: expected page-এর কত অংশ প্রথম k passage-এ পাওয়া গেছে।
  একাধিক passage একই page-এর হলে সেটি একবার গণনা হয়।
- `correct_abstention_rate`: উত্তরহীন প্রশ্নে `not_found` হওয়ার হার; answer mode-এ মাপা হয়।
- `grounded_citation_integrity_rate`: grounded response-এর citation ID/page/URL/quote মেলে কি না।
- `failures` এবং `status_counts`: HTTP/dependency/invalid-citation সমস্যা আলাদা থাকে।
- `latency_p50_ms` / `latency_p95_ms`: API request-এর wall-clock সময়।
- Answer correctness এবং `expected_points` মানুষের review করতে হবে।

Failed requests recall/abstention-এর denominator থেকে বাদ যায় না। Retrieval-only
run থেকে abstention accuracy দাবি করা হয় না। খালি corpus/golden set বা stale lock
exit `2`; সম্পূর্ণ report-এ operational/citation failure থাকলে exit `1`। কম recall
কিন্তু operational failure না থাকলে command `0` দিতে পারে—এটি quality acceptance নয়।

## এরপরের কাজ

প্রথমে approved বাস্তব corpus ও golden labels দিয়ে ফল মাপো। তারপর background
acquisition, conditional update check, authenticated review UI এবং bounded agentic
retrieval যোগ করা যাবে। বর্তমান fixed search → answer flow বজায় আছে।
