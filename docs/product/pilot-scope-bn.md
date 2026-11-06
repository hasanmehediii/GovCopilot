# ধারা: প্রথম ব্যবহারকারী ও গ্রহণযোগ্যতার শর্ত

তারিখ: ৭ নভেম্বর ২০২৬ (Asia/Dhaka)। Product owner: Mehedi।
এটি এই milestone-এর implementation scope; কর্মকর্তা/টিমের acceptance এখনো pending।

## ব্যবহারকারী ও একটি নির্দিষ্ট কাজ

প্রাথমিক ব্যবহারকারী: বাংলাদেশ সরকারের একটি দপ্তরের প্রশাসন/প্রশিক্ষণ শাখার কর্মকর্তা,
যিনি প্রশিক্ষণ, উচ্চশিক্ষা বা ইন্টার্নশিপের শর্ত সম্পর্কে সহকর্মীর প্রশ্নের সূত্র খোঁজেন।
প্রথম কাজ: একটি নথি নির্বাচন → বাংলায় প্রশ্ন → প্রমাণসমর্থিত উত্তর/বিরতির বার্তা →
উদ্ধৃতি থেকে মূল PDF পৃষ্ঠা → নথির ভাষার সঙ্গে মিলিয়ে ব্যবহারকারীর সিদ্ধান্ত।
প্রথম পাইলটে শুধু প্রকাশ্য সরকারি নথি ব্যবহার হবে।

প্রত্যাশিত output: বাংলা উত্তর, নথির পরিচয়, সরাসরি উদ্ধৃতি, পৃষ্ঠা নম্বর এবং মূল
পৃষ্ঠা দেখার সুযোগ। উত্তর না পাওয়া ও সেবা বন্ধ থাকার বার্তা আলাদা হতে হবে।
ব্যবহারকারী AI-এর উত্তর দেখে নিজে উৎস মিলিয়ে সিদ্ধান্ত নেবেন; আইনি সিদ্ধান্ত,
স্বয়ংক্রিয় অনুমোদন বা ব্যক্তিগত রেকর্ড পরিচালনা এই পাইলটের acceptance নয়।

## নথির অগ্রাধিকার ও corpus boundary

Source ID এবং বর্তমান নাম `data/source_register.csv` থেকে নেওয়া। সব ছয়টি নথি
পাইলটের পরিবেশে থাকতে হবে; প্রশ্নের coverage একই নয়। নাম দেখে effective date বা
সংশোধনীর প্রভাব অনুমান করা যাবে না।

| অগ্রাধিকার | Source ID | নথি/ব্যবহার | দায়িত্ব/সতর্কতা |
| --- | --- | --- | --- |
| প্রথম | MOPA-001 | প্রশিক্ষণ ও উচ্চশিক্ষা নীতিমালার সংশোধনী | Nafisha মূল পৃষ্ঠা ও edition যাচাই; Sojib labels যাচাই |
| প্রথম | MOPA-002 | প্রশিক্ষণ ও উচ্চশিক্ষা নীতিমালা, ২০২৩ | মূল নীতিমালা; বর্তমান golden set-এ প্রশ্ন নেই, নতুন labelled প্রশ্ন প্রয়োজন |
| প্রথম | MOPA-003 | ইন্টার্নশিপ নীতিমালা, ২০২৩ | বিদ্যমান প্রশ্ন থেকে প্রাথমিক ডেমো |
| দ্বিতীয় | MOPA-004 | প্রশিক্ষক পুল গঠন ও ব্যবস্থাপনা নীতিমালা | প্রশিক্ষণসংক্রান্ত অতিরিক্ত scenario |
| দ্বিতীয় | MOPA-005 | সরকারি ই-মেইল নীতিমালা | একই কর্মকর্তার সহায়ক প্রশাসনিক প্রশ্ন |
| দ্বিতীয় | CAB-008 | সামাজিক যোগাযোগ মাধ্যম ব্যবহারের নির্দেশিকা | অতিরিক্ত evidence/abstention scenario |

অন্য নথি যোগ করতে Mehedi প্রাসঙ্গিকতা এবং Nafisha provenance/review নিশ্চিত করবেন।
`MOPA-006`-কে আচরণ বিধিমালা ধরে ব্যবহার করা যাবে না; পুরোনো metadata ভুল ছিল।
বর্তমান active golden set: ২০ উত্তরযোগ্য + ১০ উত্তরহীন = ৩০। তিনটি স্থগিত প্রশ্ন
`eval/golden_qa_pending.jsonl`-এ আছে; সেগুলো এই acceptance run-এর অংশ নয়।
দেখুন [register correction](../status/register-correction-2026-11-06.md)।

