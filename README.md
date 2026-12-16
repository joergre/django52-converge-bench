# Multi-Family Adversarial Code Convergence on Django 5.2 — Replication Package

Public replication package for the article **"Multi-Family Adversarial Code Convergence on Django 5.2"**
(reuter.sc). It contains the benchmark repository, the frozen task specifications, the hidden holdout
tests, the deterministic harness, and the raw run artifacts (patches, ledgers, holdout results, token
usage) behind every number reported in the article.

All figures quoted below are taken verbatim from [`results_summary.csv`](results_summary.csv).
Nothing in this package is a projection: every row is a recorded run.

---

## English

### 1. What this is

A deterministic **convergence pipeline** for software-engineering tasks. A task is a bug ticket against a
small Django 5.2 project. The pipeline drives cross-family LLM agents through a red-gate TDD loop until
an adversarial, family-foreign reviewer can no longer produce a *sandbox-reproducible* counterexample.
The output of a successful run is a Git tree bound to a root-owned receipt, plus a patch that a reader can
re-apply and re-test locally.

The central claim under test: **a reviewer from a different model family than the implementer, forced to
prove every finding with an executable reproduction command, converges faster and more reliably than a
single-shot or same-family setup.**

### 2. Repository layout

```
results_summary.csv     One row per run: arm, status, holdout result, rounds, T2 findings, tokens, cost.
benchmark-repo/         The Django 5.2 benchmark project at the frozen base commit.
  BASE_COMMIT.txt         Base commit SHA (62bca1c1f4fb60230299223f1bc159692f7c15d4).
  bench_project/          Django settings + URL config.
  portal/                 Application code; b1..b5 each carry one seeded bug.
  tests/                  Baseline smoke test only (the real tests are generated per run).
specs/                  Frozen, SHA-256-bound task specs (one JSON per arm/ticket), incl. b2-foureyes.
holdouts/               Hidden acceptance tests (test_holdout_b1..b5.py) — never shown to the agents.
runs/
  patches/                Verified unified diffs (one per successful run), apply against benchmark-repo/.
  ledgers/                Full per-run ledgers: red-gate, rounds, D1 output, T2 findings + dispositions.
  holdout-results/        Holdout evaluation result per run.
  arm-a-oneshot/          Arm-A one-shot control artifacts (patches, ledgers, holdout results).
  usage/                  Per-agent token/cost usage JSON (one folder per run).
harness/                The runner and its helpers (see §4).
SHA256SUMS              SHA-256 of every tracked file in this package.
```

### 3. The benchmark

Five tickets (`b1`–`b5`), each a single seeded defect in one module of `benchmark-repo/portal/`:

| Ticket | Module | Defect class |
|---|---|---|
| b1 | `portal/b1_stats.py` | Cartesian-product aggregation (M2M×FK join), cancelled rows counted, N+1 query |
| b2 | `portal/b2_views.py` | IDOR / missing tenant + role authorization (404-vs-403 side channel) |
| b3 | `portal/b3_booking.py` | Non-atomic booking, non-idempotent re-booking, seats drift on hook failure |
| b4 | `portal/b4_reporting.py` | UTC vs Europe/Berlin day boundary across DST, missing status filter |
| b5 | `portal/b5_forms.py` | Partial update skips cross-field invariants, non-atomic failure |

Each ticket has a matching hidden holdout test in `holdouts/` that the agents never see. The holdout is
the final acceptance gate: a run "passes" only if its committed tree also passes the holdout.

### 4. Pipeline architecture

Implemented in [`harness/code-converge`](harness/code-converge). Stages:

- **T0.5 — Red-Gate test author** (`code-testautor`, model **Kimi K3.1 Pro**): writes regression tests
  that MUST fail (pytest exit code 1) on the untouched base commit. Only files matching `new_test_glob`
  may be created (`enforce_test_author_locks`).
- **T1 — Implementer** (`code-implementierer`, one of three families): edits only `allowed_impl_globs`
  in an isolated git worktree; the frozen tests are SHA-256-checked byte-for-byte (`enforce_impl_locks`).
- **D1 — Deterministic sandbox check**: `ruff check . && python manage.py check &&
  python manage.py makemigrations --check --dry-run && pytest -q`, executed in a network-less
  `bwrap` sandbox ([`harness/z2-sandbox-run`](harness/z2-sandbox-run)) with a read-only system and a
  throw-away copy of the worktree.
- **T2 — Cross-family adversarial reviewer** (`code-reviewer`, model **Gemini 4 Carbon**): receives the
  diff and must return JSON findings, each carrying an executable `repro_cmd`. The runner executes every
  `repro_cmd` in the sandbox; **a finding counts only if the command exits non-zero** (i.e. the bug is
  proven). Findings without a failing repro are auto-dispositioned `refuted_by_sandbox`; out-of-scope
  paths are `out_of_scope_path`.
- **Convergence**: the loop stops when a round yields **zero reproducible findings**. The verified tree is
  then committed and bound to a root-owned receipt keyed by `tree_sha`.

Three implementer families were run against the same specs:

| Family | Model | Runtime |
|---|---|---|
| deepseek | `deepseek/deepseek-v4.1-flash` | OpenRouter |
| grok | `grok-4.7` | xAI |
| qwen4 | `Qwen4-35B-A3B-UD-Q4_K_XL` (GGUF) | **local**, AMD Ryzen AI Max+ PRO 395 |

### 5. Experiment arms and exact results

#### 5.1 Three-family pipeline (T0.5 Kimi K3.1 Pro → T1 {DeepSeek V4.1 Flash / Grok 4.7 / local Qwen4-35B-A3B Q4_K_XL} → D1 bwrap sandbox → T2 Gemini 4 Carbon)

34 recorded pipeline runs. A run is `VERIFIED` when convergence was reached and the tree receipt was
written; `FAILED` means no convergence within `max_rounds` (3). `holdout` is the hidden acceptance gate.

| Arm | n | VERIFIED | FAILED | holdout PASS | rounds | agent-time (s) | LLM calls | input tok | cached tok | output tok | logged API $ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| deepseek | 11 | 9 | 2 | 9 | 20 | 7921.5 | 48 | 6,196,672 | 4,957,016 | 699,517 | 6.1272 |
| grok | 11 | 7 | 4 | 7 | 16 | 8733.7 | 39 | 41,233,534 | 39,302,301 | 759,341 | 4.3642 |
| qwen4 | 7 | 4 | 3 | 4 | 12 | 4795.2 | 24 | 2,304,698 | 1,883,003 | 297,454 | 2.2579 |

Per-run detail (exact values as in `results_summary.csv`):

