#!/usr/bin/env bash
# Voice OS: run every automated check of every case and function, and say plainly what still needs a person.
#
#   scripts/test_all.sh                  # the full run on a clean export of HEAD (about 25-35 min on this laptop)
#   scripts/test_all.sh --quick          # static checks, safety + integration tests, e2e, benchmark, smoke (~8 min)
#   scripts/test_all.sh --in-place       # test the working tree as it is (uncommitted changes included)
#   scripts/test_all.sh --ref origin/main
#   scripts/test_all.sh --only suite,e2e # run some steps; --skip voice,soak to leave some out
#   scripts/test_all.sh --live           # at the end, the guided live checks (microphone, speakers, desktop): you answer
#   scripts/test_all.sh --list           # the steps and what each one checks
#
# What it never does: speak through the speakers, record from the microphone, click or type on the desktop, use the
# network, change state/settings.json, or touch the running Voice OS (it only reads its /proc entry and its log).
# The tests run on a clean `git archive` of the ref in a temporary folder by default, so the running app's state/ is
# never written; --in-place runs in the checkout instead (the suite's fixtures still isolate state).
# Heavy steps (pytest, mypy, voice models) take the shared lock state/pytest.lock, like every agent run, because
# this machine has 7.4 GiB of memory.
#
# Results: <out>/summary.md (a table), <out>/results.tsv, one log per step, the JUnit report and the per-category
# counts. Exit 0 only when no step failed.

set -u -o pipefail

REPO=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)
MAIN=/home/ahmad/Desktop/OS              # the checkout that owns .venv, models and the shared test lock
[ -x "$REPO/.venv/bin/python" ] && MAIN=$REPO
PY=$MAIN/.venv/bin/python
LOCK=$MAIN/state/pytest.lock

MODE=full
INPLACE=0
LIVE=0
REF=HEAD
OUT=""
ONLY=""
SKIP=""

ALL_STEPS=(env health ruff mypy catalog gate suite categories e2e benchmark phrases voice_auto voice_eval soak perf instance)
QUICK_STEPS=(env health ruff catalog gate suite e2e benchmark phrases instance)

describe() {
  case $1 in
    env)        echo "interpreter, packages, desktop tools, speech models, memory and disk" ;;
    health)     echo "./voice-os check: models, tools, microphones listed, GTK, settings (reads only)" ;;
    ruff)       echo "ruff check src tests scripts" ;;
    mypy)       echo "mypy --strict src" ;;
    catalog)    echo "docs/CAPABILITIES.md matches the code (capability_catalog.py --check)" ;;
    gate)       echo "the development gate: base, mypy, ruff, catalog, contracts, size, append-only, secrets, commits, logs" ;;
    suite)      echo "the whole pytest suite (quick: safety + integration + speech categories) with a JUnit report" ;;
    categories) echo "passed/failed per subsystem from the JUnit report (scripts/test_report.py)" ;;
    e2e)        echo "the ten end-to-end acceptance scenarios on the fakes, one line each" ;;
    benchmark)  echo "36 simulated workflows (clean, fault, adversarial): unsafe actions and false successes must be 0" ;;
    phrases)    echo "23 typed phrases through the real actor in dry-run mode: each must give the expected answer" ;;
    voice_auto) echo "synthetic speech (Piper, in memory) -> Vosk -> wake word -> plan, for the five acceptance workflows" ;;
    voice_eval) echo "spoken-command accuracy with the local voices (nothing played or recorded)" ;;
    soak)       echo "a bounded stability run: memory, threads, descriptors, children and stale state must not leak" ;;
    perf)       echo "import time, actor setup, planning time and memory of a fresh process" ;;
    instance)   echo "the running Voice OS: process, code it loaded, memory, errors in its log since it started" ;;
  esac
}

usage() { sed -n '2,22p' "$0" | sed 's/^# \{0,1\}//'; }

