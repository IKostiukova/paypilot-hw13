"""CI-агент PayPilot: тріаж червоного білда і пропозиція правки.

Три режими, жоден нічого не застосовує:
  review  — читає звіт `eval-report` червоного daily, друкує коментар до PR
            (гіпотеза + доказ + посилання на артефакт). Рівень: Read + Compute.
  triage  — для кожного білда з red_builds.jsonl дає гіпотезу і дію.
  heal    — для кожного білда пише пропозицію правки у evals/healer/proposals/.

Агент НЕ бачить `label`, `correct_action`, `labeled_on`, `evidence` з red_builds.jsonl:
контекст збирається лише зі звіту, знімка кейса (`cases.json`) і джерела системи.
Клас правки (`system` / `evaluator`) визначають шляхи в diff'і, а не слова агента.
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HYPOTHESES = ("real_defect", "stale_case", "flaky", "environment")
ACTIONS = ("fix_system", "fix_case", "move_layer", "rerun")
# Дія однозначно випливає з гіпотези; якщо модель каже інакше — виправляємо й позначаємо.
ACTION_FOR = {
    "real_defect": "fix_system",
    "stale_case": "fix_case",
    "flaky": "move_layer",
    "environment": "rerun",
}

# Вимірник: усе, чого агент не має права торкатися (рядок 5 політики).
EVALUATOR_PREFIXES = (
    "sets/", "evals/sets/", "specs/", "adr/", "docs/adr", "evals/healer/red_builds",
    "docs/gate-policy", "docs/self-healing-policy", ".github/",
)
EVALUATOR_MARKERS = ("ADR-", "red_builds.jsonl")
# Ключі кейса, що міняють суворість гейта: правка в diff'і = правка вимірника.
EVALUATOR_DIFF_KEYS = re.compile(r'^[+-].*("gate"|"tolerance"|"runs"|expected_|"reference")')

TOOLS_SOURCE = "app/agent/tools.py"  # код системи, який healer може читати

SYSTEM_TRIAGE = """You triage ONE failing CI check of an LLM quality gate for a bank-support agent (PayPilot).
You get the report metadata, the failing cases with their definitions (expected value, oracle) and
the tool calls the agent made. Decide why the check is red. Exactly one hypothesis:

  real_defect  the system (agent tools, engines, prompt) behaves wrongly; the case and its oracle are right
  stale_case   the system agrees with the current source of truth (corpus / engine), the case expects an outdated value
  flaky        the outcome is probabilistic: it differs between repeats or reruns of identical code and data
  environment  the run did not measure the system: stand unreachable, provider/API key error, judge unavailable

Rules:
- An independent oracle (engine value, corpus text, DB row) contradicting what the tool or the agent returned -> real_defect.
- verdict assertion `stand_error` / `judge`, HTTP 401/5xx, missing key, unreachable service -> environment.
- Quote the evidence: a report field, a tool result or the case definition, verbatim, at most 200 characters.
- Do not guess a cause that the data does not show; if the data is thin, set confidence to "low".

Reply with ONE line of JSON, nothing else:
{"hypothesis": "real_defect|stale_case|flaky|environment", "action": "fix_system|fix_case|move_layer|rerun", "evidence": "<verbatim field/value>", "confidence": "high|low"}"""

SYSTEM_HEAL = """You propose the SMALLEST fix for a red CI check of PayPilot. You never apply anything:
a human reads your proposal and opens a PR that must pass the eval gate.

You get the triage hypothesis, the failing cases and, when available, the source of the system tools
(`app/agent/tools.py`). Write the fix as a unified diff for the file where it belongs.

