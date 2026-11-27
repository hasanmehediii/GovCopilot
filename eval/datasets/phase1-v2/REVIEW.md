# Phase 1: independent review handoff

All labels are candidates. Record AI review separately from human/domain approval.
Do not tune prompts/retrieval using validation/test questions. Read the source PDF,
verify page labels and answerability, and record reviewer identity/time per case.
Updating cases invalidates their hashes and requires new reviews.

| Case | Split | Question | Expected pages |
| --- | --- | --- | --- |
| QA-MOPA-003-01 | dev | ইন্টার্নশিপ নীতিমালার আওতায় প্রার্থীর আবেদনের ন্যূনতম শিক্ষাগত যোগ্যতা কী? | MOPA-003:p3 |
| QA-MOPA-003-01-EN | dev | What is the minimum educational qualification for an internship applicant? | MOPA-003:p3 |
| QA-MOPA-003-02 | dev | সরকারি বা রাষ্ট্রায়ত্ত প্রতিষ্ঠানে ইন্টার্নশিপের মেয়াদকাল কতদিন হতে পারে? | MOPA-003:p4 |
| QA-MOPA-003-02-EN | dev | What internship duration is permitted in government or state-owned institutions? | MOPA-003:p4 |
| QA-MOPA-003-03 | dev | ইন্টার্নশিপের আবেদনকারীর জন্য নাগরিকত্ব সংক্রান্ত কী শর্ত রয়েছে? | MOPA-003:p3 |
| QA-MOPA-003-03-EN | dev | What citizenship condition applies to internship applicants? | MOPA-003:p3 |
| QA-MOPA-003-04 | dev | ইন্টার্নশিপের অবসান বা বাতিল করার কারণসমূহ কী কী? | MOPA-003:p5 |
| QA-MOPA-003-04-EN | dev | What are the grounds for termination or cancellation of an internship? | MOPA-003:p5 |
| QA-MOPA-003-05 | dev | ইন্টার্নশিপ নীতিমালা ২০২৩ কোন তারিখে এবং কোন সংবিধানের অনুচ্ছেদের আলোকে জারি করা হয়? | MOPA-003:p1 |
| QA-MOPA-003-05-EN | dev | When was the Internship Policy 2023 issued, and which constitutional article is cited? | MOPA-003:p1 |
| QA-CAB-008-01 | validation | সরকারি প্রতিষ্ঠানে সামাজিক যোগাযোগ মাধ্যম অ্যাকাউন্টের এডমিন বা মডারেটর হিসেবে কত সদস্যের টিম দায়িত্ব পালন করতে পারে? | CAB-008:p4 |
| QA-CAB-008-01-EN | validation | How many people may administer or moderate an institution's social media account? | CAB-008:p4 |
| QA-CAB-008-02 | validation | সামাজিক যোগাযোগ মাধ্যম ব্যবহার নির্দেশিকা ২০১৯-এর অধিক্ষেত্র কোন কোন প্রতিষ্ঠানের ক্ষেত্রে প্রযোজ্য? | CAB-008:p3 |
| QA-CAB-008-02-EN | validation | Which institutions fall within the scope of the social media guideline 2019? | CAB-008:p3 |
| QA-CAB-008-03 | validation | সরকারি প্রতিষ্ঠানের সামাজিক যোগাযোগ মাধ্যমে কোন ধরনের পোস্ট বা কনটেন্ট প্রকাশ করা যাবে না? | CAB-008:p6 |
| QA-CAB-008-03-EN | validation | What posts or content must not be published on an official social media account? | CAB-008:p6 |
| QA-CAB-008-04 | validation | সামাজিক যোগাযোগ মাধ্যমের অফিসিয়াল পেজের ব্যানারে কোন কোন তথ্য দৃষ্টিগ্রাহ্য স্থানে থাকতে হবে? | CAB-008:p4 |
| QA-CAB-008-04-EN | validation | What information must be prominently displayed on an official social media page banner? | CAB-008:p4 |
| QA-MOPA-005-01 | test | সরকারি ই-মেইল নীতিমালা ২০১৮ অনুযায়ী পাসওয়ার্ড এবং গোপনীয়তা রক্ষার নিয়ম কী? | MOPA-005:p5 |
| QA-MOPA-005-01-EN | test | What password and confidentiality rules are specified in the government email policy 2018? | MOPA-005:p5 |
| QA-MOPA-005-02 | test | সরকারি ই-মেইল নীতিমালা ২০১৮ কোন তারিখে প্রজ্ঞাপন আকারে জারি করা হয় এবং এটি কখন কার্যকর হয়? | MOPA-005:p1, MOPA-005:p3 |
| QA-MOPA-005-02-EN | test | When was the government email policy 2018 issued and when does it take effect? | MOPA-005:p1, MOPA-005:p3 |
| QA-MOPA-005-03 | test | সরকারি ই-মেইল সেবা ব্যবহার না করলে সংশ্লিষ্ট প্রতিষ্ঠানকে সার্ভার রাখার ক্ষেত্রে কী শর্ত পূরণ করতে হবে? | MOPA-005:p4 |
| QA-MOPA-005-03-EN | test | What server requirements apply if an institution does not use the government email service? | MOPA-005:p4 |
| QA-MOPA-005-04 | test | গোপনীয় শ্রেণিভুক্ত ই-মেইল আদান-প্রদানের ক্ষেত্রে নীতিমালায় কী ব্যবহারের সুপারিশ করা হয়েছে? | MOPA-005:p6 |
| QA-MOPA-005-04-EN | test | What is recommended when exchanging classified email? | MOPA-005:p6 |
| QA-MOPA-004-01 | test | প্রশিক্ষক পুলের সদস্য বাছাই কমিটির সভাপতি কে হবেন? | MOPA-004:p4 |
| QA-MOPA-004-01-EN | test | Who chairs the trainer-pool member selection committee? | MOPA-004:p4 |
| QA-MOPA-004-02 | test | প্রশিক্ষক পুল গঠন ও ব্যবস্থাপনা নীতিমালা ২০২২ কোন তারিখে জারি করা হয়? | MOPA-004:p1 |
| QA-MOPA-004-02-EN | test | On what date was the trainer-pool formation and management policy 2022 issued? | MOPA-004:p1 |
| QA-MOPA-004-03 | test | প্রশিক্ষক পুলের সদস্য বাছাইয়ে উপস্থাপনার (presentation) জন্য কত নম্বর বরাদ্দ থাকে? | MOPA-004:p5 |
| QA-MOPA-004-03-EN | test | How many marks are allocated to the presentation in trainer-pool member selection? | MOPA-004:p5 |
| QA-MOPA-004-04 | test | প্রশিক্ষক পুল গঠনের প্রধান উদ্দেশ্য কী? | MOPA-004:p3 |
| QA-MOPA-004-04-EN | test | What is the main purpose of establishing a trainer pool? | MOPA-004:p3 |
| QA-MOPA-001-01 | test | উচ্চশিক্ষা সম্পন্ন করার ক্ষেত্রে কর্মচারী পূর্ণ বা আংশিক বৃত্তি পেলে প্রেষণ মঞ্জুরের নিয়ম কী? | MOPA-001:p2 |
| QA-MOPA-001-01-EN | test | What deputation provisions apply when an employee receives a full or partial scholarship? | MOPA-001:p2 |
| QA-MOPA-001-02 | test | জনপ্রশাসন প্রশিক্ষণ ও উচ্চশিক্ষা নীতিমালা ২০২৩-এর সংশোধিত প্রজ্ঞাপনটি কোন আইনের ক্ষমতাবলে জারি করা হয়েছে? | MOPA-001:p1 |
| QA-MOPA-001-02-EN | test | Under which Act was the amendment to the training and higher education policy 2023 issued? | MOPA-001:p1 |
| QA-MOPA-001-03 | test | উচ্চশিক্ষা নীতিমালা সংশোধন প্রজ্ঞাপনটির জারির তারিখ কত? | MOPA-001:p1 |
| QA-MOPA-001-03-EN | test | What is the issue date of the higher education policy amendment notification? | MOPA-001:p1 |
| UNANS-001 | dev | ইন্টার্নশিপ নীতিমালায় ইন্টার্নদের মাসিক ভাতার নির্দিষ্ট টাকার পরিমাণ কত উল্লেখ আছে? | unanswerable |
| UNANS-001-EN | dev | What exact monthly allowance amount does the internship policy specify for interns? | unanswerable |
| UNANS-002 | dev | বাংলাদেশ সরকারের ই-পাসপোর্ট আবেদনের জন্য ফি কত টাকা নির্ধারণ করা হয়েছে? | unanswerable |
| UNANS-002-EN | dev | What is the application fee for a Bangladesh electronic passport? | unanswerable |
| UNANS-003 | dev | সরকারি কর্মকর্তাদের পেনশন গ্র্যাচুইটি গণনার নতুন হার কত? | unanswerable |
| UNANS-003-EN | dev | What is the new rate used to calculate government officers' pension gratuity? | unanswerable |
| UNANS-004 | validation | সামাজিক যোগাযোগ মাধ্যম নীতিমালায় ফেসবুক পেজ খোলার জন্য কত টাকা লাইসেন্স ফি দিতে হবে? | unanswerable |
| UNANS-004-EN | validation | What Facebook page licensing fee is specified by the social media guideline? | unanswerable |
| UNANS-005 | test | সরকারি ই-মেইল ব্যবহারে কর্মকর্তা ব্যক্তিগত কাজে দিনে সর্বোচ্চ কয়টি ই-মেইল পাঠাতে পারবেন? | unanswerable |
| UNANS-005-EN | test | What daily maximum does the email policy set for an officer's personal emails? | unanswerable |
| UNANS-006 | test | প্রশিক্ষক পুলের সদস্যদের জন্য প্রতি সেশনের সম্মানীর নির্দিষ্ট টাকার হার কত? | unanswerable |
| UNANS-006-EN | test | What exact per-session honorarium is specified for trainer-pool members? | unanswerable |
| UNANS-007 | dev | সরকারি চাকরিতে অবসরের বয়সসীমা ৬৫ বছরে উন্নীত করার গেজেট নম্বর কত? | unanswerable |
| UNANS-007-EN | dev | What is the gazette number raising government retirement age to 65? | unanswerable |
| UNANS-008 | dev | ইন্টার্নশিপ চলাকালীন একজন ইন্টার্ন মাতৃত্বকালীন ছুটির কত মাস পাবেন? | unanswerable |
| UNANS-008-EN | dev | How many months of maternity leave does the internship policy grant an intern? | unanswerable |
| UNANS-009 | dev | ট্রাফিক আইন লঙ্ঘনে হেলমেট না পরলে কত টাকা জরিমানা করা হবে? | unanswerable |
| UNANS-009-EN | dev | What is the traffic fine for not wearing a helmet? | unanswerable |
| UNANS-010 | validation | সরকারি প্রতিষ্ঠানে ইউটিউব চ্যানেলের সাবস্ক্রাইবার ১ লাখ হলে সিলভার বাটন কোথায় রাখতে হবে? | unanswerable |
| UNANS-010-EN | validation | Where must a government institution keep its YouTube Silver Button at 100000 subscribers? | unanswerable |
| P1-MOPA-002-01 | test | প্রশিক্ষণ ও উচ্চশিক্ষা নীতিমালা ২০২৩ কাদের জন্য প্রযোজ্য? | MOPA-002:p3 |
| P1-MOPA-002-01-EN | test | To whom does the training and higher education policy 2023 apply? | MOPA-002:p3 |
| P1-MOPA-002-02 | test | নীতিমালায় প্রশিক্ষণ প্রতিষ্ঠান সরেজমিনে পরিদর্শনের ব্যবধান কী বলা হয়েছে? | MOPA-002:p4 |
| P1-MOPA-002-02-EN | test | What interval does the policy specify for on-site inspection of training institutions? | MOPA-002:p4 |
| P1-MOPA-001-UNANS-01 | test | এই নথিতে সরকারি ইমেইলের দৈনিক সর্বোচ্চ attachment size কত বলা হয়েছে? | unanswerable |
| P1-MOPA-001-UNANS-01-EN | test | What daily maximum attachment size for government email does this document specify? | unanswerable |
| P1-MOPA-002-UNANS-01 | test | এই নথিতে সরকারি ইমেইলের দৈনিক সর্বোচ্চ attachment size কত বলা হয়েছে? | unanswerable |
| P1-MOPA-002-UNANS-01-EN | test | What daily maximum attachment size for government email does this document specify? | unanswerable |