## Milestone acceptance checklist

এই শর্তগুলো নতুন পাইলটের product criteria; এগুলো অর্জিত ফলের দাবি নয়।
প্রতিটি সারির ফল evidence log-এ `pass`, `fail`, `pending` বা `not_run` লিখতে হবে।

| ID | গ্রহণযোগ্য হওয়ার শর্ত | Evidence | Primary owner |
| --- | --- | --- | --- |
| AC-01 | মূল PDF, reviewed text, hash ও page mapping মিলবে; ছয়টি নথি runtime index-এ থাকবে | corpus status + demo preflight + reviewer record | Nafisha; Sojib indexing |
| AC-02 | `/ask`-এ নথি বাছাই ও বাংলা প্রশ্ন; অন্য নথির evidence মিশবে না | বাস্তব browser session ও trace ID | Farhan |
| AC-03 | উত্তরের প্রতিটি গুরুত্বপূর্ণ বক্তব্য supporting quote/page দিয়ে reviewer মিলাতে পারবেন; অসমর্থিত উত্তর pass নয় | Sojib/Nafisha-এর claim review | Sojib + Nafisha |
| AC-04 | citation থেকে সংরক্ষিত সঠিক PDF-এর সঠিক পৃষ্ঠা দেখা যাবে | মূল PDF-এর সঙ্গে browser যাচাই | Farhan + Nafisha |
| AC-05 | উত্তরহীন প্রশ্নে invented উত্তর দেখাবে না; unavailable service-কে তথ্য নেই বলবে না | golden answers + failure scenario record | Sojib; Akram failures |
| AC-06 | ২০+১০ প্রশ্নে corpus/model pin, recall, abstention, citation integrity, failure ও latency রিপোর্ট থাকবে | snapshot/retrieval/answers JSON + মানব review | Sojib |
| AC-07 | `/sources`-এ discover → download → progress → review-required; download নিজে approval/indexing করবে না | worker/API/browser integration evidence | Akram + Farhan |
| AC-08 | desktop/mobile-এ মূল কাজ, keyboard ও PDF navigation ব্যবহারযোগ্য | Farhan-এর device/browser record | Farhan |
| AC-09 | অন্য সদস্য setup runbook অনুসরণ করে একই corpus/flow চালাতে পারবেন | সদস্যের নাম, runtime ও actual ফল | Akram |
| AC-10 | প্রাথমিক লক্ষ্য: অন্তত দুজন সংশ্লিষ্ট কর্মকর্তা নিজেরা প্রশ্ন → উৎস যাচাই শেষ করবেন; feedback ও সিদ্ধান্ত থাকবে | দুই user-session record; recruit না হলে pending | Mehedi |

মডেল শুধু `grounded` বলেছে বলে AC-03 pass নয়। AC-06-এ evaluation চালানো এবং
মানসম্মত উত্তর পাওয়া আলাদা ফল; অর্থগত ভুল ধরা পড়লে AC-03 fail থাকবে। আগে কোনো
সময়সাশ্রয়/accuracy দাবি করা হবে না। AC-10 সম্ভব না হলে Mehedi কারণ ও সীমিত internal
demo-এর সিদ্ধান্ত লিখবেন; internal walkthrough-কে officer validation বলা যাবে না।

## হস্তান্তর ও কাজের ক্রম

1. Nafisha: ছয়টি source-এর PDF/text/hash package ও সংশোধিত review notes দিন।
2. Akram: backend runbook অনুযায়ী runtime, migration, MCP ও worker যাচাই করুন।
3. Sojib: reindex → corpus lock → evaluation → Nafisha/domain reviewer-এর claim review।
4. Farhan: একই runtime-এ `/ask` ও `/sources` চালিয়ে AC-02/04/07/08-এর ফল দিন।
5. Mehedi: [ডেমো](../demo-script.md) এবং [ব্যবহারকারী পরীক্ষা](user-validation-bn.md)
   চালিয়ে [evidence log](../status/mehedi-delivery-2026-11-07.md) হালনাগাদ করুন।

Summary, identity/permissions ও approval workflow পরের milestone; এই scope তা
সম্পন্ন বলে দাবি করে না। বড় নতুন AI flow শুরু করার আগে baseline ও ব্যবহারকারীর
ফল দেখে অগ্রাধিকার পুনর্বিবেচনা করতে হবে।