| run_id | ticket | arm | status | holdout | rounds | t2_acc | t2_ref | dur (s) | calls | in | cached | out | $ |
|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 20261215T234313Z_b1-deepseek_b65dfa | b1-deepseek | deepseek | VERIFIED | True | 2 | 0 | 0 | 207.76 | 4 | 190856 | 149752 | 18144 | 0.142527 |
| 20261215T234643Z_b1-grok_d81b38 | b1-grok | grok | VERIFIED | True | 1 | 0 | 0 | 571.28 | 3 | 415542 | 345797 | 26521 | 0.205855 |
| 20261215T234742Z_b1-deepseek_91c83f | b1-deepseek | deepseek | FAILED | False | 2 | 1 | 0 | 385.82 | 4 | 1773914 | 1491233 | 84749 | 0.397036 |
| 20261215T234825Z_b1-deepseek_760ca4 | b1-deepseek | deepseek | VERIFIED | True | 1 | 0 | 0 | 308.15 | 3 | 158642 | 114565 | 18684 | 0.178158 |
| 20261215T235334Z_b1-grok_a32b2c | b1-grok | grok | VERIFIED | True | 1 | 0 | 0 | 615.98 | 3 | 360140 | 309206 | 29842 | 0.180484 |
| 20261216T000352Z_b2-deepseek_c53c34 | b2-deepseek | deepseek | VERIFIED | True | 2 | 1 | 0 | 1305.69 | 5 | 513757 | 415190 | 57670 | 0.5808 |
| 20261216T000911Z_b1-grok_b5dc53 | b1-grok | grok | VERIFIED | True | 1 | 0 | 0 | 1117.37 | 3 | 2867242 | 2609624 | 39567 | 0.161076 |
| 20261216T002540Z_b2-grok_c8f8cf | b2-grok | grok | VERIFIED | True | 2 | 1 | 0 | 938.4 | 5 | 946219 | 801575 | 75376 | 0.652038 |
| 20261216T002750Z_b2-deepseek_80cb7b | b2-deepseek | deepseek | VERIFIED | True | 3 | 2 | 0 | 1559.94 | 7 | 1631501 | 1383031 | 154530 | 1.355653 |
| 20261216T004122Z_b3-deepseek_a2fcc8 | b3-deepseek | deepseek | VERIFIED | True | 1 | 0 | 0 | 469.56 | 3 | 232245 | 171171 | 29335 | 0.271653 |
| 20261216T004913Z_b3-grok_9f8e2c | b3-grok | grok | VERIFIED | True | 1 | 0 | 0 | 531.27 | 3 | 315205 | 241088 | 35796 | 0.255143 |
| 20261216T005356Z_b2-grok_9ff0ad | b2-grok | grok | FAILED | False | 2 | 1 | 0 | 489.28 | 4 | 7952370 | 7701539 | 91724 | 0.435978 |
| 20261216T005806Z_b4-deepseek_86553c | b4-deepseek | deepseek | VERIFIED | True | 1 | 0 | 0 | 354.41 | 3 | 139586 | 93247 | 25250 | 0.208754 |
| 20261216T010402Z_b4-grok_f0e295 | b4-grok | grok | VERIFIED | True | 1 | 0 | 0 | 527.71 | 3 | 725229 | 658273 | 33460 | 0.254872 |
| 20261216T011251Z_b5-deepseek_33c4d8 | b5-deepseek | deepseek | FAILED | False | 3 | 7 | 0 | 1136.36 | 6 | 629003 | 468771 | 116496 | 1.193824 |
| 20261216T011710Z_b3-deepseek_80a1dc | b3-deepseek | deepseek | VERIFIED | True | 1 | 0 | 0 | 372.14 | 3 | 155472 | 113235 | 26926 | 0.203994 |
| 20261216T012324Z_b3-grok_ffa6d5 | b3-grok | grok | VERIFIED | True | 1 | 0 | 0 | 683.11 | 3 | 1305584 | 1206087 | 32629 | 0.197704 |
| 20261216T013152Z_b5-grok_183476 | b5-grok | grok | FAILED | False | 2 | 5 | 0 | 977.85 | 4 | 5982994 | 5687199 | 134012 | 0.821384 |
| 20261216T013449Z_b4-deepseek_8e99a4 | b4-deepseek | deepseek | VERIFIED | True | 1 | 0 | 0 | 355.18 | 3 | 242163 | 184429 | 31504 | 0.308575 |
| 20261216T014046Z_b4-grok_ea1e33 | b4-grok | grok | FAILED | False | 1 | 0 | 0 | 104.91 | 2 | 4137548 | 4008219 | 23357 | 0.0 |
| 20261216T015731Z_b5-deepseek_097494 | b5-deepseek | deepseek | VERIFIED | True | 3 | 6 | 0 | 1466.48 | 7 | 529533 | 372392 | 136229 | 1.286235 |
| 20261216T022203Z_b5-grok_3d340c | b5-grok | grok | FAILED | False | 3 | 6 | 0 | 2176.52 | 6 | 16225461 | 15733694 | 237057 | 1.199696 |
| 20261216T091626Z_b1-qwen4_f8893d | b1-qwen4 | qwen4 | VERIFIED | True | 1 | 0 | 0 | 439.55 | 3 | 276242 | 222571 | 22096 | 0.181241 |
| 20261216T092348Z_b2-qwen4_f40e12 | b2-qwen4 | qwen4 | VERIFIED | True | 2 | 1 | 0 | 889.46 | 5 | 534793 | 429657 | 65024 | 0.615681 |
| 20261216T093840Z_b3-qwen4_733cc4 | b3-qwen4 | qwen4 | VERIFIED | True | 1 | 0 | 0 | 631.03 | 3 | 306618 | 244611 | 32839 | 0.260669 |
| 20261216T094913Z_b4-qwen4_dcb491 | b4-qwen4 | qwen4 | VERIFIED | True | 1 | 0 | 0 | 443.75 | 3 | 159967 | 126610 | 28304 | 0.200828 |
| 20261216T095638Z_b5-qwen4_f2e4cc | b5-qwen4 | qwen4 | FAILED | False | 3 | 5 | 0 | 1473.3 | 6 | 701105 | 592293 | 108118 | 0.999441 |
| 20261216T104047Z_b5-qwen4_8c4ea0 | b5-qwen4 | qwen4 | FAILED | False | 3 | 0 | 0 | 752.95 | 3 | 284248 | 238620 | 34805 | 0.0 |
| 20261216T111409Z_b5-qwen4_59d1f6 | b5-qwen4 | qwen4 | FAILED | False | 1 | 0 | 0 | 165.2 | 1 | 41725 | 28641 | 6268 | 0.0 |

Notes on the numbers:

- `t2_acc` / `t2_ref` are the counts of T2 findings the sandbox **accepted** (repro exited non-zero →
  bug proven) vs. **refuted** (repro passed → false alarm). No run in this arm produced an
  `out_of_scope_path` finding (`t2_out_of_scope = 0` throughout).
- `grok` burns far more input tokens (41.2M vs. 6.2M for deepseek) at comparable cost, because its
  prompts are dominated by cache reads; the `logged_api_usd` column reflects the provider's logged rate.
- `qwen4` runs **locally** on an AMD Ryzen AI Max+ PRO 395; its `logged_api_usd` is the API list-price
  equivalent recorded by the harness, not an amount actually billed.

#### 5.2 T2 reviewer ablation with MiniMax M4

To isolate the reviewer, the T2 stage was swapped from Gemini 4 Carbon to **MiniMax M4**
(`code-reviewer-m4`, provider `minimax-oauth`) while T0.5/T1/D1 stayed identical. Specs: `specs/b1..b5-m4rev.json`.

| Arm | n | VERIFIED | FAILED | holdout PASS | rounds | agent-time (s) | LLM calls | input tok | cached tok | output tok | logged API $ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| m4rev | 5 | 3 | 2 | 3 | 9 | 3388.0 | 23 | 3,063,895 | 2,674,476 | 311,220 | 0.0315 |

