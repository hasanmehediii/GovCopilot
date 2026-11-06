# ধারা: বাস্তব নথির ডেমো ও মহড়া

তারিখ: ৭ নভেম্বর ২০২৬। Owner: Mehedi। সহযোগী: Akram, Sojib, Farhan, Nafisha।
Scope ও গ্রহণযোগ্যতার শর্ত: [পাইলট brief](product/pilot-scope-bn.md)।
একটি মহড়া সফল হলেই কর্মকর্তা validation হয়েছে বলা যাবে না।

## ডেমোর আগের প্রস্তুতি

1. Akram [backend setup](guideline/backend-setup-checklist.md) এবং README অনুসারে
   runtime ও migration প্রস্তুত করবেন। Docker ও native database আলাদা; intended
   runtime-এই Sojib ingestion/evaluation করবেন।
2. Nafisha মূল PDF, reviewed text, hash ও source/page mapping যাচাই করবেন।
   Git clone-এ PDF থাকে না; register approved লেখা থাকাই স্থানীয় প্রস্তুতির প্রমাণ নয়।
3. Sojib প্রয়োজন হলে `npm.cmd run ingest`, তারপর `npm.cmd run corpus:status` চালাবেন।
4. Frontend/API/MCP ও configured model চালু করে repository root থেকে চালান:

   ```powershell
   npm.cmd run demo:check -- --output eval/results/demo-preflight.json
   ```

   Python entrypoint-এর exit `0` = প্রযুক্তিগত preflight পাস; exit `2` = সমস্যা আছে
   (npm wrapper ব্যর্থতাকে exit `1` হিসেবেও দেখাতে পারে)। এটি ফাইল/hash,
   reviewed page coverage, ২০+১০ labels, `/ask`, `/sources`, API dependencies,
   MCP tools এবং web proxy দিয়ে পাওয়া index-এর মিল দেখে। Source approve, index,
   model generation বা database write করে না। শুধু `--output` দিলে report লেখে।
   Browser/PDF rendering, semantic correctness, worker heartbeat বা human acceptance
   এই command যাচাই করে না। Frontend অন্য port-এ হলে `--web-url` দিন।
5. Sojib reviewed labels দিয়ে `npm.cmd run eval:snapshot`, `npm.cmd run eval:retrieval`,
   `npm.cmd run eval:answers` চালাবেন। Corpus lock, model configuration ও ফল সংরক্ষণ করুন।
6. [evidence log](status/mehedi-delivery-2026-11-07.md)-এ actual ফল লিখুন। ব্যর্থ হলে
   known limitation দেখান; পুরোনো screenshot/নিয়ন্ত্রিত উত্তরকে live result বলবেন না।

## মূল ডেমো (৮–১০ মিনিট)

| ধাপ | উপস্থাপকের কাজ | দর্শক কী দেখবেন | কী রেকর্ড করবেন |
| --- | --- | --- | --- |
| ১ | Dashboard-এ dependency status দেখান | কোন সেবা প্রস্তুত | commit, runtime, preflight |
| ২ | `/ask`-এ `MOPA-003` বেছে বাংলা প্রশ্ন করুন: “ইন্টার্নশিপ নীতিমালার আওতায় প্রার্থীর আবেদনের ন্যূনতম শিক্ষাগত যোগ্যতা কী?” | বাস্তব answer status, evidence ও উদ্ধৃতি | `QA-MOPA-003-01`, trace ID |
| ৩ | উত্তর সমর্থিত হলে citation থেকে মূল PDF পৃষ্ঠা খুলুন | মূল লেখার সঙ্গে মিলিয়ে দেখা | golden label-এর page 3 মূল PDF-তে reviewer মিলাবেন |
| ৪ | “সরকারি বা রাষ্ট্রায়ত্ত প্রতিষ্ঠানে ইন্টার্নশিপের মেয়াদকাল কতদিন হতে পারে?” করুন | একই নথিতে আরেকটি অনুসন্ধান | `QA-MOPA-003-02`, expected page 4; actual ফল |
| ৫ | “ইন্টার্নশিপ নীতিমালায় ইন্টার্নদের মাসিক ভাতার নির্দিষ্ট টাকার পরিমাণ কত উল্লেখ আছে?” করুন | বর্তমান labelled corpus অনুযায়ী বিরত থাকার আচরণ | `UNANS-001`; actual status ও evidence |
| ৬ | Trace খুলে retrieval ও answer ধাপ দেখান | MCP-ভিত্তিক অনুসন্ধানের সময় ও ফল | trace ID ও actual timing |
| ৭ | `/sources`-এ bounded discovery/download কাজ ও status দেখান | queued/running/review-required; মানব review সীমা | job ID; চালানো না হলে `not_run` |
| ৮ | সীমাবদ্ধতা ও পরের কাজ বলুন | human review, auth/summary/approval-এর অবস্থা | AC checklist-এর অসম্পূর্ণ সারি |

প্রশ্ন ও expected pages বিদ্যমান golden set থেকে নেওয়া; Nafisha/Sojib original PDF
মিলিয়ে অনুমোদন করবেন। মডেল over-abstain, timeout বা citation rejection করলে সেটিই
দেখান। ডেমো pass করাতে উত্তরের জায়গায় হাতে লেখা উত্তর বসাবেন না।

## ব্যর্থতা ও সহায়ক scenario

- MCP/API/model failure: নিজের disposable rehearsal environment-এ সংশ্লিষ্ট সেবা
  বন্ধ করে আলাদা error দেখুন। Shared team service বন্ধ করবেন না। না চালালে `not_run`।
- Empty corpus: আলাদা temporary test database/automated fixture ব্যবহার করুন;
  মূল corpus মুছবেন না। এটিকে সরকারি নথির বাস্তব প্রশ্নোত্তর হিসেবে দেখাবেন না।
- PII: নিজের বানানো email/নম্বরের লেখা দিয়ে `/rti` preview দেখান; প্রকৃত ব্যক্তির তথ্য নয়।
  এটি candidate matching; পরিচয়পত্র যাচাই বা স্থায়ী PDF redaction নয়।
- `/audit`-এ chain verification দেখানো যায়; এটি production trust-এর পূর্ণ প্রমাণ নয়।

## ডেমো শেষে

Nafisha/Sojib প্রত্যেক উত্তরের গুরুত্বপূর্ণ বক্তব্য মূল quote/page-এর সঙ্গে মিলাবেন।
Farhan real browser/mobile PDF flow-এর ফল দেবেন। Mehedi
[ব্যবহারকারী পরীক্ষা](product/user-validation-bn.md) অনুযায়ী feedback নিয়ে owner-সহ
correction list করবেন এবং AC-01..10-এর pass/fail/pending লিখবেন।

Summary, প্রকৃত login/permissions, approval workflow ও পূর্ণ RTI এখনো ভবিষ্যৎ কাজ;
ডেমোতে এগুলো সম্পন্ন feature হিসেবে উপস্থাপন করা যাবে না।
