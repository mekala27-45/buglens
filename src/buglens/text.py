from __future__ import annotations

import math
import re
from collections import Counter

STOP = set(
    "the a an and or to of in on for with is are was were be been it this that when then "
    "i we you they he she my our your at by from as into after before not no yes do does did "
    "can could should would will just so if but".split()
)


def tokens(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", (text or "").lower())
    out = []
    for word in words:
        if word in STOP or len(word) < 3:
            continue
        if word.endswith("ing") and len(word) > 6:
            word = word[:-3]
        elif word.endswith("ed") and len(word) > 5:
            word = word[:-2]
        elif word.endswith("es") and len(word) > 5:
            word = word[:-2]
        elif word.endswith("s") and len(word) > 4:
            word = word[:-1]
        out.append(word)
    return out


def cosine(left: str, right: str, corpus: list[str]) -> tuple[float, list[str]]:
    docs = [tokens(item) for item in corpus]
    total = max(len(docs), 1)
    frequency = Counter()
    for doc in docs:
        frequency.update(set(doc))

    def vector(text: str) -> dict[str, float]:
        counts = Counter(tokens(text))
        return {
            word: (1 + math.log(count)) * (math.log((total + 1) / (frequency[word] + 1)) + 1)
            for word, count in counts.items()
        }

    a, b = vector(left), vector(right)
    shared = sorted(set(a) & set(b), key=lambda word: -(a[word] * b[word]))
    denominator = math.sqrt(sum(v * v for v in a.values())) * math.sqrt(sum(v * v for v in b.values()))
    if not denominator:
        return 0.0, []
    return sum(a[word] * b[word] for word in shared) / denominator, shared[:8]


def clean_sentence(text: str) -> str:
    text = re.sub(r"\s+", " ", text or "").strip(" .")
    return text[:1].upper() + text[1:] if text else ""