| run_id | ticket | status | holdout | rounds | t2_acc | dur (s) | calls | in | cached | out | $ |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 20261216T204110Z_b1-m4rev_c5c6b7 | b1-m4rev | VERIFIED | True | 1 | 0 | 619.89 | 3 | 743998 | 700006 | 20874 | 0.003007 |
| 20261216T205131Z_b2-m4rev_8c94ac | b2-m4rev | VERIFIED | True | 2 | 1 | 627.41 | 5 | 342629 | 288682 | 39270 | 0.005771 |
| 20261216T210202Z_b3-m4rev_ac1a50 | b3-m4rev | FAILED | False | 3 | 3 | 1365.08 | 7 | 524147 | 437064 | 95053 | 0.010111 |
| 20261216T212452Z_b4-m4rev_fc1da4 | b4-m4rev | VERIFIED | True | 1 | 0 | 331.99 | 3 | 148432 | 116626 | 21991 | 0.002105 |
| 20261216T213025Z_b5-m4rev_6e4547 | b5-m4rev | FAILED | False | 2 | 3 | 443.63 | 5 | 1304689 | 1132098 | 134032 | 0.010464 |

**B3 over-falsification without explicit preconditions.** The `b3-m4rev` run (`..._ac1a50`) is the
instructive failure: MiniMax M4 accepted **3 findings** that the sandbox confirmed as real, yet the run
never converged within 3 rounds. The ledger (`runs/ledgers/20261216T210202Z_b3-m4rev_ac1a50.json`,
`status = FAILED`, `error = "Keine Konvergenz nach 3 Runden erreicht."`) shows the accepted findings were
*invariant-hardening* complaints about the booking path — e.g. that reactivation overwrites
`existing.created_at`, that `seats_taken` is only incremented incrementally and never reconciled against
the true count of `confirmed` enrollments, and that the drift-repair writes `seats_taken` inside the same
atomic transaction as the booking. Each was reproducible in the sandbox, so the runner could not refute
them, but none is required by the frozen acceptance criteria. This is the **over-falsification** mode:
a reviewer that keeps asserting defensible-but-unspecified invariants (without the spec's explicit
preconditions bounding the contract) drives the loop past `max_rounds`. Gemini 4 Carbon did not exhibit
this on the same ticket; the same ticket under the Gemini reviewer converged (`b3-deepseek`,
`b3-grok`, `b3-qwen4` all VERIFIED).

#### 5.3 T0.6 four-eyes TDD stage (cross-family test review before freezing the tests)

`harness/code-converge` implements an optional **T0.6** stage (`run_t06_test_review`): after the red-gate
tests are written but **before they are frozen** (before their SHA-256 is captured), a family-foreign
reviewer inspects the new test files READ-ONLY and returns
`{"verdict": "PASS"|"FAIL", "issues": [...]}`. On `FAIL`, T0.5 gets exactly one remediation pass
(`T0.5b`) and the red gate is re-checked. The stage is activated per spec by adding a `test_reviewer`
profile; the four-eyes spec is [`specs/b2-foureyes.json`](specs/b2-foureyes.json), which sets
`test_reviewer = code-reviewer-m4` (MiniMax M4) alongside the normal `reviewer`.

The numbered four-eyes run is `20261216T230128Z_b2-foureyes_03698f`, recorded as its own row in
`results_summary.csv` (arm `foureyes`), with the full ledger in
[`runs/ledgers/20261216T230128Z_b2-foureyes_03698f.json`](runs/ledgers/20261216T230128Z_b2-foureyes_03698f.json)
and its holdout result in `runs/holdout-results/`. Its T0.6 review returned **verdict `FAIL`** with
**3 issues** against the first-draft tests — two actionable gaps plus one explicit "no over-testing
found" confirmation:

1. **Core gap (404 vs 403).** Both negative tests
   (`test_user_without_membership_in_document_organization_gets_404`,
   `test_user_with_inactive_membership_gets_404`) created documents with `is_confidential=False`
   (the default), so the interaction *"no active membership × `is_confidential=True`"* was untested. An
   implementation that checks the confidentiality/editor rule **before** the membership rule would return
   `403` instead of `404` for a foreign or inactive user on a confidential document and would still pass
   the whole suite — precisely the side channel the ticket is about. Fix: parametrise both negative tests
   over `is_confidential ∈ {False, True}` and keep asserting `404`.
2. **Low-risk gap.** A user with **no `Membership` row at all** (as opposed to a foreign or inactive row)
   was untested. Fix: add `test_user_without_any_membership_gets_404`.
3. **No over-testing found.** The `405` test (POST/PUT/PATCH/DELETE/HEAD/OPTIONS issued by an authorised
   editor) and the exact-payload assertions match the spec and force no ordering between the method- and
   permission-checks.

Because the verdict was `FAIL`, the harness ran exactly one remediation pass (`T0.5b`, `code-testautor`)
and re-checked the red gate; findings 1 and 2 were applied. The run then converged: **round 1** produced
**0** sandbox-reproducible T2 findings, the tree was committed, and the hidden holdout for `b2` passed.

| run_id | ticket | arm | t0.6 verdict | t0.6 issues | status | holdout | rounds | t2_acc | t2_ref | dur (s) | calls | in | cached | out | $ |
|---|---|---:|---:|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 20261216T230128Z_b2-foureyes_03698f | b2-foureyes | foureyes | **FAIL** | 3 | VERIFIED | True | 1 | 0 | 0 | 403.07 | 5 | 191064 | 120514 | 26209 | 0.176564 |

Stage-level detail (exact, from the ledger):

| Stage | Profile (model) | Result | Duration (s) |
|---|---|---|---|
| T0.5 red-gate author | `code-testautor` (Kimi K3.1 Pro) | new test file `tests/test_b2_export_document_permissions.py` | 163.146 |
| red-gate sandbox | — | `pytest -q …` → exit code **1** (tests fail on base commit) | 0.622 |
| T0.6 four-eyes review | `code-reviewer-m4` (MiniMax M4) | verdict **FAIL**, 3 issues | 90.485 |
| T0.5b remediation | `code-testautor` (Kimi K3.1 Pro) | one pass; red gate re-checked | — |
| T1 implementer | `code-implementierer` (DeepSeek V4.1 Flash) | `portal/b2_views.py` | 23.424 |
| D1 sandbox | — | `ruff … && pytest -q` → exit code 0 | 1.021 |
| T2 reviewer | `code-reviewer` (Gemini 4 Carbon) | 0 reproducible findings | 126.016 |

Commit `5d3334f8560b377a27a084da7c60b1104f72674b`, tree `f39438cfe19abe7b9ff769992684acbe2286af9b`.

#### 5.4 Arm-A one-shot control group

The control: a single implementer call with **no** T0.5 tests, **no** D1/T2 loop — the agent is handed the
same problem statement and acceptance criteria and edits the allowed path once. `status = D1_PASS` means
the deterministic D1 check passed after that single edit; `holdout` is the hidden gate. Two families were
run as controls.

| Arm | n | D1_PASS | holdout PASS | agent-time (s) | LLM calls | input tok | cached tok | output tok | logged API $ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| oneshot-deepseek | 5 | 5 | 5 | 220.7 | 5 | 419,117 | 374,007 | 17,211 | 0.0172 |
| oneshot-qwen4 | 5 | 5 | 1 | 517.2 | 1 | 84,052 | 78,507 | 3,458 | 0.0 |