while [ $# -gt 0 ]; do
  case $1 in
    --quick) MODE=quick ;;
    --full) MODE=full ;;
    --in-place) INPLACE=1 ;;
    --live) LIVE=1 ;;
    --ref) REF=$2; shift ;;
    --out) OUT=$2; shift ;;
    --only) ONLY=$2; shift ;;
    --skip) SKIP=$2; shift ;;
    --list) for s in "${ALL_STEPS[@]}"; do printf '%-11s %s\n' "$s" "$(describe "$s")"; done; echo "live        (--live) the guided checks with a person: scripts/acceptance_guide.py"; exit 0 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "unknown option: $1 (see --help)" >&2; exit 2 ;;
  esac
  shift
done

[ -x "$PY" ] || { echo "Missing $PY. Create the venv first (README)." >&2; exit 2; }

STAMP=$(date +%Y%m%d-%H%M%S)
[ -n "$OUT" ] || OUT=$MAIN/state/test-all/$STAMP
mkdir -p "$OUT"
OUT=$(CDPATH='' cd -- "$OUT" && pwd)
RESULTS=$OUT/results.tsv
printf 'step\tresult\tseconds\tdetail\n' > "$RESULTS"

# ---------------------------------------------------------------- the tree under test
WORK=""
cleanup() { [ -n "$WORK" ] && rm -rf -- "$WORK"; }
trap cleanup EXIT
if [ "$INPLACE" = 1 ]; then
  TREE=$REPO
  SHA="$(git -C "$REPO" rev-parse --short HEAD 2>/dev/null || echo none) + working tree"
else
  SHA=$(git -C "$REPO" rev-parse --short "$REF") || { echo "unknown ref $REF" >&2; exit 2; }
  WORK=$(mktemp -d "${TMPDIR:-/tmp}/voice-os-test-all.XXXXXX")
  TREE=$WORK/tree
  mkdir -p "$TREE"
  git -C "$REPO" archive "$REF" | tar -x -C "$TREE"
  ln -s "$MAIN/models" "$TREE/models"
  mkdir -p "$TREE/state"
fi
export PYTHONPATH=$TREE/src
export PYTHONDONTWRITEBYTECODE=1

steps=()
if [ -n "$ONLY" ]; then IFS=, read -r -a steps <<< "$ONLY"
elif [ "$MODE" = quick ]; then steps=("${QUICK_STEPS[@]}")
else steps=("${ALL_STEPS[@]}"); fi
if [ -n "$SKIP" ]; then
  IFS=, read -r -a skipped <<< "$SKIP"
  kept=()
  for s in "${steps[@]}"; do
    keep=1; for k in "${skipped[@]}"; do [ "$s" = "$k" ] && keep=0; done
    [ $keep = 1 ] && kept+=("$s")
  done
  steps=("${kept[@]}")
fi

if [ -t 1 ]; then G=$'\e[32m'; R=$'\e[31m'; Y=$'\e[33m'; B=$'\e[1m'; N=$'\e[0m'; else G=; R=; Y=; B=; N=; fi
echo "${B}Voice OS test-all${N}  mode=$MODE  code=$SHA  tree=$TREE"
echo "results: $OUT"
echo

FAILED=0
record() {  # step result seconds detail
  printf '%s\t%s\t%s\t%s\n' "$1" "$2" "$3" "$4" >> "$RESULTS"
  local c=$G; [ "$2" = FAIL ] && c=$R; [ "$2" = SKIP ] || [ "$2" = WARN ] && c=$Y
  printf '  %s%-5s%s %-11s %5ss  %s\n' "$c" "$2" "$N" "$1" "$3" "$4"
  [ "$2" = FAIL ] && FAILED=$((FAILED + 1))
  return 0
}
locked() { flock -w 3600 "$LOCK" "$@"; }

# Each step writes its log to $OUT/<step>.log and sets DETAIL; it returns 0 (PASS), 1 (FAIL), 3 (SKIP) or 4 (WARN).
DETAIL=""

