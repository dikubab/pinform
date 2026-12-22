"""Small-corpus lexical retrieval. Apply deployment scope before reading bytes."""

import hashlib
import math
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "library"


def tokens(text):
    return re.findall(r"[a-z]+|\d+(?:\.\d+)?", text.lower())


def ingest(root=ROOT, scope="public"):
    paths = list(root.glob("*"))
    if scope == "lab":
        paths += list((root / "lab").glob("*"))
    for path in sorted(paths):
        if (
            not path.is_file()
            or path.is_symlink()
            or path.suffix.lower() not in {".md", ".txt", ".pdf"}
        ):
            continue
        if path.resolve().parent not in (
            [root, root / "lab"] if scope == "lab" else [root]
        ):
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if path.suffix.lower() == ".pdf":
            from pypdf import PdfReader

            pages = [p.extract_text() or "" for p in PdfReader(path).pages]
        else:
            pages = [path.read_text(encoding="utf-8")]
        for page, body in enumerate(pages, 1):
            for block in re.split(r"\n\s*\n", body.strip()):
                words = block.split()
                for start in range(0, len(words), 140):
                    yield dict(
                        source=path.name,
                        page=page,
                        sha256=digest,
                        text=" ".join(words[start : start + 160]).strip("# "),
                    )


def retrieve(query, docs, k=4):
    counts = [Counter(tokens(d["text"])) for d in docs]
    n = len(counts)
    mean = sum(c.total() for c in counts) / max(n, 1) or 1
    terms = set(tokens(query))
    weights = {
        t: math.log((n + 1) / (0.5 + sum(t in c for c in counts))) for t in terms
    }
    ranked = []
    for doc, c in zip(docs, counts):
        norm = 1.5 * (0.25 + 0.75 * c.total() / mean)
        score = sum(weights[t] * c[t] * 2.5 / (c[t] + norm) for t in terms)
        if score:
            ranked.append(dict(doc, score=round(score, 4)))
    return sorted(ranked, key=lambda d: -d["score"])[:k]