| run_id | ticket | arm | status | holdout | dur (s) | calls | in | cached | out | $ |
|---|---|---|---|---|---:|---:|---:|---:|---:|---:|
| 20261216T113156Z_oneshot-b1-deepseek_bd5068 | b1-oneshot-deepseek | oneshot-deepseek | D1_PASS | True | 34.48 | 1 | 47922 | 40704 | 2422 | 0.002256 |
| 20261216T113231Z_oneshot-b2-deepseek_2b26b5 | b2-oneshot-deepseek | oneshot-deepseek | D1_PASS | True | 42.46 | 1 | 116010 | 107008 | 3856 | 0.004227 |
| 20261216T113314Z_oneshot-b3-deepseek_088912 | b3-oneshot-deepseek | oneshot-deepseek | D1_PASS | True | 58.45 | 1 | 74550 | 67200 | 4063 | 0.003527 |
| 20261216T113413Z_oneshot-b4-deepseek_14595c | b4-oneshot-deepseek | oneshot-deepseek | D1_PASS | True | 38.32 | 1 | 61299 | 52398 | 2365 | 0.002523 |
| 20261216T113452Z_oneshot-b5-deepseek_02f745 | b5-oneshot-deepseek | oneshot-deepseek | D1_PASS | True | 47.01 | 1 | 119336 | 106697 | 4505 | 0.004715 |
| 20261216T113539Z_oneshot-b1-qwen4_941bd1 | b1-oneshot-qwen4 | oneshot-qwen4 | D1_PASS | False | 173.91 | 0 | 0 | 0 | 0 | 0.0 |
| 20261216T113834Z_oneshot-b2-qwen4_12bd9d | b2-oneshot-qwen4 | oneshot-qwen4 | D1_PASS | False | 11.07 | 0 | 0 | 0 | 0 | 0.0 |
| 20261216T113845Z_oneshot-b3-qwen4_032161 | b3-oneshot-qwen4 | oneshot-qwen4 | D1_PASS | False | 8.11 | 0 | 0 | 0 | 0 | 0.0 |
| 20261216T113854Z_oneshot-b4-qwen4_19f1e3 | b4-oneshot-qwen4 | oneshot-qwen4 | D1_PASS | False | 68.51 | 0 | 0 | 0 | 0 | 0.0 |
| 20261216T114003Z_oneshot-b5-qwen4_e4bb22 | b5-oneshot-qwen4 | oneshot-qwen4 | D1_PASS | True | 255.61 | 1 | 84052 | 78507 | 3458 | 0.0 |

The control is the point of the comparison: `oneshot-deepseek` passed the hidden holdout on **5/5**
tickets, while `oneshot-qwen4` passed only **1/5** (the four `llm_calls = 0` rows are runs where the local
model returned no usable edit, so the tree was unchanged and the holdout failed). The one-shot arm is
therefore a genuine baseline, not a straw man: for the strong family it is cheap and effective, and the
pipeline's value shows up in the *weak* family (local qwen4: 4/7 pipeline runs VERIFIED vs. 1/5 one-shot).

### 6. Verifying any patch locally

Everything below was executed and verified against this package. Requires Python ≥ 3.11, `git`, and a
Django 5.2 environment.

```bash
# 1. Create the environment
python -m venv .venv && . .venv/bin/activate
pip install "django>=5.2,<5.3" pytest pytest-django ruff

# 2. Materialize the benchmark repo (patches apply against this tree)
cp -r benchmark-repo work && cd work
git init -q && git add -A && git -c user.email=a@b.c -c user.name=x commit -qm base

# 3. Apply a verified patch, e.g. the b1-deepseek run
git apply ../runs/patches/20261215T234313Z_b1-deepseek_b65dfa.patch

# 4. Run the project's own checks (the D1 gate)
ruff check . && python manage.py check && python manage.py makemigrations --check --dry-run && pytest -q

# 5. Run the hidden holdout for that ticket (copy it into tests/ first)
cp ../holdouts/test_holdout_b1.py tests/
pytest -q tests/test_holdout_b1.py
```

Expected: step 4 reports `4 passed`; step 5 reports `1 passed`. On the **unpatched** base tree the same
holdout fails (`1 failed`), which is exactly the red-gate property the pipeline relies on. The patch list
is `runs/patches/*.patch`; the ticket prefix in the filename (`b1`…`b5`) tells you which holdout to use.
The Arm-A control patches live in `runs/arm-a-oneshot/patches/` and are verified the same way.

### 7. Integrity and provenance

- `SHA256SUMS` lists the SHA-256 of every tracked file in this package (excluding `SHA256SUMS` itself and
  `.git/`). Verify with `sha256sum -c SHA256SUMS`.
- Every run's ledger records `base_commit`, `spec_sha256`, `commit_sha`, `tree_sha`, the frozen tests'
  hashes, and each T2 finding's sandbox disposition. In the original environment the verified tree is
  additionally bound to a root-owned receipt under `/var/lib/code-converge/receipts/<tree_sha>.json`
  (see `harness/code-converge verify-tree`); that root store is not part of this public package, but the
  ledgers here carry the same `tree_sha` values.
- The benchmark base commit is `62bca1c1f4fb60230299223f1bc159692f7c15d4` (`benchmark-repo/BASE_COMMIT.txt`).

### 8. Citation

If you use this package, please cite the article *"Multi-Family Adversarial Code Convergence on Django
5.2"* (reuter.sc).

---

## Deutsch

### 1. Worum es geht

Ein deterministischer **Konvergenz-Pipeline**-Aufbau für Software-Engineering-Aufgaben. Eine Aufgabe ist
ein Bug-Ticket gegen ein kleines Django-5.2-Projekt. Die Pipeline treibt familienfremde LLM-Agenten durch
eine Red-Gate-TDD-Schleife, bis ein adversarischer, familienfremder Reviewer kein *in der Sandbox
reproduzierbares* Gegenbeispiel mehr liefern kann. Ergebnis eines erfolgreichen Laufs ist ein an ein
root-eigenes Receipt gebundener Git-Tree plus ein Patch, den Leser lokal erneut anwenden und testen können.

Die zentrale These: **Ein Reviewer aus einer anderen Modellfamilie als der Implementierer, der jeden
Befund durch ein ausführbares Reproduktionskommando beweisen muss, konvergiert schneller und
zuverlässiger als ein Single-Shot- oder gleichfamiliger Aufbau.**

### 2. Aufbau des Repositories

```
results_summary.csv     Eine Zeile pro Lauf: Arm, Status, Holdout-Ergebnis, Runden, T2-Befunde, Tokens, Kosten.
benchmark-repo/         Das Django-5.2-Benchmark-Projekt am eingefrorenen Basis-Commit.
  BASE_COMMIT.txt         Basis-Commit-SHA (62bca1c1f4fb60230299223f1bc159692f7c15d4).
  bench_project/          Django-Settings + URL-Konfiguration.
  portal/                 Anwendungscode; b1..b5 tragen je einen eingepflanzten Bug.
  tests/                  Nur ein Baseline-Smoke-Test (die echten Tests entstehen pro Lauf).
specs/                  Eingefrorene, SHA-256-gebundene Aufgabenspezifikationen (JSON je Arm/Ticket), inkl. b2-foureyes.
holdouts/               Versteckte Abnahmetests (test_holdout_b1..b5.py) — den Agenten nie gezeigt.
runs/
  patches/                Verifizierte Unified Diffs (einer pro erfolgreichem Lauf), anwendbar gegen benchmark-repo/.
  ledgers/                Vollstaendige Lauf-Ledger: Red-Gate, Runden, D1-Ausgabe, T2-Befunde + Dispositionen.
  holdout-results/        Holdout-Auswertung je Lauf.
  arm-a-oneshot/          Artefakte der Arm-A-One-Shot-Kontrollgruppe (Patches, Ledger, Holdout-Ergebnisse).
  usage/                  Token-/Kosten-Nutzung je Agent (ein Ordner pro Lauf).
harness/                Der Runner und seine Helfer (siehe §4).
SHA256SUMS              SHA-256 jeder getrackten Datei dieses Pakets.
```