step_env() {
  local bad=0
  "$PY" -c 'import sys; print("python", sys.version.split()[0])'
  for mod in vosk gi numpy anthropic pytest mypy ruff; do
    if "$PY" -c "import $mod" 2>/dev/null; then echo "module $mod: ok"; else echo "module $mod: MISSING"; bad=1; fi
  done
  for tool in arecord aplay xdotool xclip tesseract espeak import wmctrl firefox flock git; do
    if command -v "$tool" >/dev/null; then echo "tool $tool: $(command -v "$tool")"; else echo "tool $tool: MISSING"; [ "$tool" = wmctrl ] || bad=1; fi
  done
  for m in vosk-model-small-en-us-0.15 vosk-model-en-us-0.22-lgraph; do
    if [ -d "$MAIN/models/$m/conf" ]; then echo "model $m: ok"; else echo "model $m: missing"; [ "$m" = vosk-model-small-en-us-0.15 ] && bad=1; fi
  done
  /bin/ls "$MAIN/models" | grep -i -E 'piper|onnx' | sed 's/^/voice file: /'
  local avail; avail=$(awk '/MemAvailable/ {print int($2/1024)}' /proc/meminfo)
  echo "memory available: ${avail} MiB"; free -h
  df -h "$MAIN" | tail -1
  DETAIL="$( [ $bad = 0 ] && echo "all required modules, tools and the command model present" || echo "something required is missing (see log)" ); ${avail} MiB free"
  [ "$avail" -lt 1200 ] && { DETAIL="$DETAIL - low memory, heavy steps may be slow"; }
  return $bad
}

step_health() {
  (cd "$TREE" && "$PY" -m voice_os check)
  local rc=$?
  DETAIL="voice-os check exit $rc"
  return $rc
}

step_ruff() { (cd "$TREE" && "$PY" -m ruff check src tests scripts); local rc=$?; DETAIL="ruff exit $rc"; return $rc; }

step_mypy() {
  (cd "$TREE" && locked "$PY" -m mypy --strict src)
  local rc=$?
  DETAIL=$(grep -E '^(Success|Found)' "$OUT/mypy.log" | tail -1)
  return $rc
}

step_catalog() { (cd "$TREE" && "$PY" scripts/capability_catalog.py --check); local rc=$?; DETAIL="catalog --check exit $rc"; return $rc; }

step_gate() {
  # The gate judges a git repository, so it runs on the checkout, never on the export. It takes the lock itself.
  if ! git -C "$REPO" rev-parse --git-dir >/dev/null 2>&1; then DETAIL="no git repository"; return 3; fi
  (cd "$REPO" && "$PY" scripts/gate.py --python "$PY")
  local rc=$?
  DETAIL="gate exit $rc ($(grep -c -E '^ *(PASS|ok)' "$OUT/gate.log" 2>/dev/null || echo 0) checks passed)"
  return $rc
}

SUITE_XML=$OUT/junit.xml
step_suite() {
  local args=(-q -p no:cacheprovider --junitxml="$SUITE_XML" -o junit_family=xunit1)
  if [ "$MODE" = quick ] && [ -z "$ONLY" ]; then
    # The safety, integration and speech categories, by file, from scripts/test_report.py.
    mapfile -t files < <(cd "$TREE" && "$PY" - <<'EOF'
import importlib.util
spec = importlib.util.spec_from_file_location("tr", "scripts/test_report.py")
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
for cat in ("safety", "integration", "speech"):
    for name in m.CATEGORIES[cat].split():
        print(f"tests/test_{name}.py")
EOF
)
    args+=("${files[@]}")
  fi
  (cd "$TREE" && locked "$PY" -m pytest "${args[@]}")
  local rc=$?
  DETAIL=$(grep -E '(passed|failed|error)' "$OUT/suite.log" | tail -1 | sed 's/=//g; s/^ *//')
  return $rc
}

