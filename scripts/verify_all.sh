#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Jintao Xu (github.com/Taoger-Xu)
# Source: https://github.com/Taoger-Xu/icme-submission-reviewer
# Adapted from icassp-paper-condense (Copyright (c) 2026 WaIdo, MIT License)
#
# Rebuild an ICME 2027 manuscript and run every compliance & quality gate:
#
#   verify_all.sh main.tex [--backup previous.pdf]
#                          [--track regular|demo|rebuttal]
#                          [--mode double-blind|camera-ready|single-blind]
#                          [--target-pages 6] [--body-pages 6]
#                          [--allow-9pt] [--max-mb 20]
#
# Exits non-zero if any gate fails.
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MAIN="${1:?usage: verify_all.sh main.tex [--backup old.pdf] [--track regular|demo|rebuttal] [--mode double-blind|camera-ready|single-blind] [--target-pages N] [--allow-9pt]}"; shift

BACKUP=""
TRACK="regular"
MODE=""
TP=""
BP=""
ALLOW_9PT=0
MAX_MB="20.0"

while [ $# -gt 0 ]; do
  case "$1" in
    --backup) BACKUP="$2"; shift 2;;
    --track) TRACK="$2"; shift 2;;
    --mode) MODE="$2"; shift 2;;
    --target-pages) TP="$2"; shift 2;;
    --body-pages) BP="$2"; shift 2;;
    --allow-9pt) ALLOW_9PT=1; shift 1;;
    --max-mb) MAX_MB="$2"; shift 2;;
    *) echo "unknown option: $1"; exit 2;;
  esac
done

if [ -z "$MODE" ]; then
  if [ "$TRACK" = "demo" ]; then
    MODE="single-blind"
  else
    MODE="double-blind"
  fi
fi

LAYOUT_ARGS=(--track "$TRACK" --max-mb "$MAX_MB")
[ -n "$TP" ] && LAYOUT_ARGS+=(--target-pages "$TP")
[ -n "$BP" ] && LAYOUT_ARGS+=(--body-pages "$BP")
[ "$ALLOW_9PT" -eq 1 ] && LAYOUT_ARGS+=(--allow-9pt)

EFF_TP="${TP:-6}"
if [ -z "$TP" ]; then
  case "$TRACK" in
    demo) EFF_TP=2;;
    rebuttal) EFF_TP=1;;
    *) EFF_TP=6;;
  esac
fi

if [ -n "$BACKUP" ] && [ -f "$BACKUP" ]; then
  BACKUP="$(cd "$(dirname "$BACKUP")" && pwd)/$(basename "$BACKUP")"
fi

DIR="$(cd "$(dirname "$MAIN")" && pwd)"
STEM="$(basename "${MAIN%.tex}")"
cd "$DIR" || exit 2
FAIL=0
TMP_LOG="$(mktemp /tmp/icme_verify_latexmk.XXXXXX.log)"
TMP_LAYOUT="$(mktemp /tmp/icme_verify_layout.XXXXXX.txt)"
trap 'rm -f "$TMP_LOG" "$TMP_LAYOUT"' EXIT

echo "== 1. build ($STEM.tex)"
latexmk -pdf -interaction=nonstopmode "$STEM.tex" >"$TMP_LOG" 2>&1
if [ $? -ne 0 ]; then
  echo "!! latexmk failed (last 20 lines of log):"
  tail -n 20 "$TMP_LOG"
  FAIL=1
fi
if [ -f "$STEM.blg" ] && grep -q "You're missing\|I found no\|Warning--" "$STEM.blg"; then
  echo "!! BibTeX reported problems in $STEM.blg:"
  grep "You're missing\|I found no\|Warning--" "$STEM.blg" | head -8
  FAIL=1
fi

echo "== 2. layout & format compliance ($TRACK, limit ${EFF_TP}p)"
python3 "$HERE/measure_layout.py" "$STEM.pdf" "${LAYOUT_ARGS[@]}" | tee "$TMP_LAYOUT"
grep -q '^!! ' "$TMP_LAYOUT" && FAIL=1

echo "== 3. review mode & anonymity ($MODE)"
python3 "$HERE/check_anonymity.py" "$STEM.pdf" --main "$STEM.tex" --mode "$MODE" --target-pages "$EFF_TP"
[ $? -ne 0 ] && FAIL=1

echo "== 4. short last lines (runts)"
python3 "$HERE/find_runts.py" "$STEM.pdf" --main "$STEM.tex"
[ $? -ne 0 ] && FAIL=1

echo "== 5. citations & bibliography"
python3 "$HERE/check_citations.py" --main "$STEM.tex" --quiet-contexts
[ $? -ne 0 ] && FAIL=1

if [ -n "$BACKUP" ]; then
  echo "== 6. numeric preservation vs $BACKUP"
  python3 "$HERE/diff_numbers.py" "$BACKUP" "$STEM.pdf" --pages "$EFF_TP"
fi

echo
if [ "$FAIL" -eq 0 ]; then
  echo "ALL ICME 2027 GATES PASSED"
else
  echo "SOME GATES FAILED (inspect '!! ' lines and runt/citation reports above)"
fi
exit $FAIL
