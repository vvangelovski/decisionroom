"""In-memory column snapshot for repeated policy previews."""

import collections.abc as abc
from array import array
from bisect import bisect_left, bisect_right

from .matrix import Matrix, Record, Result, require

type Rows = abc.Iterable[object]


class Snapshot:
    def __init__(self, base, records):  # type: (Matrix, Rows) -> None
        self.base: Matrix = base
        self._columns: dict[str, list[int]] = {k: [] for k in base._fields}
        self._postings: dict[str, tuple[list[int], dict[int, array[int]]]] = {}
        self._rest: dict[str, array[int]] = {}
        self._values = []
        for row in records:
            encoded = base._encode(row)
            self._values.append(base._value(base._mask(encoded)))
            for k, v in encoded.items():
                self._columns[k].append(v)

    def __len__(self):  # type: () -> int
        return len(self._values)

    def index(self, *fields):  # type: (*str) -> Snapshot
        for k in fields:
            posting: dict[int, array[int]] = {}
            for i, v in enumerate(self._columns[k]):
                if v not in posting:
                    posting[v] = array("Q")
                posting[v].append(i)
            self._postings[k] = sorted(posting), posting
            if self.base._full < 2**64:
                rest = array("Q", [self.base._full]) * len(self)
                for other, _, edges, masks in self.base._index:
                    if other == k:
                        continue
                    for i, value in enumerate(self._columns[other]):
                        rest[i] &= masks[bisect_right(edges, value) - 1]
                self._rest[k] = rest
        return self

    def preview(self, new, *, incremental=True):  # type: (Matrix, bool) -> Record
        base = self.base
        require(base._fields == new._fields, "Incompatible schemas")
        stable = (
            incremental
            and base._mode == new._mode
            and [(r[0], r[2]) for r in base._rows] == [(r[0], r[2]) for r in new._rows]
        )
        candidates: set[int] = set()
        affected = []
        if stable:
            for (k, _, edges, masks), (_, _, ee, mm) in zip(
                base._index, new._index, strict=True
            ):
                if edges == ee and masks == mm:
                    continue
                affected.append((k, ee, mm))
                if k not in self._postings:
                    self.index(k)
                values, posting = self._postings[k]
                cuts = sorted(set(edges) | set(ee))
                for j, v in enumerate(cuts):
                    if masks[bisect_right(edges, v) - 1] == mm[bisect_right(ee, v) - 1]:
                        continue
                    start = bisect_left(values, v)
                    stop = (
                        bisect_left(values, cuts[j + 1]) if j + 1 < len(cuts) else len(values)
                    )
                    for index in range(start, stop):
                        candidates.update(posting[values[index]])
                        if len(candidates) > len(self) // 2:
                            stable = False
                            break
                    if not stable:
                        break
                if not stable:
                    break
        rows = sorted(candidates) if stable else range(len(self))
        changes: list[Record] = []
        if stable and len(affected) == 1 and affected[0][0] in self._rest:
            k, edges, masks = affected[0]
            rest = self._rest[k]
            col = self._columns[k]
            resolve: abc.Callable[[int], Result] = new._value
            if new._mode == "first" and len(new._rows) <= 10:
                answers: list[Result | None] = [None] + [
                    new._rows[(v & -v).bit_length() - 1][2] for v in range(1, new._full + 1)
                ]

                def lookup(bits: int) -> Result:
                    if not bits:
                        return new._value(bits)
                    answer = answers[bits]
                    if answer is None:
                        raise ValueError("No match")
                    return answer

                resolve = lookup

            for i in rows:
                after = resolve(rest[i] & masks[bisect_right(edges, col[i]) - 1])
                if after != self._values[i]:
                    changes.append({"index": i, "before": self._values[i], "after": after})
            return {"examined": len(rows), "total": len(self), "changes": changes}
        for i in rows:
            mask = new._full
            for k, _, edges, masks in new._index:
                mask &= masks[bisect_right(edges, self._columns[k][i]) - 1]
            after = new._value(mask)
            if after != self._values[i]:
                changes.append({"index": i, "before": self._values[i], "after": after})
        return {"examined": len(rows), "total": len(self), "changes": changes}