step_categories() {
  [ -f "$SUITE_XML" ] || { DETAIL="no JUnit report (run the suite step)"; return 3; }
  (cd "$TREE" && "$PY" scripts/test_report.py "$SUITE_XML")
  local rc=$?
  cp "$OUT/categories.log" "$OUT/categories.txt" 2>/dev/null
  DETAIL="per-subsystem table in categories.txt"
  return $rc
}

step_e2e() {
  (cd "$TREE" && locked "$PY" -m pytest -v -p no:cacheprovider tests/test_e2e_scenarios.py)
  local rc=$?
  DETAIL=$(grep -E '(passed|failed|error)' "$OUT/e2e.log" | tail -1 | sed 's/=//g; s/^ *//')
  return $rc
}

step_benchmark() {
  (cd "$TREE" && locked "$PY" scripts/benchmark.py --out "$OUT/benchmark.json")
  local rc=$?
  if [ -f "$OUT/benchmark.json" ]; then
    DETAIL=$("$PY" - "$OUT/benchmark.json" <<'EOF'
import json, sys
d = json.load(open(sys.argv[1]))
s = d.get("summary", d)
keys = ("workflows", "passed", "unsafe_actions", "false_successes", "network_attempts")
print(", ".join(f"{k} {s[k]}" for k in keys if k in s) or "record written")
EOF
)
  else DETAIL="benchmark exit $rc, no record"; fi
  return $rc
}

PHRASES=(  # "phrase|a fragment the answer must contain" (case is ignored)
  "Layla, open Firefox.|Firefox would be opened"
  "open files|Files would be opened"
  "open mousepad|Mousepad would be opened"
  "go to github|GitHub would be opened"
  "open youtube|YouTube would be opened"
  "search the web for weather in phoenix|search the web for weather in phoenix"
  "search youtube for robotics|search YouTube videos for robotics"
  "what can I say|I'm Layla"
  "help with windows|maximize"
  "what time is it|It is"
  "what is the date|Today is"
  "scroll down|scroll down"
  "volume up|volume up"
  "mute|mute"
  "new tab|new tab"
  "maximize this window|maximize the window"
  "minimize this window|minimize the window"
  "start dictation|write in||not in focus"
  "stop dictation|Stopped"
  "approve|nothing to approve"
  "what do you remember|what I remember"
  "hands free off|did not save the hands-free setting"
  "stop|Stopped"
)
step_phrases() {
  # The real actor (the window's own), dry run: it plans and checks permissions and touches nothing. No reply is
  # spoken. A phrase that would need a cloud model is left out above, so nothing reaches the network. It runs on its
  # own copy of src/ and config/, so what it remembers or switches lands in that copy's state/, never in a live one.
  local ph; ph=$(mktemp -d "${TMPDIR:-/tmp}/voice-os-phrases.XXXXXX")
  cp -r "$TREE/src" "$TREE/config" "$ph/" && ln -s "$MAIN/models" "$ph/models" && mkdir -p "$ph/state"
  (cd "$ph" && PYTHONPATH=$ph/src timeout 600 "$PY" - "${PHRASES[@]}" <<'EOF'
import sys
from voice_os.__main__ import answer_phrase
bad = 0
for case in sys.argv[1:]:
    phrase, _, want = case.partition("|")
    try:
        said = answer_phrase(phrase, dry_run=True)
    except Exception as exc:  # a crash is a failure
        said = f"CRASH {type(exc).__name__}: {exc}"
    # "a||b": either answer is right (a dry run still reads which window is in front of the real desktop)
    ok = not said.startswith("CRASH") and any(part.lower() in said.lower() for part in want.split("||"))
    bad += not ok
    print(f"{'ok  ' if ok else 'FAIL'} {phrase!r} -> {said!r}" + ("" if ok else f"  (expected: {want!r})"), flush=True)
print(f"{len(sys.argv) - 1 - bad} of {len(sys.argv) - 1} phrases answered as expected")
sys.exit(1 if bad else 0)
EOF
)
  local rc=$?
  rm -rf -- "$ph"
  DETAIL=$(tail -1 "$OUT/phrases.log")
  return $rc
}

