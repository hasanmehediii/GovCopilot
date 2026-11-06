# OCR review rules (read fully before starting)

Folder: /Users/jubayerahmedsojib/Desktop/GovCopilot/eval/results/experiments/reextract

You are checking OCR output of official Bangladeshi government PDFs (Bangla, some English)
against the page images. The page image is the only truth.

For each page assigned to you:
1. Read `review/<page>.txt`. Each `L<n>:` line is the merged text of one printed line; under it,
   each `#<i>` item is one doubtful word with `choice=` (current pick) and what each engine read
   (`qwen3vl`, `qwen25vl`, `surya`, or `bijoy` = converted PDF text layer). `None` = that engine had
   no word there. `EXTRA-AFTER` = an engine read extra words right after word #i that the merged
   text does not have (possible dropped text).
2. Look at the image strips `review/<page>-0.png`, `review/<page>-1.png`, ... (Read tool). Each strip
   row is labelled `L<n>` and shows that printed line. If a strip is unclear or a line seems missing,
   open the full page `pages/<page>.png`.
3. Decide every item. Check the whole printed word letter by letter: conjuncts (ক্ষ, ঙ্গ, ন্ত্র, ষ্ট),
   vowel signs (ু vs ূ, ি vs ী), ৎ, reph (র্), hasanta, and every digit. Engines often agree on a
   wrong but plausible word (e.g. প্রয়োজ্য for printed প্রযোজ্য, লক্ষ্য for printed লক্ষ্যে,
   বেতনক্ষেত্রের for printed বেতনস্কেলের). Never trust a majority; trust the image.
4. Write the exact printed text in standard Unicode Bangla. Keep the document's own spelling even if
   unusual. Old fonts draw সঙ্গে like "সঙ্গো": write সঙ্গে. Use Bangla digits where the page uses them,
   ASCII where the page prints ASCII. Keep the printed punctuation (। ; : , ' " ( ) /), with curly
   quotes written as ' or ".
5. If EXTRA-AFTER text really is printed right after word #i and is missing from the line, the
   decision for #i is the word followed by the missing words, separated by spaces.
   A word that is not printed at all: decision "" (empty string).

Output: write ONLY changes (items where the correct text differs from `choice=`) to the JSON file
named in your task, shaped like {"<page>": {"<i>": "<correct text>"}}, using the item numbers as
strings. Include every assigned page as a key, even with {} if nothing changes. Also add
"_notes": {"<page>": "..."} for anything that the items do not cover (e.g. a whole line missing
from the merged text, a table, unreadable spots), quoting the printed text you see.

Do not edit any other file. Do not guess: if a spot is truly unreadable even in the full page image,
keep `choice` and mention it in `_notes`.