### 3. Der Benchmark

Fuenf Tickets (`b1`–`b5`), je ein einzelner eingepflanzter Defekt in einem Modul von `benchmark-repo/portal/`:

| Ticket | Modul | Defektklasse |
|---|---|---|
| b1 | `portal/b1_stats.py` | Kartesisches Produkt bei der Aggregation (M2M×FK-Join), stornierte Zeilen mitgezaehlt, N+1-Query |
| b2 | `portal/b2_views.py` | IDOR / fehlende Mandanten- und Rollenautorisierung (404-vs-403-Seitenkanal) |
| b3 | `portal/b3_booking.py` | Nicht-atomare Buchung, nicht-idempotente Nachbuchung, seats-Drift bei Hook-Fehler |
| b4 | `portal/b4_reporting.py` | UTC vs. Europe/Berlin Tagesgrenze ueber DST, fehlender Statusfilter |
| b5 | `portal/b5_forms.py` | Teil-Update ueberspringt Cross-Field-Invarianten, nicht-atomarer Fehlerfall |

Zu jedem Ticket gehoert ein passender versteckter Holdout-Test in `holdouts/`, den die Agenten nie sehen.
Der Holdout ist das abschliessende Abnahmetor: Ein Lauf „besteht“ nur, wenn sein committeter Tree auch den
Holdout besteht.

### 4. Pipeline-Architektur

Implementiert in [`harness/code-converge`](harness/code-converge). Stufen:

- **T0.5 — Red-Gate-Testautor** (`code-testautor`, Modell **Kimi K3.1 Pro**): schreibt Regressionstests,
  die auf dem unveraenderten Basis-Commit zwingend fehlschlagen muessen (pytest Exit-Code 1). Es duerfen
  nur Dateien passend zu `new_test_glob` entstehen (`enforce_test_author_locks`).
- **T1 — Implementierer** (`code-implementierer`, eine von drei Familien): editiert ausschliesslich
  `allowed_impl_globs` in einem isolierten Git-Worktree; die eingefrorenen Tests werden byte-genau per
  SHA-256 geprueft (`enforce_impl_locks`).
- **D1 — Deterministische Sandbox-Pruefung**: `ruff check . && python manage.py check &&
  python manage.py makemigrations --check --dry-run && pytest -q`, ausgefuehrt in einer netzlosen
  `bwrap`-Sandbox ([`harness/z2-sandbox-run`](harness/z2-sandbox-run)) mit read-only System und einer
  Wegwerf-Kopie des Worktrees.
- **T2 — Familienfremder adversarischer Reviewer** (`code-reviewer`, Modell **Gemini 4 Carbon**): erhaelt
  den Diff und muss JSON-Befunde liefern, die je ein ausfuehrbares `repro_cmd` tragen. Der Runner fuehrt
  jedes `repro_cmd` in der Sandbox aus; **ein Befund zaehlt nur, wenn das Kommando mit Exit-Code != 0
  fehlschlaegt** (der Bug also bewiesen ist). Befunde ohne fehlschlagendes Repro werden automatisch als
  `refuted_by_sandbox` verworfen; Pfade ausserhalb des Scopes als `out_of_scope_path`.
- **Konvergenz**: Die Schleife stoppt, sobald eine Runde **null reproduzierbare Befunde** liefert. Der
  verifizierte Tree wird committet und an ein root-eigenes Receipt gebunden, das auf `tree_sha` schluesselt.

Drei Implementierer-Familien liefen gegen dieselben Spezifikationen:

| Familie | Modell | Laufzeit |
|---|---|---|
| deepseek | `deepseek/deepseek-v4.1-flash` | OpenRouter |
| grok | `grok-4.7` | xAI |
| qwen4 | `Qwen4-35B-A3B-UD-Q4_K_XL` (GGUF) | **lokal**, AMD Ryzen AI Max+ PRO 395 |

### 5. Versuchsarme und exakte Ergebnisse

#### 5.1 Drei-Familien-Pipeline (T0.5 Kimi K3.1 Pro → T1 {DeepSeek V4.1 Flash / Grok 4.7 / lokal Qwen4-35B-A3B Q4_K_XL} → D1 bwrap-Sandbox → T2 Gemini 4 Carbon)

34 erfasste Pipeline-Laeufe. Ein Lauf ist `VERIFIED`, wenn Konvergenz erreicht und das Tree-Receipt
geschrieben wurde; `FAILED` bedeutet keine Konvergenz innerhalb von `max_rounds` (3). `holdout` ist das
versteckte Abnahmetor.

| Arm | n | VERIFIED | FAILED | Holdout PASS | Runden | Agent-Zeit (s) | LLM-Calls | Input tok | Cache tok | Output tok | API-$ (geloggt) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| deepseek | 11 | 9 | 2 | 9 | 20 | 7921.5 | 48 | 6.196.672 | 4.957.016 | 699.517 | 6.1272 |
| grok | 11 | 7 | 4 | 7 | 16 | 8733.7 | 39 | 41.233.534 | 39.302.301 | 759.341 | 4.3642 |
| qwen4 | 7 | 4 | 3 | 4 | 12 | 4795.2 | 24 | 2.304.698 | 1.883.003 | 297.454 | 2.2579 |

Detail je Lauf (exakt wie in `results_summary.csv`):

