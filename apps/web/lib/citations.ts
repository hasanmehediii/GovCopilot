import type { Answer } from "@/lib/api";

export type Segment = { text: string; quoted: boolean };

// The characters Python's str.split() treats as whitespace, so matching here agrees
// with normalize_quote() in services/rag/guardrails.py.
const space = "\\t\\n\\v\\f\\r \\x1c-\\x1f\\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000";
const spaces = new RegExp(`[${space}]+`);
const words = new RegExp(`[^${space}]+`, "g");

/** NFC with whitespace runs collapsed to one space, as the citation guardrail compares quotes. */
export function normalizeQuote(value: string): string {
  return value.normalize("NFC").split(spaces).filter(Boolean).join(" ");
}

type Word = { start: number; end: number; normalStart: number; normalEnd: number; unchanged: boolean };

/** Finds a quote in a passage the way the guardrail accepts it: exactly first, then
 * after normalization. Normalization never crosses whitespace, so each word is
 * normalized on its own. When NFC changes a word's length, the match widens to that word. */
export function findQuote(text: string, quote: string): [number, number] | null {
  const trimmed = quote.trim();
  if (!trimmed) return null;
  const exact = text.indexOf(trimmed);
  if (exact >= 0) return [exact, exact + trimmed.length];
  const target = normalizeQuote(trimmed);
  const list: Word[] = [];
  let normal = "";
  for (const match of text.matchAll(words)) {
    const word = match[0].normalize("NFC");
    if (normal) normal += " ";
    const start = match.index;
    list.push({ start, end: start + match[0].length, normalStart: normal.length, normalEnd: normal.length + word.length, unchanged: word === match[0] });
    normal += word;
  }
  const found = normal.indexOf(target);
  if (found < 0) return null;
  const last = found + target.length;
  const first = list.find((word) => word.normalStart <= found && found < word.normalEnd);
  const final = list.find((word) => word.normalStart < last && last <= word.normalEnd);
  if (!first || !final) return null;
  return [
    first.unchanged ? first.start + found - first.normalStart : first.start,
    final.unchanged ? final.start + last - final.normalStart : final.end,
  ];
}

/** Splits a passage into quoted and plain parts. A quote that is not found leaves the text plain. */
export function quoteSegments(text: string, quotes: string[]): Segment[] {
  const ranges = quotes.map((quote) => findQuote(text, quote))
    .filter((range): range is [number, number] => range !== null)
    .sort((a, b) => a[0] - b[0]);
  const merged: [number, number][] = [];
  for (const [start, end] of ranges) {
    const last = merged.at(-1);
    if (last && start <= last[1]) last[1] = Math.max(last[1], end);
    else merged.push([start, end]);
  }
  const segments: Segment[] = [];
  let cursor = 0;
  for (const [start, end] of merged) {
    if (start > cursor) segments.push({ text: text.slice(cursor, start), quoted: false });
    segments.push({ text: text.slice(start, end), quoted: true });
    cursor = end;
  }
  if (cursor < text.length) segments.push({ text: text.slice(cursor), quoted: false });
  return segments;
}

/** Maps each evidence chunk to the 1-based numbers of the citations that quote it. */
export function citationNumbers(citations: Answer["citations"]): Map<string, number[]> {
  const numbers = new Map<string, number[]>();
  citations.forEach(({ chunk_id }, index) => numbers.set(chunk_id, [...(numbers.get(chunk_id) ?? []), index + 1]));
  return numbers;
}
