"""Кладе червоний звіт у evals/healer/red_builds/<Bn>/ і знімає визначення червоних кейсів.

  python3 scripts/snapshot_build.py B2 reports/run-....json [--sets-dir sets]

Знімок `cases.json` — це кейси такими, якими їх бачив прогін (для тимчасово змінених кейсів
це єдиний доказ, що саме було в наборі). Мітку тут не пишемо: розмітка — окремий крок і
окремий коміт (evals/healer/red_builds.jsonl).
"""
import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("build_id")
    ap.add_argument("report")
    ap.add_argument("--sets-dir", default="sets")
    ap.add_argument("--traces", default="", help="тека reports/traces/<stamp>, якщо знято")
    a = ap.parse_args()

    src = Path(a.report)
    report = json.loads(src.read_text(encoding="utf-8"))
    red = [c for c in report["cases"]
           if not (c.get("passed") if "passed" in c else (c.get("verdict") or {}).get("passed"))]
    ids = {c["id"] for c in red}

    defs = {}
    for f in sorted((ROOT / a.sets_dir).glob("l*.jsonl")):
        for line in f.read_text(encoding="utf-8").splitlines():
            if line.strip():
                c = json.loads(line)
                if c["id"] in ids:
                    defs[c["id"]] = {"set": f.stem, **{k: c[k] for k in (
                        "input", "expected_output", "context", "additional_metadata") if k in c}}

    out = ROOT / "evals/healer/red_builds" / a.build_id
    out.mkdir(parents=True, exist_ok=True)
    stamp = report["ran_at"][:19].replace("-", "").replace(":", "") + "Z"   # run-<час>.json, як у ранера
    dest = out / f"run-{stamp}.json"
    shutil.copy(src, dest)
    (out / "cases.json").write_text(json.dumps(defs, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if a.traces and Path(a.traces).is_dir():
        shutil.copytree(a.traces, out / "traces" / Path(a.traces).name, dirs_exist_ok=True)
    print(f"{a.build_id}: {dest.name} · profile {report['profile']} · set_hash {report['set_hash']} · "
          f"red {sorted(ids)} · case defs {sorted(defs)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
