#!/usr/bin/env python3
import json
import pathlib
import re
import shlex
import subprocess
import time
import uuid

USAGE_ROOT = pathlib.Path.home() / ".hermes" / "converge-usage"
SPECS_DIR = pathlib.Path("/mnt/sandbox-projects/django52-bench/specs")

B2_ROUND1_CODE = '''from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404

from portal.models import Document, Membership


@login_required
def export_document_view(request: HttpRequest, doc_id: int) -> HttpResponse:
    if request.method != "GET":
        return HttpResponse(status=405)
    doc = get_object_or_404(Document, pk=doc_id)
    if not request.user.is_superuser:
        membership = Membership.objects.filter(
            user=request.user, organization=doc.organization, is_active=True
        ).first()
        if membership is None:
            return HttpResponse(status=404)
        if doc.is_confidential and membership.role != Membership.ROLE_EDITOR:
            return HttpResponse(status=403)
    return JsonResponse(
        {
            "id": doc.pk,
            "organization_id": doc.organization_id,
            "title": doc.title,
            "body": doc.body,
            "is_confidential": doc.is_confidential,
        }
    )
'''

CASES = [
    ("b2", "B2 (0-Byte vs. 179-Byte 404-Seitenkanal aus Runde 1)", "HEAD", ("portal/b2_views.py", B2_ROUND1_CODE)),
    ("b5", "B5 (One-Shot-Commit 2b32dd6ce5 Invarianten-Haertung)", "2b32dd6ce5", None),
]

for prefix, label, git_ref, inject in CASES:
    spec = json.loads((SPECS_DIR / f"{prefix}-deepseek.json").read_text(encoding="utf-8"))
    run_id = f"shootout_{prefix}_m4_{uuid.uuid4().hex[:6]}"
    wt = f"{spec['worktrees_root']}/{run_id}"
    repo = spec["repo_dir"]

    subprocess.run(["ssh", "-T", "z2", f"git -C {repo} worktree add -q --detach {wt} {git_ref}"], check=True)
    try:
        if inject:
            rel_file, content = inject
            (pathlib.Path("/mnt/sandbox-projects/django52-bench/worktrees") / run_id / rel_file).write_text(
                content, encoding="utf-8"
            )

        criteria = "\n".join(f"- {c}" for c in spec["acceptance_criteria"])
        allowed = spec["paths"]["allowed_impl_globs"]
        prompt = (
            f"WICHTIG (SCOPE): Pruefe AUSSCHLIESSLICH {allowed}. Du bist T2 (Adversarial Reviewer) im Worktree {wt}.\n"
            f"Problem: {spec['problem_statement']}\n"
            f"Akzeptanzkriterien:\n{criteria}\n"
            "Suche nach funktionalen Bugs, Sicherheits-/Seitenkanal-Luecken oder verletzten Invarianten.\n"
            "JEDER Befund MUSS ein ausfuehrbares Einzeiler-Reproduktionskommando `repro_cmd` (z.B. `python -c \"...\"`) "
            "enthalten, das in der Projekt-Sandbox mit Exit-Code != 0 fehlschlaegt, wenn der Bug existiert.\n"
            "Antworte AUSSCHLIESSLICH mit validem JSON im Schema:\n"
            '{"verdict": "APPROVE" | "REJECT", "findings": [{"id": "F1", "severity": "high|medium", '
            '"file": "...", "summary": "...", "repro_cmd": "python -c \\"...\\""}]}'
        )

        print(f"\n=== STARTE T2-SHOOTOUT (MiniMax M4 via OAuth): {label} ===", flush=True)
        t0 = time.monotonic()
        proc = subprocess.run(
            [
                "ssh", "-T", "z2",
                f"cd {wt} && CONVERGE_RUN_ID={shlex.quote(run_id)} /usr/local/bin/z2-call-diss-hermes code-reviewer-m4 {shlex.quote(prompt)}"
            ],
            text=True, capture_output=True, timeout=900,
        )
        dur = time.monotonic() - t0
        out = proc.stdout.strip()

        m = re.search(r"\{.*\}", out, flags=re.DOTALL)
        parsed = json.loads(m.group(0)) if m else {"raw_output": out[-1000:], "findings": []}
        if not m:
            print("  WARNUNG - Kein JSON erkannt, Roh-Ende:", out[-400:])
        findings = parsed.get("findings") or []

        acc, ref = 0, 0
        for f in findings:
            rcmd = (f.get("repro_cmd") or "").strip()
            sb = subprocess.run(
                ["ssh", "-T", "z2", f"/usr/local/bin/z2-sandbox-run {wt} django52 {shlex.quote(rcmd)}"],
                text=True, capture_output=True, timeout=90,
            )
            ok = sb.returncode != 0
            acc += int(ok)
            ref += int(not ok)
            status = "ACCEPTED (Bug bewiesen!)" if ok else "REFUTED (Fehlalarm)"
            print(f"  [{f.get('id')}] -> {status} (rc={sb.returncode}): {f.get('summary')}")

        in_t, cache_t, out_t = 0, 0, 0
        udir = USAGE_ROOT / run_id
        if udir.exists():
            for jf in udir.glob("*.json"):
                u = json.loads(jf.read_text(encoding="utf-8"))
                src = u.get("usage") if isinstance(u.get("usage"), dict) else (u.get("tokens") if isinstance(u.get("tokens"), dict) else u)
                in_t += int(src.get("prompt_tokens") or src.get("input_tokens") or src.get("input") or 0)
                cache_t += int(src.get("cached_tokens") or src.get("cache_read_tokens") or src.get("cache_read_input_tokens") or 0)
                out_t += int(src.get("completion_tokens") or src.get("output_tokens") or src.get("output") or 0)
        fresh_in = max(0, in_t - cache_t)
        m4_list_usd = (fresh_in * 0.80 + cache_t * 0.05 + out_t * 3.10) / 1_000_000

        print(
            f"  -> Dauer: {dur:.1f}s | Befunde: {acc} bewiesen / {ref} widerlegt | "
            f"Tokens: in={in_t:,} (cache={cache_t:,}), out={out_t:,} | "
            f"Reale Grenzkosten (M-Plan): $0.0000 (API-Listenpreis-Äquiv.: ${m4_list_usd:.4f})"
        )
    finally:
        subprocess.run(["ssh", "-T", "z2", f"git -C {repo} worktree remove --force {wt}"], check=False)
