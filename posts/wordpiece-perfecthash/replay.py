# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
"""Replay the 0.22.2 candidate loop. Run alongside vocab.txt and dev-v2.0.json."""
from collections import Counter
import json
from pathlib import Path

import tokenizers
from tokenizers import models, normalizers, pre_tokenizers

assert tokenizers.__version__ == "0.22.2"
norm = normalizers.BertNormalizer(lowercase=True)
split = pre_tokenizers.BertPreTokenizer()
ids = {k: i for i, k in enumerate(Path("vocab.txt").read_text(encoding="utf-8").splitlines())}
model = models.WordPiece(ids)
data = json.loads(Path("dev-v2.0.json").read_bytes())
words = Counter(
    word
    for article in data["data"]
    for paragraph in article["paragraphs"]
    for qa in paragraph["qas"]
    for word, _ in split.pre_tokenize_str(norm.normalize_str(qa["question"]))
)


def replay(word):
    # Python slices use Unicode character indices. Convert the offsets back
    # to UTF-8 bytes when checking against the Rust model's token spans.
    assert 0 < len(word) <= 100
    start = tries = continuations = 0
    parts = []
    while start < len(word):
        marker = "##" if start else ""
        for end in range(len(word), start, -1):
            tries += 1
            continuations += bool(start)
            part = marker + word[start:end]
            if part in ids:
                span = (len(word[:start].encode()), len(word[:end].encode()))
                parts.append((part, ids[part], span))
                start = end
                break
        else:
            raise ValueError("Unexpected unknown word")
    assert parts == [(t.value, t.id, t.offsets) for t in model.tokenize(word)]
    return parts, tries, continuations


sizes = Counter()
total = marked = 0
for word, count in words.items():
    parts, tries, continuations = replay(word)
    sizes[len(parts)] += count
    total += count * tries
    marked += count * continuations
    if word in ("civil", "disobedience", "primes", "thermochronologic"):
        print(word, count, "occurrences,", tries, "candidates", parts)
print(len(words), "distinct inputs,", sum(words.values()), "pretokens")
print("Tokens per pretoken", sizes)
print(total, "candidates,", marked, "with the continuation marker")
assert sum(n * k for k, n in sizes.items()) == 146112
assert (len(words), sum(words.values()), sizes[1], total, marked) == (
    10036, 135770, 129567, 189614, 25854
)