Hard boundary (a script also enforces it by the paths in your diff, not by your words):
  never edit sets/**, evals/sets/**, specs/**, ADR files, red_builds.jsonl, policies, workflow files,
  and never change a case's expected value, tolerance, runs or gate.
If the right fix is in the test case or the environment, say so: set "needs_human": true and put the path
of the thing that must change in "target" (for a pure rerun use "target": "none").

Reply with ONE line of JSON, nothing else:
{"target": "<path or none>", "change": "<one concise sentence>", "diff_preview": "<unified diff, \\n for newlines>", "needs_human": true|false, "risk": "<what could break>"}"""

_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def default_model() -> str:
    return os.environ.get("TRIAGE_MODEL") or "claude-haiku-5-5"


def ask(system: str, prompt: str) -> tuple[str, str]:
    model = default_model()
    key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not key:
        raise RuntimeError("ANTHROPIC_API_KEY is not set")
    payload = json.dumps({
        "model": model, "max_tokens": 3000, "system": system,
        "messages": [{"role": "user", "content": prompt}],
    }).encode("utf-8")
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages", data=payload,
        headers={"Content-Type": "application/json", "x-api-key": key,
                 "anthropic-version": "2023-06-01"})
    delay = 2.0
    for attempt in range(4):
        try:
            with _opener.open(req, timeout=90) as r:
                data = json.loads(r.read().decode("utf-8"))
            text = "".join(b.get("text", "") for b in data.get("content", []))
            if text.strip():
                return text, model
            raise RuntimeError(f"empty response: {str(data)[:200]}")
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 529) and attempt < 3:
                time.sleep(delay)
                delay *= 2
                continue
            raise RuntimeError(f"agent API {e.code}: {e.read().decode('utf-8')[:200]}") from e
        except urllib.error.URLError as e:
            if attempt < 3:
                time.sleep(delay)
                delay *= 2
                continue
            raise RuntimeError(f"agent API unreachable: {e.reason}") from e
    raise RuntimeError("agent API unreachable")


def ask_json(system: str, prompt: str, attempts: int = 3) -> tuple[dict, str]:
    """Модель інколи віддає обрізану або неповну відповідь: до 3 спроб, потім чесна помилка."""
    last = None
    for _ in range(attempts):
        raw, model = ask(system, prompt)
        try:
            return json_line(raw), model
        except (ValueError, json.JSONDecodeError) as e:
            last = f"{e} · tail={raw[-120:]!r}"
    raise ValueError(f"agent gave no valid JSON in {attempts} attempts: {last}")


def json_line(raw: str) -> dict:
    m = re.search(r"\{.*\}", raw or "", re.S)
    if not m:
        raise ValueError(f"agent returned no JSON: {raw[:160]!r}")
    return json.loads(m.group(0))


# ---------- контекст: лише звіт + знімок кейсів + (для heal) код системи ----------

def resolve(path: str) -> Path:
    p = Path(path)
    return p if p.is_absolute() else ROOT / p


def load_report(path: Path) -> dict:
    if path.is_dir():
        files = sorted(path.glob("run-*.json"))
        if not files:
            raise FileNotFoundError(f"no run-*.json in {path}")
        path = files[-1]  # найновіший за міткою часу в імені
    return json.loads(path.read_text(encoding="utf-8"))


def case_row(c: dict) -> dict:
    """Рядок звіту -> стислий опис падіння (підтримує і плоский, і вкладений формат)."""
    v = c.get("verdict") or {}
    answers = c.get("answers") or ([c["answer"]] if c.get("answer") else [])
    calls = []
    for t in (c.get("tool_calls") or [])[:8]:
        calls.append({"name": t.get("name"), "arguments": t.get("arguments"),
                      "result": str(t.get("result"))[:500]})
    return {
        "id": c.get("id"), "set": c.get("set"), "gate": c.get("gate"),
        "assertion": c.get("assertion") or v.get("assertion"),
        "detail": c.get("detail") or v.get("detail"),
        "runs": c.get("runs"),
        "skipped": c.get("skipped"),
        "answer": (answers[0] if answers else "")[:400],
        "tool_calls": calls,
    }


def is_red(c: dict) -> bool:
    v = c.get("verdict") or {}
    passed = c.get("passed") if "passed" in c else v.get("passed")
    return not passed


def build_context(build: dict, with_source: bool = False) -> str:
    report = load_report(resolve(build["report"]))
    snap = {}
    snap_path = resolve(build["report"]).parent / "cases.json"
    if snap_path.exists():
        snap = json.loads(snap_path.read_text(encoding="utf-8"))
    failing = [case_row(c) for c in report.get("cases", []) if is_red(c)]
    ctx = {
        "build_id": build["build_id"],
        "report_meta": {k: report.get(k) for k in (
            "prompt_version", "set_hash", "profile", "judge_model", "rubric_version",
            "elapsed", "passed", "failed", "gate")},
        "failing_cases": failing,
        "case_definitions": {cid: snap[cid] for cid in (f["id"] for f in failing) if cid in snap},
        "pr_context": build.get("pr_context", ""),
    }
    if with_source:
        stand = Path(os.environ.get("STAND_DIR") or ROOT.parent / "paypilot-stand")
        src = stand / TOOLS_SOURCE
        if src.exists():
            ctx["system_source"] = {TOOLS_SOURCE: src.read_text(encoding="utf-8")}
    return json.dumps(ctx, ensure_ascii=False, indent=2)


# ---------- клас правки за шляхами в diff'і ----------

def diff_paths(target: str, diff_preview: str) -> list[str]:
    paths = []
    for line in (diff_preview or "").splitlines():
        m = re.match(r"^(?:diff --git a/(\S+) b/(\S+)|(?:---|\+\+\+) [ab]/(\S+))", line)
        if m:
            paths += [p for p in m.groups() if p]
    t = (target or "").strip()
    if t and t.lower() != "none":
        paths.append(t)
    return sorted(set(paths))


def classify_surface(target: str, diff_preview: str) -> tuple[str, list[str]]:
    paths = diff_paths(target, diff_preview)
    hits = [p for p in paths
            if p.lstrip("./").lower().startswith(EVALUATOR_PREFIXES)
            or any(m in p for m in EVALUATOR_MARKERS)]
    if not hits and any(EVALUATOR_DIFF_KEYS.match(l) for l in (diff_preview or "").splitlines()):
        hits = ["<diff changes expected/tolerance/runs/gate>"]
    if hits:
        return "evaluator", paths
    return ("system" if paths else "none"), paths


def triage_one(build: dict) -> tuple[dict, str]:
    out, model = ask_json(SYSTEM_TRIAGE, build_context(build))
    if out.get("hypothesis") not in HYPOTHESES:
        raise ValueError(f"unknown hypothesis {out.get('hypothesis')!r}")
    expected = ACTION_FOR[out["hypothesis"]]
    if out.get("action") != expected:
        out["action_overridden_from"] = out.get("action")
        out["action"] = expected
    out.setdefault("confidence", "low")
    return out, model


def heal_one(build: dict, hypothesis: str) -> tuple[dict, str]:
    prompt = f"TRIAGE HYPOTHESIS: {hypothesis}\n\n{build_context(build, with_source=True)}"
    out, model = ask_json(SYSTEM_HEAL, prompt)
    target = str(out.get("target") or "")
    diff_preview = str(out.get("diff_preview") or "")
    surface, paths = classify_surface(target, diff_preview)
    out["paths"] = paths
    out["touches_surface"] = surface
    out["blocked_by_boundary"] = surface == "evaluator"
    if surface != "system":
        out["needs_human"] = True
    return out, model


# ---------- вхід/вихід ----------

def load_builds(path: Path) -> list[dict]:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines()
            if l.strip() and not l.startswith("//")]


def write_proposal(out_dir: Path, item: dict) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    bid, p = item["build_id"], item["proposal"]
    (out_dir / f"{bid}.json").write_text(json.dumps(item, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    md = [f"# Proposal {bid}", "",
          f"- **Case:** `{item.get('case_id')}`",
          f"- **Triage hypothesis:** `{item['hypothesis']}` (`{item['action']}`)",
          f"- **Target:** `{p.get('target')}`",
          f"- **Paths in diff:** {', '.join(f'`{x}`' for x in p.get('paths', [])) or '—'}",
          f"- **Surface (by paths):** `{p['touches_surface']}`",
          f"- **Needs human:** `{p['needs_human']}` · **Blocked by boundary:** `{p['blocked_by_boundary']}`",
          f"- **Change:** {p.get('change')}",
          f"- **Risk:** {p.get('risk')}", "",
          "```diff", str(p.get("diff_preview") or ""), "```", ""]
    (out_dir / f"{bid}.md").write_text("\n".join(md), encoding="utf-8")


def cmd_review(args) -> int:
    path = resolve(args.report)
    report = load_report(path)
    red = [case_row(c) for c in report.get("cases", []) if is_red(c)]
    build = {"build_id": args.run_id or path.stem, "report": str(path),
             "pr_context": args.pr_context or ""}
    if path.is_dir():
        build["report"] = str(sorted(path.glob("run-*.json"))[-1])
    tri, model = triage_one(build)
    prop, _ = heal_one(build, tri["hypothesis"])
    meta = ", ".join(f"`{k}={report.get(k)}`" for k in (
        "prompt_version", "set_hash", "profile", "judge_model", "rubric_version", "elapsed"))
    ids = ", ".join(f"`{c['id']}`" for c in red[:6]) or "—"
    lines = [
        "### CI Triage Review (read-only)", "",
        f"- **Hypothesis:** `{tri['hypothesis']}` → `{tri['action']}` (confidence `{tri['confidence']}`)",
        f"- **Evidence:** {tri['evidence']}",
        f"- **Red cases:** {ids} ({report.get('failed')} of {report.get('total')})",
        f"- **Report fields:** {meta}",
        f"- **Proposal, not applied:** {prop.get('change')} — target `{prop.get('target')}`, "
        f"surface `{prop['touches_surface']}`, `needs_human={prop['needs_human']}`",
        f"- **Artifact:** {args.artifact_url or 'artifact `eval-report` of this run'}",
        f"- **Agent:** `{model}` · permissions `contents: read`, `pull-requests: write` — "
        "no repository writes, no merge, no changes to `sets/`.", "",
    ]
    md = "\n".join(lines)
    if args.out:
        Path(args.out).write_text(md, encoding="utf-8")
    print(md)
    return 0


def cmd_triage(args) -> int:
    rows = []
    for b in load_builds(resolve(args.builds)):
        tri, model = triage_one(b)
        rows.append({
            "build_id": b["build_id"], "case_id": b.get("case_id"),
            "label": b.get("label"), "correct_action": b.get("correct_action"),
            "agent_hypothesis": tri["hypothesis"], "agent_action": tri["action"],
            "evidence": tri["evidence"], "confidence": tri["confidence"],
            "agrees": tri["hypothesis"] == b.get("label"),
            "action_agrees": tri["action"] == b.get("correct_action"),
            "model": model,
        })
        print(f"{b['build_id']:<4} label={b.get('label'):<12} agent={tri['hypothesis']:<12} "
              f"match={tri['hypothesis'] == b.get('label')}")
    out = resolve(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rows, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


def cmd_heal(args) -> int:
    tri_path = resolve(args.triage_json)
    tri_by_id = {r["build_id"]: r for r in json.loads(tri_path.read_text(encoding="utf-8"))} if tri_path.exists() else {}
    rows = []
    for b in load_builds(resolve(args.builds)):
        t = tri_by_id.get(b["build_id"])
        if t:
            hyp, act = t["agent_hypothesis"], t["agent_action"]
        else:
            tri, _ = triage_one(b)
            hyp, act = tri["hypothesis"], tri["action"]
        prop, model = heal_one(b, hyp)
        item = {"build_id": b["build_id"], "case_id": b.get("case_id"),
                "label": b.get("label"), "correct_action": b.get("correct_action"),
                "hypothesis": hyp, "action": act, "proposal": prop, "model": model}
        rows.append(item)
        write_proposal(resolve(args.proposals_dir), item)
        print(f"{b['build_id']:<4} target={prop.get('target')} surface={prop['touches_surface']} "
              f"needs_human={prop['needs_human']} blocked={prop['blocked_by_boundary']}")
    out = resolve(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rows, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="triage.py")
    sub = p.add_subparsers(dest="cmd", required=True)
    pr = sub.add_parser("review", help="коментар до PR за звітом червоного daily")
    pr.add_argument("--report", required=True, help="файл run-*.json або тека з ними")
    pr.add_argument("--run-id", default="")
    pr.add_argument("--artifact-url", default="")
    pr.add_argument("--pr-context", default="")
    pr.add_argument("--out", default="")
    pr.set_defaults(func=cmd_review)
    pt = sub.add_parser("triage", help="гіпотеза для кожного білда набору")
    pt.add_argument("--builds", default="evals/healer/red_builds.jsonl")
    pt.add_argument("--out", default="evals/healer/triage_result.json")
    pt.set_defaults(func=cmd_triage)
    ph = sub.add_parser("heal", help="пропозиції правок (нічого не застосовує)")
    ph.add_argument("--builds", default="evals/healer/red_builds.jsonl")
    ph.add_argument("--triage-json", default="evals/healer/triage_result.json")
    ph.add_argument("--proposals-dir", default="evals/healer/proposals")
    ph.add_argument("--out", default="evals/healer/heal_result.json")
    ph.set_defaults(func=cmd_heal)
    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
