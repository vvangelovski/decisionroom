"""Cross-check saved vectors and certificates without importing runner or library."""

import json
from collections import Counter
from pathlib import Path


def audit() -> None:
    counts: Counter[str] = Counter()
    for block, cut in enumerate((2, 2, 1, 3, 1, 1, 2, 2, 1, 2)):
        rows = json.loads(Path(f"manifest/{block + 1:04}.json").read_bytes())["manifest"]
        ids = [f"DECISION{block * 10 + i:03}" for i in range(1, 11)]
        if [r["id"] for r in rows] != ids or any(r["blockers"] for r in rows):
            raise ValueError(ids)
        counts.update(r["status"] for r in rows)
        for key, seed in (("evidence", 17), ("seed22", 22)):
            e = [r[key] for r in rows]
            n = 4 if block in (1, 3, 7) else 3
            vector = [e[0][str((j, b))] for j in range(n) for b in (False, True)]
            offset = seed % len(vector)
            if e[1]["compiled"] != vector[offset:] + vector[:offset]:
                raise ValueError(ids[1])
            # Four predicate regions suffice, regardless of axis width.
            fallback, flag, high = vector[0], vector[1], vector[-2]
            masks = []
            for mask in range(16):
                result = []
                for region in (8, 10, 13, 15):
                    active = region & mask
                    first = (active & -active).bit_length()
                    result.append([None, high, flag, high, fallback][first])
                if result == vector[:2] + vector[-2:]:
                    masks.append(mask)
            if (
                masks != e[3]["equivalentMasks"]
                or min(m.bit_count() for m in masks) != e[3]["minimum"]
            ):
                raise ValueError(ids[3])
            if (
                e[4]["count"] != (n - cut) * (1 if high == flag else 2)
                or e[9]["version"] != seed
            ):
                raise ValueError(ids)
    print(counts)


if __name__ == "__main__":
    audit()