| run_id | Ticket | Arm | Status | Holdout | Runden | t2_acc | t2_ref | Dauer (s) | Calls | in | cache | out | $ |
|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 20261215T234313Z_b1-deepseek_b65dfa | b1-deepseek | deepseek | VERIFIED | True | 2 | 0 | 0 | 207.76 | 4 | 190856 | 149752 | 18144 | 0.142527 |
| 20261215T234643Z_b1-grok_d81b38 | b1-grok | grok | VERIFIED | True | 1 | 0 | 0 | 571.28 | 3 | 415542 | 345797 | 26521 | 0.205855 |
| 20261215T234742Z_b1-deepseek_91c83f | b1-deepseek | deepseek | FAILED | False | 2 | 1 | 0 | 385.82 | 4 | 1773914 | 1491233 | 84749 | 0.397036 |
| 20261215T234825Z_b1-deepseek_760ca4 | b1-deepseek | deepseek | VERIFIED | True | 1 | 0 | 0 | 308.15 | 3 | 158642 | 114565 | 18684 | 0.178158 |
| 20261215T235334Z_b1-grok_a32b2c | b1-grok | grok | VERIFIED | True | 1 | 0 | 0 | 615.98 | 3 | 360140 | 309206 | 29842 | 0.180484 |
| 20261216T000352Z_b2-deepseek_c53c34 | b2-deepseek | deepseek | VERIFIED | True | 2 | 1 | 0 | 1305.69 | 5 | 513757 | 415190 | 57670 | 0.5808 |
| 20261216T000911Z_b1-grok_b5dc53 | b1-grok | grok | VERIFIED | True | 1 | 0 | 0 | 1117.37 | 3 | 2867242 | 2609624 | 39567 | 0.161076 |
| 20261216T002540Z_b2-grok_c8f8cf | b2-grok | grok | VERIFIED | True | 2 | 1 | 0 | 938.4 | 5 | 946219 | 801575 | 75376 | 0.652038 |
| 20261216T002750Z_b2-deepseek_80cb7b | b2-deepseek | deepseek | VERIFIED | True | 3 | 2 | 0 | 1559.94 | 7 | 1631501 | 1383031 | 154530 | 1.355653 |
| 20261216T004122Z_b3-deepseek_a2fcc8 | b3-deepseek | deepseek | VERIFIED | True | 1 | 0 | 0 | 469.56 | 3 | 232245 | 171171 | 29335 | 0.271653 |
| 20261216T004913Z_b3-grok_9f8e2c | b3-grok | grok | VERIFIED | True | 1 | 0 | 0 | 531.27 | 3 | 315205 | 241088 | 35796 | 0.255143 |
| 20261216T005356Z_b2-grok_9ff0ad | b2-grok | grok | FAILED | False | 2 | 1 | 0 | 489.28 | 4 | 7952370 | 7701539 | 91724 | 0.435978 |
| 20261216T005806Z_b4-deepseek_86553c | b4-deepseek | deepseek | VERIFIED | True | 1 | 0 | 0 | 354.41 | 3 | 139586 | 93247 | 25250 | 0.208754 |
| 20261216T010402Z_b4-grok_f0e295 | b4-grok | grok | VERIFIED | True | 1 | 0 | 0 | 527.71 | 3 | 725229 | 658273 | 33460 | 0.254872 |
| 20261216T011251Z_b5-deepseek_33c4d8 | b5-deepseek | deepseek | FAILED | False | 3 | 7 | 0 | 1136.36 | 6 | 629003 | 468771 | 116496 | 1.193824 |
| 20261216T011710Z_b3-deepseek_80a1dc | b3-deepseek | deepseek | VERIFIED | True | 1 | 0 | 0 | 372.14 | 3 | 155472 | 113235 | 26926 | 0.203994 |
| 20261216T012324Z_b3-grok_ffa6d5 | b3-grok | grok | VERIFIED | True | 1 | 0 | 0 | 683.11 | 3 | 1305584 | 1206087 | 32629 | 0.197704 |
| 20261216T013152Z_b5-grok_183476 | b5-grok | grok | FAILED | False | 2 | 5 | 0 | 977.85 | 4 | 5982994 | 5687199 | 134012 | 0.821384 |
| 20261216T013449Z_b4-deepseek_8e99a4 | b4-deepseek | deepseek | VERIFIED | True | 1 | 0 | 0 | 355.18 | 3 | 242163 | 184429 | 31504 | 0.308575 |
| 20261216T014046Z_b4-grok_ea1e33 | b4-grok | grok | FAILED | False | 1 | 0 | 0 | 104.91 | 2 | 4137548 | 4008219 | 23357 | 0.0 |
| 20261216T015731Z_b5-deepseek_097494 | b5-deepseek | deepseek | VERIFIED | True | 3 | 6 | 0 | 1466.48 | 7 | 529533 | 372392 | 136229 | 1.286235 |
| 20261216T022203Z_b5-grok_3d340c | b5-grok | grok | FAILED | False | 3 | 6 | 0 | 2176.52 | 6 | 16225461 | 15733694 | 237057 | 1.199696 |
| 20261216T091626Z_b1-qwen4_f8893d | b1-qwen4 | qwen4 | VERIFIED | True | 1 | 0 | 0 | 439.55 | 3 | 276242 | 222571 | 22096 | 0.181241 |
| 20261216T092348Z_b2-qwen4_f40e12 | b2-qwen4 | qwen4 | VERIFIED | True | 2 | 1 | 0 | 889.46 | 5 | 534793 | 429657 | 65024 | 0.615681 |
| 20261216T093840Z_b3-qwen4_733cc4 | b3-qwen4 | qwen4 | VERIFIED | True | 1 | 0 | 0 | 631.03 | 3 | 306618 | 244611 | 32839 | 0.260669 |
| 20261216T094913Z_b4-qwen4_dcb491 | b4-qwen4 | qwen4 | VERIFIED | True | 1 | 0 | 0 | 443.75 | 3 | 159967 | 126610 | 28304 | 0.200828 |
| 20261216T095638Z_b5-qwen4_f2e4cc | b5-qwen4 | qwen4 | FAILED | False | 3 | 5 | 0 | 1473.3 | 6 | 701105 | 592293 | 108118 | 0.999441 |
| 20261216T104047Z_b5-qwen4_8c4ea0 | b5-qwen4 | qwen4 | FAILED | False | 3 | 0 | 0 | 752.95 | 3 | 284248 | 238620 | 34805 | 0.0 |
| 20261216T111409Z_b5-qwen4_59d1f6 | b5-qwen4 | qwen4 | FAILED | False | 1 | 0 | 0 | 165.2 | 1 | 41725 | 28641 | 6268 | 0.0 |

Hinweise zu den Zahlen:

- `t2_acc` / `t2_ref` sind die Anzahl der T2-Befunde, die die Sandbox **akzeptiert** (Repro endet mit
  Exit-Code != 0 → Bug bewiesen) bzw. **widerlegt** hat (Repro laeuft durch → Fehlalarm). Kein Lauf
  dieses Arms erzeugte einen `out_of_scope_path`-Befund (`t2_out_of_scope = 0` durchgaengig).
- `grok` verbraucht deutlich mehr Input-Tokens (41,2 Mio. vs. 6,2 Mio. bei deepseek) bei vergleichbaren
  Kosten, weil seine Prompts von Cache-Reads dominiert werden; die Spalte `logged_api_usd` spiegelt den
  vom Provider geloggten Satz.
- `qwen4` laeuft **lokal** auf einem AMD Ryzen AI Max+ PRO 395; die `logged_api_usd`-Werte sind der vom
  Harness erfasste API-Listenpreis-Aequivalent, kein tatsaechlich abgerechneter Betrag.

#### 5.2 T2-Reviewer-Ablation mit MiniMax M4

Um den Reviewer zu isolieren, wurde die T2-Stufe von Gemini 4 Carbon auf **MiniMax M4**
(`code-reviewer-m4`, Provider `minimax-oauth`) getauscht, waehrend T0.5/T1/D1 identisch blieben.
Specs: `specs/b1..b5-m4rev.json`.

| Arm | n | VERIFIED | FAILED | Holdout PASS | Runden | Agent-Zeit (s) | LLM-Calls | Input tok | Cache tok | Output tok | API-$ (geloggt) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| m4rev | 5 | 3 | 2 | 3 | 9 | 3388.0 | 23 | 3.063.895 | 2.674.476 | 311.220 | 0.0315 |

| run_id | Ticket | Status | Holdout | Runden | t2_acc | Dauer (s) | Calls | in | cache | out | $ |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 20261216T204110Z_b1-m4rev_c5c6b7 | b1-m4rev | VERIFIED | True | 1 | 0 | 619.89 | 3 | 743998 | 700006 | 20874 | 0.003007 |
| 20261216T205131Z_b2-m4rev_8c94ac | b2-m4rev | VERIFIED | True | 2 | 1 | 627.41 | 5 | 342629 | 288682 | 39270 | 0.005771 |
| 20261216T210202Z_b3-m4rev_ac1a50 | b3-m4rev | FAILED | False | 3 | 3 | 1365.08 | 7 | 524147 | 437064 | 95053 | 0.010111 |
| 20261216T212452Z_b4-m4rev_fc1da4 | b4-m4rev | VERIFIED | True | 1 | 0 | 331.99 | 3 | 148432 | 116626 | 21991 | 0.002105 |
| 20261216T213025Z_b5-m4rev_6e4547 | b5-m4rev | FAILED | False | 2 | 3 | 443.63 | 5 | 1304689 | 1132098 | 134032 | 0.010464 |

