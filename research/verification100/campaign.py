"""One writer. Each immutable checkpoint contains ten manifest records."""

import argparse
import hashlib
import json
from pathlib import Path

from trials import check, encode, trial

from decisionroom.matrix import Record

CAP = 32768


def batch(index: int) -> list[Record]:
    start = index % 10 * 10 + 1
    seeds = (17, 22) if index < 10 else (100 + index // 10,)
    records = []
    for number in range(start, start + 10):
        row = trial(number, seeds[0])
        if len(seeds) > 1:
            second = trial(number, seeds[1])
            row["seed22"] = second["evidence"]
        records.append(row)
    return records


def pack(index: int, rows: list[Record]) -> bytes:
    body = encode([index, rows])
    return (
        encode(
            {
                "checkpoint": index + 1,
                "manifest": rows,
                "sha256": hashlib.sha256(body.encode()).hexdigest(),
            }
        )
        + "\n"
    ).encode()


def save(path: Path, data: bytes) -> None:
    if len(data) > CAP:
        raise ValueError("disk bound")
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(data)
    tmp.replace(path)


def read(path: Path, index: int) -> bytes:
    with path.open("rb") as f:
        data = f.read(CAP + 1)
    if len(data) > CAP:
        raise ValueError("oversized")
    rows = json.loads(data)["manifest"]
    if data != pack(index, rows) or [r["id"] for r in rows] != [
        f"DECISION{index % 10 * 10 + n:03}" for n in range(1, 11)
    ]:
        raise ValueError("invalid checkpoint")
    return data


def run(root: Path, total: int, limit: int, replay: bool, retry: bool) -> None:
    root.mkdir(exist_ok=True)
    failed = root / "failure.json"
    if failed.exists() and not retry:
        raise ValueError("inspect failure before --retry")
    paths = [root / f"{i + 1:04}.json" for i in range(total)]
    prefix = 0
    for i, path in enumerate(paths):
        if path.exists():
            if prefix != i:
                raise ValueError("noncontiguous checkpoints")
            read(path, i)
            prefix += 1
    if replay and (prefix != total or limit < total):
        raise ValueError("incomplete replay")
    start = 0 if replay else prefix
    done = 0
    for i in range(start, min(total, start + limit)):
        path = paths[i]
        try:
            actual = pack(i, batch(i))
            if replay:
                check(actual.decode(), read(path, i).decode(), i)
            else:
                save(path, actual)
                read(path, i)
        except Exception as exc:
            save(failed, encode([i + 1, repr(exc)[:4000]]).encode())
            raise
        done += 1
        print("verified" if replay else "saved", path)
    print("batches processed", done)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--rounds", type=int, default=1, choices=range(1, 101), metavar="1..100"
    )
    parser.add_argument("--limit", type=int, default=1)
    parser.add_argument("--replay", action="store_true")
    parser.add_argument("--retry", action="store_true")
    parser.add_argument("--cleared", action="store_true")
    args = parser.parse_args()
    if args.rounds > 1 and not args.cleared:
        parser.error("requires separate supervisor clearance")
    if not 1 <= args.limit <= 1000:
        parser.error("limit outside 1..1000")
    total = 10 * args.rounds
    run(
        Path("manifest" if args.rounds == 1 else "extended"),
        total,
        total if args.replay else args.limit,
        args.replay,
        args.retry,
    )


if __name__ == "__main__":
    main()
