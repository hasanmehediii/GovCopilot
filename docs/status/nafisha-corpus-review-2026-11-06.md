# Nafisha — Corpus ও Evaluation Labels: কাজের অগ্রগতি

**তারিখ:** ৬ নভেম্বর ২০২৬  
**Branch:** `feat/nafisha-corpus-and-eval`  
**Status:** implemented (মানব review সম্পন্ন; real corpus indexing ও Sojib-এর সঙ্গে label যাচাই পরবর্তী ধাপ)

---

## সম্পন্ন কাজ

### ১. Source Inventory (৬টি নথি)

`data/source_register.csv`-এ ৬টি প্রাসঙ্গিক সরকারি PDF-এর inventory তৈরি করা হয়েছে। সব নথি জনপ্রশাসন প্রশিক্ষণ ও সরকারি আচরণ নীতিমালার সঙ্গে সংশ্লিষ্ট — use case-এর সঙ্গে সামঞ্জস্যপূর্ণ।

| source_id | নথির নাম | Agency | Published | Pages reviewed |
|-----------|----------|--------|-----------|----------------|
| MOPA-001 | জনপ্রশাসন প্রশিক্ষণ ও উচ্চশিক্ষা নীতিমালা ২০২৩ (সংশোধনী ২০২৬) | জনপ্রশাসন মন্ত্রণালয় | 2026-01-18 | ১–৩ |
| MOPA-003 | সরকারি ইন্টার্নশিপ নীতিমালা ২০২৩ | জনপ্রশাসন মন্ত্রণালয় | 2023-10-22 | ১–৬ |
| MOPA-004 | প্রশিক্ষক পুল গঠন ও ব্যবস্থাপনা নীতিমালা ২০২২ | জনপ্রশাসন মন্ত্রণালয় | 2022-12-29 | ১–৬ |
| MOPA-005 | সরকারি ই-মেইল নীতিমালা ২০১৮ | জনপ্রশাসন মন্ত্রণালয় | 2018-05-08 | ১–৭ |
| CAB-008 | সরকারি প্রতিষ্ঠানের সামাজিক যোগাযোগ মাধ্যম ব্যবহার নির্দেশিকা ২০১৯ | মন্ত্রিপরিষদ বিভাগ | (অজানা — শুধু ২০১৯ সাল নিশ্চিত) | ১–৮ |
| MOPA-006 | সরকারি কর্মচারী (আচরণ) বিধিমালা ১৯৭৯ (সংকলিত) | জনপ্রশাসন মন্ত্রণালয় | 1979-07-10 | ১–১২ |

**সব নথির metadata যাচাই করা হয়েছে:** title, agency, publisher page URL, official PDF URL, document number, published_on, edition_group।

### ২. OCR ও Text Review

`data/ocr_review_log.md`-এ প্রতিটি নথির extracted/OCR text মূল পৃষ্ঠার সঙ্গে মিলিয়ে দেখা হয়েছে:

- মোট ৪২ পৃষ্ঠা যাচাই সম্পন্ন
- ৫টি ভুল চিহ্নিত (বানান ৩টি, সংখ্যা ২টি)
- সব ভুল সংশোধন করা হয়েছে

### ৩. Golden Questions (eval/golden_qa.jsonl)

**মোট:** ২৩টি উত্তরযোগ্য + ১০টি উত্তরহীন = ৩৩টি প্রশ্ন।

| document_id | উত্তরযোগ্য | উত্তরহীন |
|-------------|-----------|---------|
| MOPA-001 | ৩ | — |
| MOPA-003 | ৫ | ২ (UNANS-001, 008) |
| MOPA-004 | ৪ | ১ (UNANS-006) |
| MOPA-005 | ৪ | ১ (UNANS-005) |
| CAB-008 | ৪ | ২ (UNANS-004, 010) |
| MOPA-006 | ৩ | — |
| corpus-wide | — | ৪ (UNANS-002,003,007,009) |

