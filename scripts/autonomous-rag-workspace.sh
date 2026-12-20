#!/usr/bin/env bash
# Bounded OpenCode continuation runner for RAG Workspace (Ubuntu).
set -u -o pipefail
umask 077

PROJECT_DIR="${PROJECT_DIR:-/mnt/68f5cc2b-7ab2-4814-b7f9-4eabad55e099/data/projects/rag-workspace}"
MODEL="${MODEL:-}"
MAX_ATTEMPTS="${MAX_ATTEMPTS:-20}"
ATTEMPT_MINUTES="${ATTEMPT_MINUTES:-45}"
VERIFY_MINUTES="${VERIFY_MINUTES:-60}"
COOLDOWN_SECONDS="${COOLDOWN_SECONDS:-30}"

die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }
for cmd in opencode git make python3 timeout flock tee; do
  command -v "$cmd" >/dev/null 2>&1 || die "Missing command: $cmd"
done
[[ -n "$MODEL" ]] || die 'Set MODEL to an exact free model ID from: opencode models'
for val in "$MAX_ATTEMPTS" "$ATTEMPT_MINUTES" "$VERIFY_MINUTES"; do
  [[ "$val" =~ ^[1-9][0-9]*$ ]] || die 'Attempt and timeout limits must be positive integers.'
done
[[ "$COOLDOWN_SECONDS" =~ ^[0-9]+$ ]] || die 'Invalid cooldown.'
cd -- "$PROJECT_DIR" || die "Cannot enter $PROJECT_DIR"
git rev-parse --is-inside-work-tree >/dev/null 2>&1 || die 'Not a Git worktree.'
[[ -f docs/implementation-plan.md && -f docs/progress.md ]] || die 'Missing implementation plan or progress tracker.'

# Private logs outside the repository, with a lock per project.
PROJECT_KEY="$(python3 -c 'import hashlib,os; print(hashlib.sha256(os.getcwd().encode()).hexdigest()[:16])')" || exit 1
STATE_DIR="${XDG_STATE_HOME:-$HOME/.local/state}/rag-workspace-autonomous/$PROJECT_KEY"
mkdir -p -- "$STATE_DIR" || die 'Cannot create state directory.'
exec 9>"$STATE_DIR/runner.lock" || die 'Cannot open runner lock.'
flock -n 9 || die 'A runner is already active for this project.'
RUN_DIR="$(mktemp -d "$STATE_DIR/run-$(date +%Y%m%d-%H%M%S)-XXXXXX")" || exit 1
trap 'printf "\nStopped. Progress remains in docs/progress.md; logs: %s\n" "$RUN_DIR"; exit 130' INT TERM
printf 'Project: %s\nModel: %s\nLogs: %s\n' "$PWD" "$MODEL" "$RUN_DIR"

# Only accept the exact structured completion contract and a real report.
ready() {
  python3 - <<'PY'
import json
from pathlib import Path
try:
    s = json.loads(Path("docs/release-status.json").read_text())
    report = Path("docs/release-readiness-report.md")
    expected = {f"M{i}" for i in range(12)}
    milestones = s["milestones"]
    ok = (
        isinstance(milestones, dict)
        and set(milestones) == expected
        and all(v == "complete" for v in milestones.values())
        and s["verdict"] == "GO"
        and report.is_file()
        and report.stat().st_size > 0
    )
except (OSError, ValueError, TypeError, KeyError):
    ok = False
except Exception:
    ok = False
raise SystemExit(0 if ok else 1)
PY
}

LAST_VERIFY="No independent verification has run yet."
verify() {
  local log="$RUN_DIR/verify-$(date +%s).log"
  printf '\nRunning independent release checks outside OpenCode...\n'
  timeout --kill-after=30s "${VERIFY_MINUTES}m" bash -c 'make verify' 2>&1 | tee "$log"
  local rc=${PIPESTATUS[0]}
  LAST_VERIFY="Independent verification exit code: $rc. Log: $log"
  if (( rc == 0 )) && ready; then
    printf '\nCOMPLETE: milestone manifest and independent commands passed.\n'
    printf 'Review docs/release-readiness-report.md before publishing.\n'
    return 0
  fi
  printf '\nVerification not passed (exit code %s). Continuing fixes.\n' "$rc"
  return 1
}

make_prompt() {
  cat <<PROMPT
Continue implementing RAG Workspace in the current repository. Read AGENTS.md,
docs/implementation-plan.md and docs/progress.md. Inspect actual code and tests.
Resume the next unfinished milestone, starting from M1 if still incomplete.

Implement ALL outstanding M0-M11 requirements, not merely scaffolding.
Work continuously within this invocation; do not stop voluntarily after a milestone.
After every verified milestone update docs/progress.md and proceed immediately.
Fix ordinary failures and add regression tests. Use local Postgres/pgvector and Redis,
deterministic AI fixtures, and no paid API calls. Keep changes scoped to this repo.
Do not push, publish, deploy, delete unrelated data, or weaken security/test gates.
Never read or print real secrets unnecessarily. Respect tool permissions.
If an external credential is absent, complete other work and report the limitation.

Create/maintain a real Makefile target 'verify' covering ALL applicable release gates:
backend and frontend lint/typecheck/test/build, real Postgres/Redis integration tests,
migrations, Docker build and clean startup, Playwright E2E, security checks,
benchmarks, SDK and docs builds, and workspace isolation. Do not make it a no-op
or mask failures, and document commands and actual evidence.

When every required milestone is actually complete and verification succeeds,
write docs/release-readiness-report.md with actual results and limitations.
Write docs/release-status.json as JSON using this exact schema:
{"milestones":{"M0":"complete","M1":"complete","M2":"complete","M3":"complete","M4":"complete","M5":"complete","M6":"complete","M7":"complete","M8":"complete","M9":"complete","M10":"complete","M11":"complete"},"verdict":"GO"}
Do not write GO or mark milestones complete unless supported by evidence.
For incomplete work use an accurate NO-GO status and pending/in_progress values.
Before exiting for any reason, persist the exact next actionable task.

Previous independent verification: $LAST_VERIFY

The outer runner will start a fresh session if tasks remain or validation fails.
Begin implementation now; do not return a plan-only response.
PROMPT
}

if ready && verify; then
  exit 0
fi

for ((attempt=1; attempt<=MAX_ATTEMPTS; attempt++)); do
  printf '\n=== Attempt %d / %d at %s ===\n' "$attempt" "$MAX_ATTEMPTS" "$(date -Is)"
  prompt="$(make_prompt)"
  log="$RUN_DIR/attempt-$(printf '%03d' "$attempt").log"

  # An exit code of 0 only means the agent exited; it is NOT project completion.
  timeout --kill-after=30s "${ATTEMPT_MINUTES}m"     opencode run --model "$MODEL" "$prompt" 2>&1 | tee "$log"
  rc=${PIPESTATUS[0]}
  printf '\nOpenCode exit code: %s\n' "$rc"
  if (( rc == 130 )); then exit 130; fi

  if ready && verify; then
    printf 'Finished after %d attempt(s). Logs: %s\n' "$attempt" "$RUN_DIR"
    exit 0
  fi

  if (( attempt < MAX_ATTEMPTS )); then
    printf 'Project is not verified complete; retrying in %s seconds.\n' "$COOLDOWN_SECONDS"
    sleep "$COOLDOWN_SECONDS"
  fi
done

printf '\nINCOMPLETE: attempt limit reached. No successful completion declared.\n' >&2
printf 'Resume by running this script again. Review docs/progress.md and logs: %s\n' "$RUN_DIR" >&2
exit 2
