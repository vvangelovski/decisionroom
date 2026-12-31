"""Plan by default. Execution requires explicit later authorization."""

import argparse
import json
import subprocess
import sys
import sysconfig
from hashlib import sha256
from pathlib import Path
from statistics import median
from time import perf_counter_ns

type Data = dict[str, object]
type Job = tuple[str, str, str]
ROOT = Path("/sys/fs/cgroup")
SEEDS = (11, 73, 137)


def gil() -> dict[str, bool]:
    return {
        "free_build": bool(sysconfig.get_config_var("Py_GIL_DISABLED")),
        "enabled": bool(getattr(sys, "_is_gil_enabled", lambda: True)()),
    }


def guard() -> None:
    if not __debug__:
        raise RuntimeError("requires assertions")
    if (
        (ROOT / "cpu.max").read_text().split() != ["50000", "100000"]
        or int((ROOT / "memory.max").read_text()) != 1073741824
        or int((ROOT / "memory.swap.max").read_text()) != 0
    ):
        raise RuntimeError("caps")
    if int((ROOT / "memory.current").read_text()) >= 768 * 1024**2:
        raise RuntimeError("stop: memory headroom")
    if any(
        int(line.split()[1])
        for line in (ROOT / "memory.events").read_text().splitlines()
        if line.split()[0] in ("high", "max", "oom", "oom_kill")
    ):
        raise RuntimeError("stop: cgroup pressure")


def schedule(group: str, d: str) -> list[Job]:
    from .adapters import native, optional
    from .cases import domains

    if d not in domains:
        raise ValueError("domain")
    if group in ("wire", "normalized"):
        return [(group, name, d) for name in native + optional]
    if group == "phases":
        return [("cold", "standard", d), ("phases", "compiled", d)]
    if group == "threads":
        return [
            (task, "compiled", d) for task in ("serial", "two", "four", "async", "isolated")
        ]
    if group == "scale":
        return [(f"scale{n}", e, d) for n in (10, 100, 1000, 10000) for e in native]
    raise ValueError("group")


def rotate(jobs: list[Job], round_no: int) -> list[Job]:
    return jobs[round_no:] + jobs[:round_no]


def break_even(extra: int, standard: int, compiled: int) -> int | None:
    saving = standard - compiled
    if saving <= 0:
        return None
    return (max(0, extra) * 32 + saving - 1) // saving


def one(job: Job, seed: int, mode: str) -> Data:
    guard()
    args = [sys.executable, "-B"]
    if mode != "default":
        if not gil()["free_build"]:
            return {"status": "blocked", "detail": "no matched free build"}
        args += ["-X", "gil=" + mode]
    args += ["-m", "research.b100.worker", "--execute-approved", *job]
    env = {
        "PYTHONHASHSEED": str(seed),
        "OMP_NUM_THREADS": "1",
        "OPENBLAS_NUM_THREADS": "1",
        "MKL_NUM_THREADS": "1",
        "RAYON_NUM_THREADS": "1",
        "PYTHONNOUSERSITE": "1",
    }
    start = perf_counter_ns()
    try:
        r = subprocess.run(args, capture_output=True, env=env, timeout=8, check=False)
    except subprocess.TimeoutExpired:
        return {"status": "timed out"}
    elapsed = perf_counter_ns() - start
    guard()
    if r.returncode:
        return {"status": "blocked", "detail": r.stderr.decode(errors="replace")[-500:]}
    try:
        result: Data = json.loads(r.stdout)
    except (ValueError, UnicodeError):
        return {"status": "blocked", "detail": "invalid worker transcript"}
    if (
        mode != "default"
        and result.get("status") == "measured"
        and result.get("gil") != {"free_build": True, "enabled": mode == "1"}
    ):
        return {"status": "blocked", "detail": "runtime GIL state mismatch"}
    if job[0] == "cold" and result.get("status") == "measured":
        result["process_ns"] = elapsed
    return result


def summarize(records: list[Data]) -> Data:
    batches: dict[str, list[int]] = {}
    for rec in records:
        data = rec.get("data")
        if rec["status"] == "measured" and isinstance(data, dict) and "batch_ns" in data:
            batches.setdefault(str(rec["engine"]), []).extend(data["batch_ns"])
    stats = {
        k: {"min": min(v), "max": max(v), "median": median(v), "samples": len(v)}
        for k, v in batches.items()
        if len(v) == 9
    }
    return {
        "batch_ns": stats,
        "uncertainty": "observed min and max over three processes, no confidence claim",
    }


def estimate(reports: list[Data]) -> int | None:
    values: dict[str, list[int]] = {}
    for rec in reports:
        data = rec.get("data")
        if rec["status"] == "measured" and isinstance(data, dict) and "batch_ns" in data:
            name = str(rec["engine"])
            values.setdefault(name, []).extend(data["batch_ns"])
            values.setdefault(name + "setup", []).append(data["setup_ns"])
    if any(len(values.get(e, [])) != 9 for e in ("standard", "compiled")):
        return None
    return break_even(
        int(median(values["compiledsetup"]) - median(values["standardsetup"])),
        int(median(values["standard"])),
        int(median(values["compiled"])),
    )


def manifest() -> Data:
    import tomllib

    from .adapters import optional, provenance

    return {
        "python": sys.version,
        "platform": sys.platform,
        "gil": gil(),
        "decisionroom": tomllib.loads(Path("pyproject.toml").read_text())["project"]["version"],
        "license": "MIT",
        "caps": {"cpu": 0.5, "memory": 1073741824, "swap": 0},
        "license_sha256": sha256(Path("LICENSE").read_bytes()).hexdigest(),
        "optional": [provenance(n) for n in optional],
        "head": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True, timeout=2
        ).strip(),
        "seeds": SEEDS,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("group", choices=("wire", "normalized", "phases", "threads", "scale"))
    parser.add_argument("domain", choices=("maintenance", "procurement"))
    parser.add_argument("--execute-approved", action="store_true")
    parser.add_argument("--gil", choices=("0", "1", "default"), default="default")
    args = parser.parse_args()
    guard()
    jobs = schedule(args.group, args.domain)
    report = manifest()
    records: list[Data] = []
    stop = False
    for i, seed in enumerate(SEEDS[:1] if args.group == "scale" else SEEDS):
        for job in rotate(jobs, i):
            result = (
                one(job, seed, args.gil)
                if args.execute_approved and not stop
                else {"status": "unrun"}
            )
            records.append(dict(result, task=job[0], engine=job[1], domain=job[2], seed=seed))
            stop |= result["status"] in ("timed out", "incorrect") or (
                result["status"] == "blocked" and job[1] in ("standard", "compiled", "python")
            )
    report.update(
        records=records,
        summary=summarize(records),
        break_even_decisions=estimate(records),
        requested_gil=args.gil,
    )
    raw = json.dumps(report, sort_keys=True)
    print(
        json.dumps(
            {"sha256": sha256(raw.encode()).hexdigest(), "report": report}, sort_keys=True
        )
    )


if __name__ == "__main__":
    main()