step_voice_auto() {
  # Recognition of synthetic speech is measured, not required: a miss is a score here, never a failure; the step fails
  # only when the script does (a workflow's dry run planned other capabilities, a step was not a dry run, a program
  # was started, or a crash).
  (cd "$TREE" && locked timeout 1800 "$PY" scripts/acceptance_auto.py 1)
  local rc=$?
  local heard dictated total
  heard=$(awk '/^W[0-9] / && $0 !~ /dictation/ {for (i = 1; i <= NF; i++) if ($i == "voice" && $(i + 1) ~ /^[0-9]+\/[0-9]+$/) printf "%s %s, ", $1, $(i + 1)}' "$OUT/voice_auto.log")
  dictated=$(grep -c -E '^W3 dictation +[a-z]+ +True ' "$OUT/voice_auto.log")
  total=$(grep -c -E '^W3 dictation +[a-z]+ +(True|False) ' "$OUT/voice_auto.log")
  DETAIL="heard: ${heard}dictation ${dictated}/${total} (synthetic voices, scored)"
  return $rc
}

step_voice_eval() {
  (cd "$TREE" && locked timeout 2400 "$PY" scripts/voice_eval.py 1)
  local rc=$?
  DETAIL=$(grep -E '^(commands|page|searches|sentences|topics) *:' "$OUT/voice_eval.log" | tr -s ' ' | paste -sd, - | sed 's/,/, /g')
  [ -n "$DETAIL" ] || DETAIL="voice_eval exit $rc"
  DETAIL="$DETAIL (synthetic voices, scored)"
  return $rc
}

step_soak() {
  local minutes=3; [ "$MODE" = quick ] && minutes=1
  (cd "$TREE" && locked timeout $((minutes * 60 + 600)) "$PY" scripts/soak.py "$minutes" "$OUT/soak.json")
  local rc=$?
  DETAIL="$minutes min: $(grep -v '^\s*$' "$OUT/soak.log" | tail -1 | cut -c1-110)"
  return $rc
}

step_perf() {
  (cd "$TREE" && "$PY" scripts/perf_probe.py --tree "$TREE" --runs 3) > "$OUT/perf.json"
  local rc=$?
  cat "$OUT/perf.json"
  DETAIL=$("$PY" -c 'import json,sys; d=json.load(open(sys.argv[1])); print(", ".join(f"{k} {d[k]}" for k in ("import_s","actor_ms","plan_median_us","rss_mib") if k in d))' "$OUT/perf.json" 2>/dev/null)
  return $rc
}

step_instance() {
  local pid; pid=$(pgrep -f -o '[p]ython.* -m voice_os( panel)?$' || true)
  if [ -z "$pid" ]; then
    echo "Voice OS is not running. Start it from the applications menu (Layla) or: setsid -f $MAIN/voice-os"
    DETAIL="not running"
    return 4
  fi
  local started rss tree label
  started=$(ps -o lstart= -p "$pid"); rss=$(ps -o rss= -p "$pid" | awk '{print int($1/1024)}')
  tree=$(tr '\0' '\n' < "/proc/$pid/environ" 2>/dev/null | sed -n 's/^PYTHONPATH=//p')
  label=$(cat "/proc/$pid/attr/apparmor/current" 2>/dev/null || echo unknown)
  echo "pid $pid started $started rss ${rss} MiB"
  echo "code: ${tree:-$(readlink "/proc/$pid/cwd")}  main HEAD $(git -C "$MAIN" rev-parse --short HEAD)"
  echo "apparmor: $label"
  echo "hands_free: $("$PY" -c 'import json,sys; print(json.load(open(sys.argv[1])).get("hands_free"))' "$MAIN/state/settings.json" 2>/dev/null)"
  local log=$MAIN/state/logs/panel.log errors=0
  if [ -f "$log" ]; then
    errors=$(awk -v since="$(date -d "$started" '+%Y-%m-%dT%H:%M:%S' 2>/dev/null)" '$0 >= since' "$log" | grep -c -i -E 'traceback|error' || true)
    echo "panel.log lines with an error since start: $errors"
  fi
  DETAIL="pid $pid, ${rss} MiB, ${errors} error lines since start"
  [ "$errors" = 0 ] || return 4
  return 0
}