## Source evidence

- MOPA-002: [publisher](https://mopa.gov.bd/pages/policies/জনপ্রশাসন-প্রশিক্ষণ-ও-উচ্চশিক্ষা-নীতিমালা-২০২৩-f5825a-69413991a31054345f0e5dd2); [pinned PDF](../../../data/raw/MOPA-002-970ee60125270ec8.pdf); [pinned text](../../../data/reviewed/MOPA-002-970ee60125270ec8.json); PDF SHA-256 `970ee60125270ec8d661a43b86f86a2c3d31ed23cb594361395c549116fb6a43`.
- MOPA-001: [publisher](https://mopa.gov.bd/pages/policies/জনপ্রশাসন-প্রশিক্ষণ-ও-উচ্চশিক্ষা-নীতিমালা-২০২৩-সংশোধিত-ok8xa1-696dfd23d4e8094fc203f8de); [pinned PDF](../../../data/raw/MOPA-001-528c911ed6970387.pdf); [pinned text](../../../data/reviewed/MOPA-001-528c911ed6970387.json); PDF SHA-256 `528c911ed6970387fa89c5e965fb5c51bebce4c38723ef229a5fb143cc2a483c`.
- MOPA-004: [publisher](https://mopa.gov.bd/pages/policies/প্রশিক্ষক-পুল-গঠন-ও-ব্যবস্থাপনা-নীতিমালা-২০২২-63af8d-69413991a31054345f0e5dc3); [pinned PDF](../../../data/raw/MOPA-004-7ff0f7de52bf39ce.pdf); [pinned text](../../../data/reviewed/MOPA-004-7ff0f7de52bf39ce.json); PDF SHA-256 `7ff0f7de52bf39ce974fa4afd840808e3738c444f94bfe6462269c4931b3eeb1`.
- MOPA-003: [publisher](https://mopa.gov.bd/pages/policies/ইন্টার্নশিপ-নীতিমালা-২০২৩-9bcc13-69413991a31054345f0e5df7); [pinned PDF](../../../data/raw/MOPA-003-60b97dfceedf1bc3.pdf); [pinned text](../../../data/reviewed/MOPA-003-60b97dfceedf1bc3.json); PDF SHA-256 `60b97dfceedf1bc3162f01b61ae7769799ab11fdb652630a061eceab0ba472dc`.
- MOPA-005: [publisher](https://mopa.gov.bd/pages/policies/সরকারি-ই-মেইল-নীতিমালা-২০১৮-3fe274-69413991a31054345f0e5dc9); [pinned PDF](../../../data/raw/MOPA-005-2a5f695c9ecae4ac.pdf); [pinned text](../../../data/reviewed/MOPA-005-2a5f695c9ecae4ac.json); PDF SHA-256 `2a5f695c9ecae4ac0ac82712a5985267ce0c1f6341dedf61ccb14583a8f84bb8`.
- CAB-008: [publisher](https://cabinet.gov.bd/pages/policies/সরকারি-প্রতিষ্ঠানে-সামাজিক-যোগাযোগ-মাধ্যম-ব্যবহার-সংক্রান্ত-801bbb-69403137c4774958d7b41b6e); [pinned PDF](../../../data/raw/CAB-008-48f9cf6cc537f684.pdf); [pinned text](../../../data/reviewed/CAB-008-48f9cf6cc537f684.json); PDF SHA-256 `48f9cf6cc537f6842a95476fc7b3729380801c4c518caacfce4b253a91367608`.
