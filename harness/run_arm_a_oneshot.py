#!/usr/bin/env python3
import datetime
import json
import os
import pathlib
import subprocess
import time
import uuid

SPECS_DIR = pathlib.Path("/mnt/sandbox-projects/django52-bench/specs")
OUT_DIR = pathlib.Path.home() / "projekte" / "arm-a-oneshot-ledgers"
OUT_DIR.mkdir(parents=True, exist_ok=True)

ARMS = [
    ("deepseek", "code-implementierer"),
    ("qwen4", "code-implementierer-qwen4"),
]

for arm_name, profile in ARMS:
    for idx in range(1, 6):
        spec = json.loads((SPECS_DIR / f"b{idx}-{arm_name}.json").read_text(encoding="utf-8"))
        ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        run_id = f"{ts}_oneshot-b{idx}-{arm_name}_{uuid.uuid4().hex[:6]}"
        repo_dir = spec["repo_dir"]
        wt = f"{spec['worktrees_root']}/{run_id}"
        base_commit = spec["base_commit"]
        allowed = spec["paths"]["allowed_impl_globs"]

        print(f"=== [{run_id}] STARTE ARM-A ONE-SHOT ({profile}) ===", flush=True)
        subprocess.run(
            ["ssh", "-T", "z2", f"git -C {repo_dir} worktree add -q -b oneshot/{run_id} {wt} {base_commit}"],
            check=True,
        )

        criteria = "\n".join(f"- {c}" for c in spec["acceptance_criteria"])
        non_goals = "\n".join(f"- {n}" for n in spec["non_goals"])
        prompt = (
            f"Du loest Ticket b{idx} im One-Shot-Modus im Worktree {wt}.\n"
            f"Problem: {spec['problem_statement']}\n"
            f"Akzeptanzkriterien:\n{criteria}\n"
            f"Nicht-Ziele:\n{non_goals}\n"
            f"Erlaubte Edit-Pfade: {allowed}\n"
            f"HARTE REGEL: Editiere AUSSCHLIESSLICH {allowed}. Ruehre keine anderen Dateien oder Tests an.\n"
        )

        t0 = time.monotonic()
        agent = subprocess.run(
            ["ssh", "-T", "z2", f"cd {wt} && /usr/local/bin/z2-call-diss-hermes {profile} {json.dumps(prompt)}"],
            env={**os.environ, "CONVERGE_RUN_ID": run_id},
            text=True,
            capture_output=True,
            timeout=900,
        )
        # In z2-call-diss-hermes CONVERGE_RUN_ID durchreichen via remote env
        dur = round(time.monotonic() - t0, 3)

        # D1-Check (ohne T0.5-Tests und ohne T2-Reviewer!) + Commit fuer spaeteren Root-Holdout-Check
        d1 = subprocess.run(
            ["ssh", "-T", "z2", f"/usr/local/bin/z2-sandbox-run {wt} {spec['venv_name']} {json.dumps(spec['commands']['d1_cmd'])}"],
            text=True,
            capture_output=True,
        )

        commit_cmd = (
            f"git -C {wt} add -- {' '.join(allowed)} && "
            f"(git -C {wt} diff --cached --quiet || git -C {wt} commit -q -m 'oneshot {run_id}') && "
            f"git -C {wt} rev-parse HEAD"
        )
        commit_sha = subprocess.check_output(["ssh", "-T", "z2", commit_cmd], text=True).strip()

        rec = {
            "run_id": run_id,
            "ticket_id": f"b{idx}-oneshot-{arm_name}",
            "ticket_prefix": f"b{idx}",
            "arm": f"oneshot-{arm_name}",
            "profile": profile,
            "base_commit": base_commit,
            "commit_sha": commit_sha,
            "changed": commit_sha != base_commit,
            "agent_rc": agent.returncode,
            "duration_s": dur,
            "d1_passed": d1.returncode == 0,
            "d1_rc": d1.returncode,
        }
        (OUT_DIR / f"{run_id}.json").write_text(json.dumps(rec, indent=2) + "\n", encoding="utf-8")
        print(f"    -> fertig in {dur}s | changed={rec['changed']} | d1_passed={rec['d1_passed']} | sha={commit_sha[:10]}", flush=True)
