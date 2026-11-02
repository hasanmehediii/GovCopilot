import type { Answer } from "@/lib/api";

export type Segment = { text: string; quoted: boolean };

/** Splits a passage into quoted and plain parts. Quotes are matched trimmed, as the
 * citation guardrail checks them; a quote that is not found leaves the text plain. */
export function quoteSegments(text: string, quotes: string[]): Segment[] {
  const ranges = quotes.map((quote) => quote.trim()).filter(Boolean)
    .map((quote): [number, number] => { const start = text.indexOf(quote); return [start, start + quote.length]; })
    .filter(([start]) => start >= 0)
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
