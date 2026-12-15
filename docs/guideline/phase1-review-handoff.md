# Phase 1: পরের সেশনের independent review

**Engineering follow-up:** [Independent review](../status/phase1-independent-review-2026-11-20.md)
and `eval/reports/phase1-review-*` now contain fresh comparison, API/MCP/model smoke,
actual candidate answers, a hash-bound pending review template and a failed release
gate. Hosted CI passed; model quota, source/answer approvals and unseen holdout
remain unresolved. Do not repeat the full model run on quota shared with deployment.

Source review is now recorded in `eval/datasets/phase1-v3/reviews.ai.json`: 68 AI
label approvals and zero human/domain approvals. Seven bilingual question pairs
were enriched/corrected; see `CHANGES.md`. The v1/v2 artifacts remain unchanged.
Use the safe local/dedicated-provider runner in the runbook for new actual answers.

1. [AGENT.md](../../AGENT.md), [Phase 1 runbook](phase1-runbook.md) এবং [বর্তমান প্রমাণ](../status/phase1-implementation-2026-11-20.md) পড়ুন।
2. [v3 review guide](../../eval/datasets/phase1-v3/REVIEW.md), manifest ও corpus lock মিলিয়ে ছয়টি নথির আসল PDF/page পরীক্ষা করুন। প্রতিটি answerable প্রশ্নের page label ও প্রতিটি unanswerable প্রশ্নের unsupported তথ্য যাচাই করুন। PDF না থাকলে runbook-এর corpus restore ব্যবহার করুন; guessed approval দেবেন না।
3. `reviews.pending.json` সংরক্ষণ করুন। `eval:phase1:review` দিয়ে নতুন output বানিয়ে reviewer identity, timezone-aware সময়, decision এবং যাচাইয়ের notes লিখুন। Case content বদলালে নতুন dataset version ও নতুন review প্রয়োজন।
4. Validation/test split দিয়ে prompt বা ranking tune করবেন না। বিদ্যমান প্রশ্ন আগে দেখা হয়েছে; নতুন দায়িত্বপ্রাপ্ত reviewer-এর unseen holdout ছাড়া independent release test দাবি করা যাবে না।
5. BGE dependencies ও pinned model assets provision করে বাস্তব index build/activate ও lexical/hybrid/reranker comparison চালান। এখনকার hybrid score null; এগুলো সফল comparison নয়। বাংলা ও ইংরেজি এবং test split-এর ফল আলাদাভাবে দেখুন।
6. Reviewed প্রশ্ন নিয়ে API/MCP চালিয়ে `eval.run --mode answers` থেকে actual answer report তৈরি করুন। Provider quota দেখে run পরিচালনা করুন। ওই report-এর hash-bound answer-review template তৈরি করে প্রতিটি claim, citation relevance, missing conditions ও abstention বিচার করুন। বর্তমান smoke report একটি sample-এর connectivity/citation proof।
7. Code/prompt/model/index/corpus provenance মিলিয়ে release-check চালান। Human/domain review, independent holdout ও quality targets pending থাকলে `release_approved=false` বজায় থাকবে। Approval records এখন JSON attestation; authenticated reviewer workflow পরের phase-এর কাজ।

প্রয়োজনীয় command ও candidate revisions runbook-এ আছে। বর্তমান `.env`, live Neon corpus ও চলমান deployment incidental review/test হিসেবে পরিবর্তন করবেন না।
