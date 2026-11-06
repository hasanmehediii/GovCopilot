# Mehedi delivery: scope, acceptance ও ডেমো প্রস্তুতি

তারিখ: ৭ নভেম্বর ২০২৬ (Asia/Dhaka)। Integration target: `dev`।
এই পরিবর্তন সরাসরি `dev`-এ commit/push করার নির্দেশ ব্যবহারকারী দিয়েছেন।
Status: product documents ও executable preflight implemented; human validation pending।

## সম্পন্ন deliverable

| Assignment | তৈরি করা ফল | অবস্থার সীমা |
| --- | --- | --- |
| প্রথম ব্যবহারকারী ও একটি কাজ | [পাইলট brief](../product/pilot-scope-bn.md): প্রশাসন/প্রশিক্ষণ কর্মকর্তার cited policy lookup | implementation scope নির্দিষ্ট; দল/কর্মকর্তার গ্রহণযোগ্যতা pending |
| Source priorities | একই brief-এ ছয়টি বর্তমান register ID, অগ্রাধিকার ও MOPA-002 question gap | Nafisha-এর source review এবং Sojib-এর coverage update প্রয়োজন |
| Acceptance checklist | AC-01..10: artifacts, real Q&A, source page, failure, evaluation, acquisition, usability ও reproducibility | criteria প্রস্তুত; pass হিসেবে পূরণ করা হয়নি |
| Task owner/dependency | brief, roadmap এবং নিচের handoff table | actual completion evidence দিয়ে status বদলাতে হবে |
| Demo plan | [বাংলা runbook](../demo-script.md): প্রস্তুতি, তিনটি golden প্রশ্ন, PDF, trace, source job ও failure scenario | বাস্তব rehearsal এখনো সম্পন্ন নয় |
| Interview/user validation | [সেশন ফর্ম](../product/user-validation-bn.md): ২–৩ কর্মকর্তা, task observation, feedback ও correction format | কাউকে যোগাযোগ করা হয়নি; কোনো interview ফল বানানো হয়নি |
| Integration evidence collection | `npm.cmd run demo:check` ও optional ignored JSON report | technical readiness; answer correctness/human approval নয় |

## যাচাইয়ের ফল

| Check | Actual result |
| --- | --- |
| `node scripts/python.mjs -m pytest -q -p no:cacheprovider` | Native Windows: 280 passed, 11 skipped; isolated synthetic fixtures |
| `node scripts/python.mjs -m pytest -q -p no:cacheprovider apps/api/tests/test_demo_check.py` | 13 passed; valid runtime, stale PDF/text/page pins, missing source, bad labels, malformed/unavailable API, read-only behavior এবং exit/report handling |
| `npm.cmd run lint` | Backend Ruff ও frontend ESLint passed |
| Relative Markdown link check | 67 links checked, 0 missing |
| `git diff --check` | Passed |
| `node scripts/python.mjs -m eval.demo_check --output eval/results/demo-preflight.json` | Exit 2, `technical_ready: false`; local source artifacts ও running web/API/MCP অনুপস্থিত; 30 golden cases structurally valid; human acceptance pending |
| `docker compose --profile tools --profile test build tools test` | Tools ও test images built successfully; locked dependencies ও non-root runtime |
| `docker compose --profile test run --rm --no-deps test python -m pytest -q -rs -p no:cacheprovider` | Linux: 283 passed, 8 skipped; skips: 3 opt-in Windows/Docker cross-runtime, 2 macOS font, 1 missing reference ben.traineddata, 2 opt-in PostgreSQL |
| `docker compose --profile test run --rm --no-deps test python -m ruff check --no-cache apps/api services eval` | Passed; default cache path non-root user লিখতে পারে না বলে cache বন্ধ রেখে চালানো হয়েছে |
| `docker compose config --quiet` | Passed |

Preflight report git-ignored; কোনো PDF, source approval, index, model বা ব্যক্তিগত তথ্য
এই task-এ পরিবর্তন করা হয়নি। Mock API-র সফল পরীক্ষা runtime readiness logic যাচাই
করে; সরকারি প্রশ্নের উত্তর বা আসল browser/PDF/worker acceptance প্রমাণ করে না।

## এখনকার handoff ও অগ্রাধিকার

| Priority | কাজ | Primary owner | নির্ভরশীলতা/সম্পন্ন হওয়ার শর্ত |
| --- | --- | --- | --- |
| P0 | মূল PDF + reviewed artifact + hash package ও সঠিক review notes | Nafisha | ছয়টি register record-এর সঙ্গে ফাইল/page mapping মেলে; actual মানব review record |
| P0 | একই database/data volume-এ API/MCP/worker চালানো | Akram | backend runbook দিয়ে অন্য সদস্য পুনরুৎপাদন করেন; failure/recovery ফল পাওয়া যায় |
| P0 | নতুন text reindex, corpus lock, ২০+১০ evaluation ও claim review | Sojib; Nafisha review | উপরোক্ত artifacts/runtime; নতুন রিপোর্ট, pending ভুল ও human review |
| P0 | আসল PDF/পৃষ্ঠা ও `/ask`/`/sources` browser flow | Farhan | একই live runtime; device/PDF ও accessibility ফল |
| P0 | বাস্তব ডেমো মহড়া, officer sessions, acceptance সিদ্ধান্ত | Mehedi | preflight + evaluator/reviewer + UI evidence; সেশন ফর্ম পূরণ |
| P1 | MOPA-002-এর reviewed questions ও held-out comparison | Sojib + Nafisha | primary policy-এর বাস্তব source/page labels |
| P1 | PII/collector security acceptance এবং প্রয়োজনীয় opt-in environment checks | Mehedi; Akram security review | Linux suite এই task-এ passed; cross-runtime/অন্যান্য skip-এর সীমা উপরে আছে; security review-এর human সিদ্ধান্ত প্রয়োজন |

Acquisition, MCP ও Q&A ভিত্তি বিদ্যমান। এগুলো নতুন করে তৈরির task নেই।
Summary/identity/approval পরের milestone-এর নিজ নিজ owner-এর কাজ।

## Feedback ও acceptance record

| Record | বর্তমান অবস্থা | পরের পদক্ষেপ |
| --- | --- | --- |
| কর্মকর্তা P01 interview/task session | pending | Mehedi recruit ও session আয়োজন |
| কর্মকর্তা P02 interview/task session | pending | Mehedi recruit ও session আয়োজন |
| Domain/claim review | pending | Mehedi সমন্বয়; Sojib/Nafisha ও reviewer যাচাই |
| Team scope/wording acceptance | pending | সবাই brief/checklist দেখে actual সিদ্ধান্ত লিখবেন |
| Real demo rehearsal | not_run | intended runtime-এ runbook অনুসরণ |
| Milestone decision | pending | AC-01..10-এর evidence, open issue ও সীমাবদ্ধতা লিখে সিদ্ধান্ত |

বর্তমান documented baseline-এর recall বা AI-assisted OCR sample score নতুন পাইলটের
ফল নয়। [Eval report](../eval-report.md), [register correction](register-correction-2026-11-06.md)
এবং [re-extraction status](../../eval/results/experiments/reextract/STATUS.md) একসঙ্গে পড়তে হবে।
