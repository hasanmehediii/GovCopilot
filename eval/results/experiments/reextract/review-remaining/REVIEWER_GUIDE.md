# Review guide: 567 doubtful words in 36 pages

Thank you for helping. The text of 6 official documents was read by three OCR engines. Where they
disagreed, a person must look at the printed line and say what is really printed. 48 pages are
already done; these 36 remain:

CAB-008 p2–p6 · MOPA-001 p1–p2 · MOPA-002 p7–p20, p27–p30, p40 · MOPA-003 p6–p8 · MOPA-004 p7–p13

## সংক্ষেপে (বাংলা)

১. `remaining_review.csv` ফাইলটি Excel বা Google Sheets-এ খুলুন (UTF-8)।
২. প্রতিটি সারিতে একটি সন্দেহজনক শব্দ। `image` কলামের ছবিতে ছাপা লাইনটি আছে;
   `context` কলামে শব্দটি [[ ]] দিয়ে চিহ্নিত।
৩. `current` যদি ছবির সঙ্গে হুবহু মেলে, `correct` ফাঁকা রাখুন।
৪. না মিললে `correct` কলামে ছাপা লেখাটি হুবহু লিখুন। শব্দটি ছাপাই না থাকলে লিখুন `DELETE`।
৫. প্রতিটি অক্ষর, যুক্তাক্ষর, কার-চিহ্ন (ু/ূ, ি/ী), রেফ, ৎ ও প্রতিটি সংখ্যা মিলিয়ে দেখুন।
   ইঞ্জিনগুলোর সংখ্যাগরিষ্ঠ মতকে বিশ্বাস করবেন না; শুধু ছবিকে বিশ্বাস করুন।
৬. কাজ শেষে CSV হিসেবে সংরক্ষণ করে Sojib-কে দিন।

## Columns

| Column | Meaning |
| --- | --- |
| `page`, `line`, `item` | Where the word is. Do not edit. |
| `image` | Picture of the printed line, e.g. `img/CAB-008-p2-i37.png`. This is the truth. |
| `context` | Four words either side; the doubtful word is inside `[[ ]]`. |
| `current` | The text the system will use if you leave `correct` empty. |
| `qwen3vl`, `qwen25vl`, `surya`, `bijoy` | What each engine read (empty = it read nothing there). |
| `extra_after` | Words an engine read right after this word that are missing from `current`. |
| **`correct`** | **Fill only if `current` is wrong.** |
| `comment` | Anything unclear: a missing line, a table, an unreadable spot. |

## How to fill `correct`

- `current` matches the image exactly → leave `correct` empty.
- `current` is wrong → type exactly what is printed, in standard Unicode Bangla.
- The word is not printed at all → type `DELETE`.
- `extra_after` text really is printed next and is missing → type the word followed by the missing
  words, separated by spaces.
- Keep the document's own spelling, even if unusual. Old fonts draw সঙ্গে like "সঙ্গো": type সঙ্গে.
- Bangla digits where the page uses them; English digits where the page prints English.
- Keep printed punctuation (। ; : , ( ) /). Quotes may be typed as ' or ".

Check every letter: conjuncts (ক্ষ, ঙ্গ, ন্ত্র, ষ্ট), vowel signs (ু/ূ, ি/ী), reph (র্), ৎ, hasanta
and every digit. The engines often agree on a wrong but plausible word, for example:

| Printed | Engines said |
| --- | --- |
| লক্ষণীয় | লক্ষ্মীয় |
| প্রযোজ্য | প্রয়োজ্য |
| লক্ষ্যে | লক্ষ্য |
| বেতনস্কেলের | বেতনক্ষেত্রের |

If a line image is unclear, open the official PDF (link in `data/source_register.csv`,
`official_pdf_url`) at that page.

## After the review (for Sojib)

From `eval/results/experiments/reextract/`:

1. `python import_review.py` → writes `decisions-human.json` from the filled CSV.
2. Follow the remaining steps in `../reextract/STATUS.md` (`qa.py`, `finalize.py`, ingest, evaluation).
