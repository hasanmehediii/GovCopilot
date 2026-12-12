# MoPA pilot evidence record

Owner: Mehedi. Rehearsal began 29 November 2026 (Asia/Dhaka). Assignment and handoff: [Work allocation](../../WORK_ALLOCATION.md) and [staging operations](../guideline/mopa-pilot-operations.md).

## Staging release and PostgreSQL recovery

The local Docker stage uses `mopa-rehearsal-c21d5b3-r2` for the web, API/MCP and OCR worker images, built together from `c21d5b33c5e2cae91b351b3f0665c448444faac4` plus the staging, evidence-only and OCR sandbox changes. The first build supplied the backup. Both stacks passed web-proxy checks on the rebuild. Staging runs at `http://127.0.0.1:13000`. The fresh restore used port `23000`, separate credentials, runtime files and a new PostgreSQL volume. The hosted demo was outside this rehearsal.

| Check | Observed result |
| --- | --- |
| Live MoPA discovery | Job `8ed534ef-d2ba-4646-9ebb-83be9f17dc9e` succeeded on the first attempt at 23:53:58 Dhaka time. It took 12.394 s, visited 12 pages and found 70 PDF candidates (65 unknown) for review. The collector reported 71 further pages beyond the configured budget. The post-run report showed zero active jobs and zero failures in the last 24 hours for both registered sources. |
| Daily local schedule | Windows task `GovCopilot MoPA staging discovery` runs daily at 06:15 Dhaka time while the Windows user is signed in and staging is running. Manually triggered runs succeeded at 23:55:31 on 29 November and 00:03:33 on the rebuild. Windows reported the next run for 30 November at 06:15. |
| PostgreSQL recovery | Restored `data/backups/20261129T175304Z-mopa-staging-rehearsal` into the new database in 2.938 s. The 110,223-byte dump, 6 versioned PDFs, and audit checkpoint restored with matching counts, schema `0008` and a valid six-event chain. The snapshot retained one queued discovery. Its completion came after the snapshot, so a recovery at this point would rerun that refresh. |
| Restored web proxy | An officer logged in, opened the original p. 7, amendment p. 1 and Cabinet Division p. 4, and downloaded three versioned PDFs that each matched their SHA-256. With the fictional fixture temporarily in the restored pilot scope, Officer A received 404 and Officer B's explicit grant gave 200. The default scope was then restored. Officers received 403 for acquisition jobs and audit. The operator verified the chain. |
| Quota with worker stopped | In the restored stage the snapshotted job remained queued and a distinct source-admin request returned HTTP 429. The officer's published reads continued through the Next.js proxy. |
| Evidence-only demonstration rehearsal | Staging Ask returned evidence from both the original p. 7 and amendment p. 1 for the age-limit example with zero model attempts. On the rebuild the HTTP round trip through the web proxy was 163.3 ms, trace `21e8758d-3395-4d0b-81f6-0889f77a00d5`. Officer time to locate the page remains pending. |
| Windows staging OCR | Docker Desktop's PDF sandbox denied reads from the Windows bind mount. The worker now copies a size-limited input and runs the existing parser restrictions on container-local files, then publishes validated outputs to the staging mount. A pinned Bengali page completed the isolated path in 3.925 s. |

Verification on the rebuild finished with 514 backend tests passed, 13 skipped, and 25 web tests passed. The recovered test stack was stopped after verification. Its database volume and the snapshot are retained for replay.

## Supplemental SQLite rehearsal

The local candidate used `c21d5b33c5e2cae91b351b3f0665c448444faac4` plus the staging and evidence-only changes in the working tree. The API reported runtime source SHA-256 `0e3cff1cc9acb314a3dbee329bce877bee26ff88aa3dbeacd1ecdd4b449db5c5`. The rehearsal ran with a fresh SQLite database, real reviewed corpus assets, FastAPI's test client and a separate MCP process. It did not run through the web proxy.