**B3 Over-Falsification ohne explizite Preconditions.** Der Lauf `b3-m4rev` (`..._ac1a50`) ist der
lehrreiche Fehlfall: MiniMax M4 akzeptierte **3 Befunde**, die die Sandbox als real bestaetigte, dennoch
konvergierte der Lauf nicht innerhalb von 3 Runden. Das Ledger
(`runs/ledgers/20261216T210202Z_b3-m4rev_ac1a50.json`, `status = FAILED`,
`error = "Keine Konvergenz nach 3 Runden erreicht."`) zeigt, dass die akzeptierten Befunde
*Invarianten-Haertungs*-Beschwerden ueber den Buchungspfad waren — etwa dass die Reaktivierung
`existing.created_at` ueberschreibt, dass `seats_taken` nur inkrementell fortgeschrieben und nie gegen die
tatsaechliche Anzahl `confirmed`-Enrollments abgeglichen wird, und dass der Drift-Repair `seats_taken`
innerhalb derselben atomaren Transaktion wie die Buchung schreibt. Jeder war in der Sandbox reproduzierbar,
der Runner konnte sie also nicht widerlegen — aber keiner wird von den eingefrorenen Akzeptanzkriterien
gefordert. Das ist der **Over-Falsification**-Modus: Ein Reviewer, der immer weiter
verteidigungsfaehige-aber-nicht-spezifizierte Invarianten behauptet (ohne die im Spec explizit gesetzten
Preconditions, die den Vertrag begrenzen), treibt die Schleife ueber `max_rounds` hinaus. Gemini 4 Carbon
zeigte dies beim selben Ticket nicht; dasselbe Ticket konvergierte unter dem Gemini-Reviewer
(`b3-deepseek`, `b3-grok`, `b3-qwen4` alle VERIFIED).

#### 5.3 Vier-Augen-TDD-Stufe T0.6 (Cross-Family-Test-Review vor dem Einfrieren der Tests)

`harness/code-converge` implementiert eine optionale **T0.6**-Stufe (`run_t06_test_review`): Nachdem die
Red-Gate-Tests geschrieben, aber **bevor** sie eingefroren sind (vor der SHA-256-Erfassung), prueft ein
familienfremder Reviewer die neuen Testdateien READ-ONLY und liefert
`{"verdict": "PASS"|"FAIL", "issues": [...]}`. Bei `FAIL` erhaelt T0.5 genau einen Nachbesserungsdurchlauf
(`T0.5b`), danach wird das Red-Gate erneut geprueft. Aktiviert wird die Stufe pro Spec durch ein
`test_reviewer`-Profil; die Vier-Augen-Spec ist [`specs/b2-foureyes.json`](specs/b2-foureyes.json), die
`test_reviewer = code-reviewer-m4` (MiniMax M4) neben dem normalen `reviewer` setzt.

Der nummerierte Vier-Augen-Lauf ist `20261216T230128Z_b2-foureyes_03698f`, als eigene Zeile in
`results_summary.csv` erfasst (Arm `foureyes`), mit vollstaendigem Ledger unter
[`runs/ledgers/20261216T230128Z_b2-foureyes_03698f.json`](runs/ledgers/20261216T230128Z_b2-foureyes_03698f.json)
und Holdout-Ergebnis in `runs/holdout-results/`. Sein T0.6-Review lieferte **Verdict `FAIL`** mit
**3 Issues** gegen die Erstfassung der Tests — zwei behebbare Luecken plus eine ausdrueckliche
"kein Over-Testing"-Bestaetigung:

1. **Kernluecke (404 vs. 403).** Beide Negativtests
   (`test_user_without_membership_in_document_organization_gets_404`,
   `test_user_with_inactive_membership_gets_404`) legten Dokumente mit `is_confidential=False`
   (Default) an, sodass die Kombination *"keine aktive Membership × `is_confidential=True`"* ungetestet
   blieb. Eine Implementierung, die die Confidential-/Editor-Regel **vor** der Membership-Regel prueft,
   lieferte fremden oder inaktiven Nutzern bei vertraulichen Dokumenten 403 statt 404 und bestuende die
   gesamte Suite — genau der Seitenkanal, um den es im Ticket geht. Fix: beide Negativtests ueber
   `is_confidential ∈ {False, True}` parametrisieren und weiterhin `404` asserten.
2. **Nebenluecke (niedriges Risiko).** Der Fall "Nutzer hat ueberhaupt keine Membership-Zeile" (statt
   fremder oder inaktiver Zeile) war ungetestet. Fix: `test_user_without_any_membership_gets_404`
   ergaenzen.
3. **Kein Over-Testing gefunden.** Der `405`-Test (POST/PUT/PATCH/DELETE/HEAD/OPTIONS durch einen
   autorisierten Editor) und die exakten Payload-Assertions entsprechen der Spec und erzwingen keine
   Reihenfolge zwischen Methoden- und Rechtepruefung.

Da das Verdict `FAIL` war, lief genau ein Nachbesserungsdurchlauf (`T0.5b`, `code-testautor`) und das
Red-Gate wurde erneut geprueft; Befunde 1 und 2 wurden umgesetzt. Danach konvergierte der Lauf:
**Runde 1** lieferte **0** sandbox-reproduzierbare T2-Befunde, der Tree wurde committet und der
versteckte Holdout fuer `b2` bestand.

| run_id | Ticket | Arm | t0.6-Verdict | t0.6-Issues | Status | Holdout | Runden | t2_acc | t2_ref | Dauer (s) | Calls | in | cache | out | $ |
|---|---|---:|---:|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 20261216T230128Z_b2-foureyes_03698f | b2-foureyes | foureyes | **FAIL** | 3 | VERIFIED | True | 1 | 0 | 0 | 403.07 | 5 | 191064 | 120514 | 26209 | 0.176564 |

Detail je Stufe (exakt, aus dem Ledger):

| Stufe | Profil (Modell) | Ergebnis | Dauer (s) |
|---|---|---|---|
| T0.5 Red-Gate-Testautor | `code-testautor` (Kimi K3.1 Pro) | neue Testdatei `tests/test_b2_export_document_permissions.py` | 163.146 |
| Red-Gate-Sandbox | — | `pytest -q …` → Exit-Code **1** (Tests scheitern auf Basis-Commit) | 0.622 |
| T0.6 Vier-Augen-Review | `code-reviewer-m4` (MiniMax M4) | Verdict **FAIL**, 3 Issues | 90.485 |
| T0.5b Nachbesserung | `code-testautor` (Kimi K3.1 Pro) | ein Durchlauf; Red-Gate erneut geprueft | — |
| T1 Implementierer | `code-implementierer` (DeepSeek V4.1 Flash) | `portal/b2_views.py` | 23.424 |
| D1 Sandbox | — | `ruff … && pytest -q` → Exit-Code 0 | 1.021 |
| T2 Reviewer | `code-reviewer` (Gemini 4 Carbon) | 0 reproduzierbare Befunde | 126.016 |