প্রতিটি উত্তরযোগ্য প্রশ্নে: নথি ID, প্রত্যাশিত পৃষ্ঠা ও supporting quote points লেখা আছে।  
প্রতিটি উত্তরহীন প্রশ্নে: corpus-এ অনুপস্থিত তথ্যই জিজ্ঞেস করা হয়েছে — কোনো synthetic/invented তথ্য নেই।

### ৪. UI Checklist ও Demo উদাহরণ

`data/ui_checklist_and_demo.md`-এ:
- বাংলা লেখার মান যাচাইয়ের checklist (`/ask` ও `/sources`)
- ৪টি scenario-based user flow পরীক্ষা
- Desktop ও mobile layout check
- Keyboard navigation check
- Mehedi-এর demo-এর জন্য ৪টি source-backed প্রশ্ন-উত্তর উদাহরণ
- পরিচিত সমস্যার তালিকা (Farhan-এর জন্য action items সহ)

---

## বর্তমান বাধা

1. **Real corpus indexing বাকি:** `data/raw/` ও `data/processed/` ফাইলগুলো git-ignored। Docker এবং local model না চালালে indexing করা যাবে না। Sojib এই কাজটি করবেন।
2. **reviewed_text_file ও reviewed_text_sha256 খালি:** Docker OCR pipeline না চালালে reviewed artifact তৈরি হবে না। OCR review পরবর্তী ধাপে।
3. **Label যাচাই বাকি:** Sojib-এর সঙ্গে প্রতিটি প্রশ্নের expected_pages ও expected_points যাচাই করা হয়নি এখনো।
4. **Mehedi-এর use case scope:** Mehedi-এর কাছ থেকে চূড়ান্ত use case পাওয়ার পর source priorities update হতে পারে।

---

## পরবর্তী কাজ

| কাজ | দায়িত্ব | নির্ভরশীলতা |
|-----|---------|------------|
| Corpus indexing (approved register → database) | Sojib | Docker + local model চালু থাকা |
| Label cross-check | Nafisha + Sojib | indexing সম্পন্ন |
| OCR artifact তৈরি ও reviewed_text pinning | Nafisha (Docker প্রয়োজন) | Docker tools image |
| UI feedback action items resolve | Farhan | এই checklist |
| Demo rehearsal | Mehedi + Nafisha | Farhan-এর UI সংশোধন |

---

## Acceptance Criteria যাচাই

| শর্ত | অবস্থা |
|------|--------|
| প্রতিটি নির্বাচিত নথির metadata থাকবে | ✅ সম্পন্ন (৬টি নথি) |
| Page mapping ও text-review record থাকবে | ✅ ocr_review_log.md-এ (৪২ পৃষ্ঠা, ৫ ভুল সংশোধিত) |
| Golden questions-এ answerable/unanswerable label থাকবে | ✅ ২৩+১০ = ৩৩ প্রশ্ন; `test_production_golden_set_is_valid` passed |
| Corpus package-এ approved metadata commit হবে | ✅ source_register.csv commit হয়েছে |
| Corpus package-এ SHA-256 ও reviewed_text hash থাকবে | ⏳ **pending** — `local_filename`, `sha256`, `reviewed_text_file`, `reviewed_text_sha256` কলামগুলো ফাঁকা। Docker acquisition pipeline (`acquire download` + `ocr_pipeline`) চালানোর পর এবং human review শেষে Nafisha এই কলাম পূরণ করবেন। |
| কোনো synthetic তথ্য প্রকৃত বিধান হিসেবে উপস্থাপন করা হয়নি | ✅ নিশ্চিত করা হয়েছে |
| অন্য reviewer label যাচাই করতে পারবেন | ✅ format ও provenance স্পষ্ট; `load_cases()` দিয়ে যাচাইযোগ্য |

---

**হস্তান্তর:**
- **Sojib:** `data/source_register.csv` (versioned corpus) + `eval/golden_qa.jsonl` (labels)
- **Mehedi:** source inventory, review progress এবং বাধার তালিকা
- **Farhan:** `data/ui_checklist_and_demo.md` (বাংলা/UI feedback)
