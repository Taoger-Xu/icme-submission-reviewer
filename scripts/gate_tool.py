#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Jintao Xu (github.com/Taoger-Xu)
# Source: https://github.com/Taoger-Xu/icme-submission-reviewer
"""Manage manual gate sign-offs, oral advisor approval, and SHA-256 pre-upload verification.

Subcommands:
  1. set-gate : unlock BLOCKED manual gates (G4 headroom confirmation, G5 visual review,
                G6 claim-evidence & manual citation verification). Refuses to override
                any locked deterministic FAIL gate!
  2. approve  : record explicit oral advisor approval once G0-G7 are all PASS and every
                tracked file hash matches the audited manifest. Emits FINAL_APPROVAL.md
                and FINAL_APPROVED.png.
  3. verify   : run immediately before uploading to Microsoft CMT; fails non-zero if
                any gate is not PASS, advisor approval is missing, or any .tex/.bib/.pdf/.zip
                file changed by even 1 byte after approval.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from audit import render_dashboard_png


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_state(audit_dir: Path) -> tuple[Path, dict]:
    sp = audit_dir / "GATE_STATE.json"
    if not sp.exists():
        raise SystemExit(f"GATE_STATE.json not found in {audit_dir} (run `audit.py --mode release` first).")
    return sp, json.loads(sp.read_text(encoding="utf-8"))


def changed_manifest_files(state: dict) -> list[str]:
    changed: list[str] = []
    for raw_path, expected_hash in state.get("manifest", {}).items():
        p = Path(raw_path)
        if not p.exists() or sha256_file(p) != expected_hash:
            changed.append(raw_path)
    return changed


def snapshot_history(audit_dir: Path, files: list[Path]) -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    snap = audit_dir / "history" / stamp
    snap.mkdir(parents=True, exist_ok=False)
    for f in files:
        if f.exists():
            shutil.copy2(f, snap / f.name)
    return snap


def atomic_write(target: Path, content: str) -> None:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    tmp = target.with_name(f"{target.stem}.tmp-{stamp}{target.suffix}")
    with tmp.open("x", encoding="utf-8") as fh:
        fh.write(content)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, target)
    if target.read_text(encoding="utf-8") != content:
        raise SystemExit(f"Atomic write verification failed on {target}")


def save_state(state_path: Path, state: dict) -> None:
    payload = json.dumps(state, indent=2, ensure_ascii=False) + "\n"
    json.loads(payload)
    atomic_write(state_path, payload)


def validate_manual_evidence(gate: str, evidence_file: Path | None, state: dict) -> str:
    if not evidence_file or not evidence_file.exists():
        raise SystemExit(f"{gate} requires `--evidence-file` pointing to the completed JSON in `manual/`.")
    try:
        data = json.loads(evidence_file.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Invalid JSON in {evidence_file}: {exc}")

    reviewer = (data.get("reviewer") or "").strip()
    reviewed_at = (data.get("reviewed_at") or "").strip()
    if not reviewer or not reviewed_at:
        raise SystemExit(f"{gate} evidence JSON must specify non-empty `reviewer` and `reviewed_at`.")

    if gate == "G5":
        items = data.get("items")
        if not isinstance(items, list) or not items:
            raise SystemExit("G5 JSON must include a non-empty `items` list.")
        for it in items:
            if (it.get("status") or "").strip().lower() not in {"pass", "not_applicable"} or not (it.get("evidence") or "").strip():
                raise SystemExit(f"G5 item `{it.get('id')}` must have status `pass` (or `not_applicable`) and non-empty `evidence`.")
    elif gate == "G6":
        claims = data.get("claims")
        if not isinstance(claims, list) or not claims:
            raise SystemExit("G6 JSON must include a non-empty `claims` list.")
        for cl in claims:
            if not (cl.get("claim") or "").strip() or not (cl.get("evidence") or "").strip():
                raise SystemExit("Every G6 claim entry must specify non-empty `claim` and supporting `evidence`.")
            if (cl.get("status") or "").strip().lower() != "supported":
                raise SystemExit(f"G6 cannot PASS while claim `{cl.get('claim')[:40]}` is not marked `supported`.")
        unresolved = set(state.get("citation_audit", {}).get("unresolved_keys", []))
        if unresolved:
            resolved = {
                row.get("key")
                for row in data.get("citations", [])
                if row.get("status") in {"manual_verified", "corrected"} and (row.get("evidence") or "").strip()
            }
            missing = sorted(unresolved - resolved)
            if missing:
                raise SystemExit(f"G6 cannot PASS until all UNVERIFIED citations have manual evidence: {missing}")
    return reviewer


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_set = sub.add_parser("set-gate", help="Record manual verification for a BLOCKED gate")
    p_set.add_argument("--audit-dir", required=True, type=Path)
    p_set.add_argument("--gate", required=True, choices=[f"G{i}" for i in range(8)])
    p_set.add_argument("--status", required=True, choices=["PASS", "FAIL", "BLOCKED"])
    p_set.add_argument("--evidence", required=True)
    p_set.add_argument("--evidence-file", type=Path, help="Required JSON evidence file for G5 and G6")

    p_app = sub.add_parser("approve", help="Record oral advisor approval after G0-G7 all PASS")
    p_app.add_argument("--audit-dir", required=True, type=Path)
    p_app.add_argument("--approver", required=True, help="Advisor's full name")
    p_app.add_argument("--confirmation", required=True, help="Recorded oral approval summary")

    p_ver = sub.add_parser("verify", help="Verify all gates PASS, advisor approved, and zero file hashes changed")
    p_ver.add_argument("--audit-dir", required=True, type=Path)

    args = ap.parse_args()
    audit_dir = args.audit_dir.resolve()
    state_path, state = load_state(audit_dir)

    if args.cmd == "set-gate":
        cur = state["gates"][args.gate]
        if args.status == "PASS" and cur.get("locked"):
            raise SystemExit(f"Cannot set {args.gate} to PASS: deterministic failure `{cur['reason']}` is locked. Fix the manuscript and rerun `audit.py --mode release`.")
        changed = changed_manifest_files(state)
        if changed:
            raise SystemExit(f"Tracked files changed since audit: {changed}. Rerun `audit.py --mode release` first.")

        rec = {
            "status": args.status,
            "reason": args.evidence,
            "locked": False,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        if args.gate in {"G5", "G6"} and args.status == "PASS":
            reviewer = validate_manual_evidence(args.gate, args.evidence_file, state)
            rec["reviewer"] = reviewer
            rec["evidence_file"] = str(args.evidence_file.resolve())

        snapshot_history(audit_dir, [state_path, *( [args.evidence_file] if args.evidence_file else [] )])
        state["gates"][args.gate] = rec
        # Any gate change invalidates prior approval
        state["approval"] = None
        final_png = audit_dir / "FINAL_APPROVED.png"
        if final_png.exists():
            final_png.unlink()
        save_state(state_path, state)

        all_pass = all(d["status"] == "PASS" for d in state["gates"].values())
        banner = "AWAITING ADVISOR APPROVAL (ALL GATES PASS)" if all_pass else "NOT READY (UNRESOLVED GATES)"
        render_dashboard_png(audit_dir / "GATE_DASHBOARD.png", f"ICME 2027 GATE DASHBOARD ({state.get('track', 'regular').upper()})", state["gates"], banner)
        print(f"Updated {args.gate} -> {args.status}. All gates PASS: {all_pass}")
        return 0

    if args.cmd == "approve":
        not_pass = [g for g, d in state["gates"].items() if d["status"] != "PASS"]
        if not_pass:
            raise SystemExit(f"Cannot record advisor approval; non-PASS gates remain: {not_pass}")
        changed = changed_manifest_files(state)
        if changed:
            raise SystemExit(f"Cannot approve; tracked files were modified after the audit: {changed}")

        now_iso = datetime.now(timezone.utc).isoformat()
        snapshot_history(audit_dir, [state_path, audit_dir / "APPROVAL_PACKET.md"])
        state["approval"] = {
            "status": "APPROVED",
            "mode": "oral approval, self-recorded",
            "approver": args.approver.strip(),
            "confirmation": args.confirmation.strip(),
            "approved_at": now_iso,
        }
        save_state(state_path, state)

        md = [
            "# ICME 2027 Final Advisor Approval Record",
            "",
            f"- **Status**: `APPROVED FOR CMT UPLOAD` (oral approval, self-recorded)",
            f"- **Track**: {state.get('venue')}",
            f"- **Approver**: {args.approver.strip()}",
            f"- **Recorded at (UTC)**: {now_iso}",
            f"- **Confirmation note**: {args.confirmation.strip()}",
            "",
            "## Locked SHA-256 Submission Manifest",
            "",
        ]
        for path_str, h_val in state["manifest"].items():
            md.append(f"- `{path_str}`: `{h_val}`")
        md += ["", "*Any 1-byte edit to any file above invalidates this approval and requires a fresh release audit.*"]
        atomic_write(audit_dir / "FINAL_APPROVAL.md", "\n".join(md) + "\n")
        render_dashboard_png(
            audit_dir / "FINAL_APPROVED.png",
            f"ICME 2027 FINAL APPROVED ({state.get('track', 'regular').upper()})",
            state["gates"],
            f"APPROVED BY {args.approver.strip()}",
        )
        print(f"FINAL_APPROVED recorded for {args.approver.strip()} ({len(state['manifest'])} files hash-locked).")
        return 0

    if args.cmd == "verify":
        not_pass = [g for g, d in state["gates"].items() if d["status"] != "PASS"]
        if not_pass:
            print(f"!! VERIFY FAILED: non-PASS gates: {not_pass}")
            return 1
        app = state.get("approval") or {}
        if app.get("status") != "APPROVED":
            print("!! VERIFY FAILED: advisor approval has not been recorded (`gate_tool.py approve`).")
            return 1
        changed = changed_manifest_files(state)
        if changed:
            print(f"!! VERIFY FAILED: tracked file(s) modified after approval (hashes invalidated): {changed}")
            return 1
        has_token = (audit_dir / "FINAL_APPROVED.png").exists() or (audit_dir / "FINAL_APPROVED.txt").exists()
        if not has_token:
            print("!! VERIFY FAILED: FINAL_APPROVED token artifact missing.")
            return 1
        print(f"OK: APPROVED FOR ICME 2027 SUBMISSION (approver: {app.get('approver')}, {len(state['manifest'])} files verified intact).")
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