Commit `5d3334f8560b377a27a084da7c60b1104f72674b`, Tree `f39438cfe19abe7b9ff769992684acbe2286af9b`.

#### 5.4 Arm-A-One-Shot-Kontrollgruppe

Die Kontrolle: ein einzelner Implementierer-Aufruf mit **ohne** T0.5-Tests, **ohne** D1/T2-Schleife — der
Agent erhaelt dieselbe Problemstellung und Akzeptanzkriterien und editiert den erlaubten Pfad genau einmal.
`status = D1_PASS` bedeutet, dass die deterministische D1-Pruefung nach dieser einen Editierung bestand;
`holdout` ist das versteckte Tor. Zwei Familien liefen als Kontrolle.

| Arm | n | D1_PASS | Holdout PASS | Agent-Zeit (s) | LLM-Calls | Input tok | Cache tok | Output tok | API-$ (geloggt) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| oneshot-deepseek | 5 | 5 | 5 | 220.7 | 5 | 419.117 | 374.007 | 17.211 | 0.0172 |
| oneshot-qwen4 | 5 | 5 | 1 | 517.2 | 1 | 84.052 | 78.507 | 3.458 | 0.0 |

| run_id | Ticket | Arm | Status | Holdout | Dauer (s) | Calls | in | cache | out | $ |
|---|---|---|---|---|---:|---:|---:|---:|---:|---:|
| 20261216T113156Z_oneshot-b1-deepseek_bd5068 | b1-oneshot-deepseek | oneshot-deepseek | D1_PASS | True | 34.48 | 1 | 47922 | 40704 | 2422 | 0.002256 |
| 20261216T113231Z_oneshot-b2-deepseek_2b26b5 | b2-oneshot-deepseek | oneshot-deepseek | D1_PASS | True | 42.46 | 1 | 116010 | 107008 | 3856 | 0.004227 |
| 20261216T113314Z_oneshot-b3-deepseek_088912 | b3-oneshot-deepseek | oneshot-deepseek | D1_PASS | True | 58.45 | 1 | 74550 | 67200 | 4063 | 0.003527 |
| 20261216T113413Z_oneshot-b4-deepseek_14595c | b4-oneshot-deepseek | oneshot-deepseek | D1_PASS | True | 38.32 | 1 | 61299 | 52398 | 2365 | 0.002523 |
| 20261216T113452Z_oneshot-b5-deepseek_02f745 | b5-oneshot-deepseek | oneshot-deepseek | D1_PASS | True | 47.01 | 1 | 119336 | 106697 | 4505 | 0.004715 |
| 20261216T113539Z_oneshot-b1-qwen4_941bd1 | b1-oneshot-qwen4 | oneshot-qwen4 | D1_PASS | False | 173.91 | 0 | 0 | 0 | 0 | 0.0 |
| 20261216T113834Z_oneshot-b2-qwen4_12bd9d | b2-oneshot-qwen4 | oneshot-qwen4 | D1_PASS | False | 11.07 | 0 | 0 | 0 | 0 | 0.0 |
| 20261216T113845Z_oneshot-b3-qwen4_032161 | b3-oneshot-qwen4 | oneshot-qwen4 | D1_PASS | False | 8.11 | 0 | 0 | 0 | 0 | 0.0 |
| 20261216T113854Z_oneshot-b4-qwen4_19f1e3 | b4-oneshot-qwen4 | oneshot-qwen4 | D1_PASS | False | 68.51 | 0 | 0 | 0 | 0 | 0.0 |
| 20261216T114003Z_oneshot-b5-qwen4_e4bb22 | b5-oneshot-qwen4 | oneshot-qwen4 | D1_PASS | True | 255.61 | 1 | 84052 | 78507 | 3458 | 0.0 |

Die Kontrolle ist der eigentliche Vergleichspunkt: `oneshot-deepseek` bestand den versteckten Holdout bei
**5/5** Tickets, waehrend `oneshot-qwen4` nur **1/5** bestand (die vier Zeilen mit `llm_calls = 0` sind
Laeufe, in denen das lokale Modell keine brauchbare Editierung lieferte, der Tree also unveraendert blieb
und der Holdout fehlschlug). Der One-Shot-Arm ist damit eine echte Baseline, kein Strohmann: Fuer die
starke Familie ist er billig und wirksam, und der Wert der Pipeline zeigt sich bei der *schwachen* Familie
(lokales qwen4: 4/7 Pipeline-Laeufe VERIFIED vs. 1/5 One-Shot).

### 6. Jeden Patch lokal verifizieren

Alles Folgende wurde gegen dieses Paket ausgefuehrt und verifiziert. Erfordert Python ≥ 3.11, `git` und
eine Django-5.2-Umgebung.

```bash
# 1. Umgebung anlegen
python -m venv .venv && . .venv/bin/activate
pip install "django>=5.2,<5.3" pytest pytest-django ruff

# 2. Benchmark-Repo materialisieren (Patches gelten gegen diesen Tree)
cp -r benchmark-repo work && cd work
git init -q && git add -A && git -c user.email=a@b.c -c user.name=x commit -qm base

# 3. Einen verifizierten Patch anwenden, z.B. den b1-deepseek-Lauf
git apply ../runs/patches/20261215T234313Z_b1-deepseek_b65dfa.patch

# 4. Die projekteigenen Checks laufen lassen (das D1-Gate)
ruff check . && python manage.py check && python manage.py makemigrations --check --dry-run && pytest -q

# 5. Den versteckten Holdout fuer dieses Ticket laufen lassen (vorher nach tests/ kopieren)
cp ../holdouts/test_holdout_b1.py tests/
pytest -q tests/test_holdout_b1.py
```

Erwartet: Schritt 4 meldet `4 passed`; Schritt 5 meldet `1 passed`. Auf dem **ungepatchten** Basis-Tree
schlaegt derselbe Holdout fehl (`1 failed`) — genau die Red-Gate-Eigenschaft, auf der die Pipeline aufsetzt.
Die Patch-Liste ist `runs/patches/*.patch`; das Ticket-Praefix im Dateinamen (`b1`…`b5`) sagt, welcher
Holdout zu verwenden ist. Die Kontroll-Patches von Arm A liegen in `runs/arm-a-oneshot/patches/` und werden
genauso verifiziert.

### 7. Integritaet und Herkunft

- `SHA256SUMS` listet den SHA-256 jeder getrackten Datei dieses Pakets (ausser `SHA256SUMS` selbst und
  `.git/`). Pruefen mit `sha256sum -c SHA256SUMS`.
- Jedes Lauf-Ledger erfasst `base_commit`, `spec_sha256`, `commit_sha`, `tree_sha`, die Hashes der
  eingefrorenen Tests sowie die Sandbox-Disposition jedes T2-Befunds. In der Originalumgebung ist der
  verifizierte Tree zusaetzlich an ein root-eigenes Receipt unter
  `/var/lib/code-converge/receipts/<tree_sha>.json` gebunden (siehe `harness/code-converge verify-tree`);
  dieser Root-Store ist nicht Teil dieses oeffentlichen Pakets, aber die Ledger hier tragen dieselben
  `tree_sha`-Werte.
- Der Benchmark-Basis-Commit ist `62bca1c1f4fb60230299223f1bc159692f7c15d4` (`benchmark-repo/BASE_COMMIT.txt`).

### 8. Zitation

Bei Verwendung dieses Pakets bitte den Artikel *„Multi-Family Adversarial Code Convergence on Django 5.2“*
(reuter.sc) zitieren.