| Check | Observed result |
| --- | --- |
| Scheduled discovery fixture | A bounded fixture discovery succeeded through the worker's `--once` entry point. A repeat in the same UTC slot returned the same job. The report showed completion time, active age and per-source failures. |
| Backup and recovery | Restored into a separate, empty SQLite environment. Schema `0008`, 7 documents (6 public plus the fictional access fixture), 137 indexed chunks and 6 audit events matched the backup. Six immutable PDF objects (3,887,804 bytes) restored. The PDF digests for `MOPA-002`, `MOPA-001` and `CAB-008` matched through their versioned API URLs. A separate fixture test restored both a versioned PDF and its detached page-text object. |
| Recovery time and replay | Database, objects and checkpoint restore took 1.145 s. Restore plus first API/MCP/permission/integrity checks took 3.889 s. One discovery job intentionally created after the backup was absent from the restored snapshot and would need replay. These are local rehearsal measurements. |
| Quota and stopped worker | A source admin queued a discovery job with the worker stopped. The next distinct job returned HTTP 429 at the daily limit. The first job remained queued while an officer opened both MoPA pages and all three versioned PDFs. |
| Access and audit | The officer got 403 for jobs and audit, and 404 for the fictional restricted document. The operator verified the restored audit chain. |
| Evidence-only path | Ask returned four passages for the partial-scholarship question, from `MOPA-001` pages 1 and 2, with `generation_disabled` and zero generation attempts. Original policy page 13 and amendment page 2 both opened through the API. |

## Second-member handoff rehearsal

Akram ran the refresh and recovery from the written steps on 13 December 2026 (Asia/Dhaka) to meet the handoff acceptance criterion. He used his own machine, the `dev` head `21c32db`, a copy of the local SQLite database and separate source and restore directories. This was a SQLite rehearsal through FastAPI's test client and a separate MCP process. It did not go through the Docker web proxy.

| Check | Observed result |
| --- | --- |
| Migration and backup | The copy migrated from schema `0008` to `0009` (`section_explanations`). `npm run db:backup` wrote `20261212T190845Z-akram-recovery-rehearsal` with 6 version objects and none missing. |
| Restore into an empty environment | `db:restore` took 2.55 s. Counts matched (6 documents, 136 chunks, 6 versions, 1 job). The audit chain was valid and anchored (97 events), and all 6 PDFs were copied and passed the digest check. |
| Restored reads and access | After `seed_demo`, Officer A downloaded all six versioned PDFs and each SHA-256 matched. On the restricted fixture, Officer A got 404 and Officer B's grant gave 200. The officer got 403 for audit and acquisition jobs. The operator's `audit/verify` returned valid, 108 events, anchored. The checks took 4.1 s. |
| Refresh | `staging_refresh enqueue --source mopa --max-pages 12` and `worker --once` succeeded on the first attempt in 14.7 s. The job visited 12 pages and found 70 candidates (65 unknown), with 71 pages beyond the budget, the same as the 29 November run. Status showed zero active jobs and zero failures. |