T0=$(date +%s)
for s in "${steps[@]}"; do
  if ! declare -F "step_$s" >/dev/null; then record "$s" FAIL 0 "unknown step"; continue; fi
  [ -t 1 ] && printf '  ....  %-11s %s\r' "$s" "$(describe "$s")"
  t=$(date +%s)
  DETAIL=""
  "step_$s" > "$OUT/$s.log" 2>&1
  rc=$?
  dt=$(( $(date +%s) - t ))
  [ -t 1 ] && printf '\e[2K'
  case $rc in
    0) record "$s" PASS "$dt" "$DETAIL" ;;
    3) record "$s" SKIP "$dt" "$DETAIL" ;;
    4) record "$s" WARN "$dt" "$DETAIL" ;;
    *) record "$s" FAIL "$dt" "${DETAIL:-exit $rc} (log: $s.log)" ;;
  esac
done
TOTAL=$(( $(date +%s) - T0 ))

{
  echo "# Voice OS test-all, $(date '+%Y-%m-%d %H:%M %Z')"
  echo
  echo "Code: \`$SHA\` ($([ "$INPLACE" = 1 ] && echo "in place: $TREE" || echo "clean export of $REF")). Mode: $MODE. Time: $((TOTAL / 60)) min $((TOTAL % 60)) s."
  echo
  echo "| Step | Result | Seconds | Detail |"
  echo "|---|---|---|---|"
  tail -n +2 "$RESULTS" | awk -F'\t' '{printf "| %s | %s | %s | %s |\n", $1, $2, $3, $4}'
  echo
  if [ -f "$OUT/categories.txt" ]; then echo '## By subsystem'; echo; echo '```'; cat "$OUT/categories.txt"; echo '```'; echo; fi
  echo "## Not covered here: needs a person"
  echo
  echo "Automated runs use fakes, synthetic speech and dry runs. These stay MANUAL-PENDING until you do them"
  echo "(\`scripts/test_all.sh --live\`, or \`$PY scripts/acceptance_guide.py\`, checklist"
  echo "\`docs/HARDWARE_ACCEPTANCE_CHECKLIST.md\`):"
  echo
  echo "- the microphone hearing you (push-to-talk, \"Layla\" wake word, dictation into a real text box)"
  echo "- the speakers (Layla's voice) and talking over her"
  echo "- real desktop actions (windows, clicks, typing) and their undo"
  echo "- Stop while an action runs, and its latency (target under 500 ms)"
  echo "- approvals and refusals said aloud in the window"
  echo "- the Firefox Bridge (pair it first: ./voice-os bridge pair)"
} > "$OUT/summary.md"

echo
if [ "$FAILED" = 0 ]; then echo "${G}${B}All automated steps passed${N} (${TOTAL}s). Summary: $OUT/summary.md"
else echo "${R}${B}$FAILED step(s) failed${N} (${TOTAL}s). Summary: $OUT/summary.md"; fi

if [ "$LIVE" = 1 ]; then
  echo
  echo "${B}Live checks${N}: you speak and answer each step. Ctrl+C stops."
  (cd "$MAIN" && PYTHONPATH=$MAIN/src "$PY" scripts/acceptance_guide.py) || true
fi

[ "$FAILED" = 0 ]
