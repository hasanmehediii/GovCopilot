"""Page-preserving baseline chunker; legal heading alignment is a later feature."""


def chunk_pages(pages: list[tuple[int, str]], size: int = 1600, overlap: int = 200):
    if size <= overlap or overlap < 0:
        raise ValueError("Chunk size must exceed a nonnegative overlap.")
    for page, text in pages:
        start = 0
        while start < len(text):
            end = min(start + size, len(text))
            if end < len(text):
                boundary = text.rfind(" ", start + size // 2, end)
                if boundary > start:
                    end = boundary
            passage = text[start:end].strip()
            if passage:
                yield page, passage
            if end == len(text):
                break
            start = max(start + 1, end - overlap)