Gaps in the written steps found during the run: `staging_refresh` requires `ENVIRONMENT=staging` and `AUTH_MODE=required` even outside Compose. `audit/verify` returns 503 until MCP is running. A test client must use an allowed host such as `127.0.0.1`. The PostgreSQL role split now has a grant step and a startup check ([#102](https://github.com/hasanmehediii/GovCopilot/issues/102)). The Docker/PostgreSQL restore by a second member is still pending.

## Source review before officer use

MoPA published a clarification on 1 July 2026 that explicitly references amendment item vi. The signed attachment contains additional conditions and exclusions concerning partial scholarships. The staged corpus predates that clarification. Treat the partial-scholarship result as a historical retrieval check and hold the current-rule scenario until Nafisha or the ministry's reviewer confirms the attachment, applicability and permission to store and display it, then updates the edition mapping and evaluation. [Official notice and attachment](https://mopa.gov.bd/pages/go-ultimates/6a452f6821d7ab18347994d7)

Nominate section 17 of the Government Service Act, 2018 as an external supporting source for review. The Legislative and Parliamentary Affairs Division publishes the law online. Section 17 establishes authority to make training policy. The MoPA policy and amendment supply the operative details used for the lookup. Record the approved version and permitted use before adding the law to the corpus. [Official text, chapter 7](https://bdlaws.minlaw.gov.bd/act-1271/chapter-details-2148.html)

## Officer sessions

Recruit at least two training or administration officers through MoPA's CP-2 desk (`cp2@mopa.gov.bd`). Confirm consent and use `P01` and `P02` in the record. The email below is prepared for the institutional desk. [MoPA officer directory](https://mopa.gov.bd/pages/officers/parsia-sultana-priyanka-17659-ff08fd-69413992a31054345f0e5e8b)

> **প্রশিক্ষণ ও উচ্চশিক্ষা নীতিমালা খোঁজার পদ্ধতি যাচাইয়ে দুই কর্মকর্তার অংশগ্রহণের অনুরোধ**
>
> সম্মানিত সিপি-২ শাখা,
>
> আমরা GovCopilot নামে একটি পরীক্ষামূলক টুল তৈরি করছি। এর মাধ্যমে প্রকাশ্য প্রশিক্ষণ ও উচ্চশিক্ষা নীতিমালার প্রাসঙ্গিক ধারা এবং মূল নথির পৃষ্ঠা খুঁজে পাওয়া যায়। নীতিমালা খোঁজার স্বাভাবিক পদ্ধতির সঙ্গে টুলটি তুলনা করতে চাই। প্রশিক্ষণ বা প্রশাসনের কাজে যুক্ত দুজন কর্মকর্তা কি আলাদাভাবে প্রায় ২০ মিনিটের একটি সেশনে অংশ নিতে পারবেন?
>
> সেশনে দুটি প্রকাশ্য নীতিমালার উদাহরণ ব্যবহার করব। ব্যক্তিগত বা দাপ্তরিক মামলার তথ্যের প্রয়োজন নেই। সম্মতি সাপেক্ষে অংশগ্রহণকারীর নামের বদলে একটি কোড দিয়ে কাজের সময় ও সমস্যাগুলো লিখে রাখব। আগ্রহী হলে কাদের সঙ্গে সময় ঠিক করতে পারি, জানালে কৃতজ্ঞ থাকব।
>
> ধন্যবাদ,
> মেহেদী, GovCopilot প্রকল্প দল

Counterbalance task and method order across two volunteers. Give each volunteer separate prompts for their current method and GovCopilot so they do not repeat a lookup they have already solved. Start the timer when the prompt is visible, mark when they first open the correct source page, and stop when they state the rule and conditions or give up. Have the independent reviewer score the result after the session. Record baseline and app times separately and retain the exact question, source/version/page, build and trace ID. Record any intervention or correction.

| Prompt | Reviewer reference |
| --- | --- |
| A. What must an officer on PhD deputation submit each year and what happens if it is missing? Open the current clause. | Original `MOPA-002` §18.1, p. 13. Amendment `MOPA-001` item vii, p. 2. Check the supervisor's progress certification, destination and consequence. |
| B. What is the age limit for higher education and how does it differ for in-service study or postdoctoral research? Open the current clause. | Original `MOPA-002` §7.2, p. 7. Amendment `MOPA-001` item ii, p. 1. Check the amended general limit and the retained categories. |

| Participant | Method / prompt | Seconds to correct page | Total seconds | Completion | Wrong edition | Missed conditions | Corrections / assistance | Independent decision and reference |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P01 | Current method / A | Pending | Pending | Unrun | — | — | — | Pending |
| P01 | App / B | Pending | Pending | Unrun | — | — | — | Pending |
| P02 | App / A | Pending | Pending | Unrun | — | — | — | Pending |
| P02 | Current method / B | Pending | Pending | Unrun | — | — | — | Pending |

Use [Nafisha's evaluation sheet](../../eval/evaluation_sheet.md) for the prior independent report and [the reviewed amendment map](../../data/amendment_map.csv) for the references. The prior sheet records 18 accepted, 3 incorrect, 10 withheld and 2 unrun cases; repeat the pilot checks against the actual staging build and record its exact build, model, corpus versions and reviewer decisions. The sheet classifies the priority partial-scholarship generated answer as unrun. The engineering evidence-only check supplies pages for review. Follow [the existing user-validation guide](../product/user-validation-bn.md) for session notes and defect severity.

## Cost per completed task

The PostgreSQL dump was 110,223 bytes. The six immutable PDFs totaled 3,887,804 bytes and the mean was 647,967 bytes per PDF version. The three demonstration versions were 1,295,708 bytes (`MOPA-002`), 776,588 bytes (`MOPA-001`) and 357,509 bytes (`CAB-008`). The isolated staging worker took 3.925 s for one Bengali OCR sample (`MOPA-003`, p. 3, Tesseract at 300 dpi). The evidence-only request used zero model attempts. Track versioned text, backups and primary bytes separately on staging to capture storage overhead.

| Meter | Record on the exact staging build |
| --- | --- |
| Coverage and storage | Version IDs, PDF bytes, page-text bytes, number of retained revisions, DB/backup bytes and monthly storage rate. |
| OCR | Count of new pages that ran OCR, elapsed worker seconds and compute rate. Measure reused pages separately; calculate seconds per new OCR page. |
| Inference | Provider/model, attempts, input/output tokens or local compute seconds, retries/timeouts and price using the actual billing units. Report evidence-only and generated sessions separately. |
| Human review | Source and answer review minutes, reviewer rate and the count of accepted explanations. Use an agreed internal rate and report it separately. |
| Outcome | App tasks completed with the correct page, applicable edition and conditions upheld, along with the total attempts and the measurement window. |

Total operating cost for the window = allocated fixed infrastructure + version storage/backup + OCR compute + inference + reviewer time. Divide by completed app tasks with the correct evidence, counting retries and unsuccessful requests in costs. If completed tasks are zero, report the per-task figure as unavailable. For a 10× volume scenario, hold the corpus and staffing assumptions explicit, vary task volume and new pages independently, and recalculate if review workload, cache use, or infrastructure tiers change. Representative OCR throughput, billable inference, review time and cost per completed officer task are pending.

## Investment demonstration

Run the first readout with the GovCopilot team (Mehedi, Akram, Sojib, Nafisha and Rabbani) after the two officer sessions and independent review. Include the agreed MoPA liaison if the ministry wishes to attend. Keep proposed attendees and dates pending until the officers and reviewer confirm availability.

1. Show the candidate commit and image IDs, then sign in with the officer account. Search prompt B and open `MOPA-002` p. 7 and `MOPA-001` p. 1. Compare the original clause and amendment and check that the plain-language explanation preserves the age categories. Record trace IDs, pages and reviewer decision. If the browser Simplify flow is unavailable or the generated text fails review, record that outcome and use the source pages for the rest of the demonstration.
2. Show the external training-law source once the reviewer approves it. Until then use `CAB-008`, p. 4, to show how the citation identifies the Cabinet Division on a separate approved social-media example.
3. On the same tagged build, disable generation with the staging toggle and repeat prompt B. Show the retained passages, original PDF links and zero generation attempts. Show the operator's live audit result separately.
4. Hand over the build ID, two officer session records, independent decisions, local and staging recovery results, cost sheet and defects. Decide whether to fix the first failed user step, repeat on the same scope, or expand coverage after successful, reviewed sessions.

The current `/simplify` page only displays introductory text. The section-based workflow needs the Simplify and officer-workspace handoffs before it can be evaluated by officers. The live investor demonstration, sessions with two officers, independent review of this build and the release/funding decision remain pending.
