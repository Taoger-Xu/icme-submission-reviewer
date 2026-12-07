#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Jintao Xu (github.com/Taoger-Xu)
# Source: https://github.com/Taoger-Xu/icme-submission-reviewer
"""Read-only ICME 2027 audit engine: Quick daily self-check and Release G0-G7 Gatekeeper.

Modes:
  * quick (default): fast offline check of active .tex, .bib, and compiled .pdf.
    Writes QUICK_REPORT.md (capped at the top 5 highest-priority actions) and
    FINDINGS.json. Does not create Gate or approval artifacts.
  * release: full pre-submission Gatekeeper (G0-G7). Compiles an isolated copy
    with latexmk, checks PDF text fingerprint parity, verifies cited references
    online via Crossref/arXiv, scans supplemental .zip size & internal anonymity,
    renders page PNG screenshots, and prepares GATE_DASHBOARD.png, APPROVAL_PACKET.md,
    and manual G5/G6 JSON templates for advisor sign-off via gate_tool.py.

Never modifies manuscript files. For layout condensation edits, use Phase 0/A/B
with measure_layout.py and verify_all.sh during student self-check first.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
from datetime import datetime
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from check_anonymity import GRANT_PDF_RE, INST_RE, SELF_CITE_PATTERNS, URL_LEAK_RE, inspect_tex
from measure_layout import MM, analyze_headings, is_footer_pagenum, lines_of, log_counts, blg_warnings, ordered_column_text
from online_citations import (
    collect_active_tex,
    discover_bib_paths,
    offline_citation_audit,
    verify_citations_online,
)

TRACK_PROFILES = {
    "regular": {"target_pages": 6, "double_blind": True, "supp_max_mb": 20.0, "pdf_max_mb": 20.0,
                "label": "ICME 2027 Regular & Special Session (<=6p all-inclusive, Double-Blind)"},
    "demo": {"target_pages": 2, "double_blind": False, "supp_max_mb": 100.0, "pdf_max_mb": 20.0,
             "label": "ICME 2027 Demonstration Track (<=2p all-inclusive, Single-Blind)"},
    "rebuttal": {"target_pages": 1, "double_blind": True, "supp_max_mb": 0.0, "pdf_max_mb": 10.0,
                 "label": "ICME 2027 Author Rebuttal (<=1p, Double-Blind)"},
}

OFFICIAL_SOURCES = [
    "https://2027.ieeeicme.org/events/icme-2027",
    "https://2027.ieeeicme.org/authors/initial-author-instructions",
    "https://www.overleaf.com/latex/templates/ieee-signal-processing-society-conference-and-workshop-template/xdqvgfmfghwj",
]

EXCLUDED_DIRS = {".git", ".venv", "venv", "review", "build", "out", "backup", "__pycache__", "node_modules"}

# Note: hyperref and cleveref ARE permitted (and built into ieeeconf.cls v1.1).
FORBIDDEN_PACKAGES = {"geometry", "fullpage", "savetrees", "titlesec", "multicol", "vmargin", "anysize"}

OVERCLAIM_PATTERNS = [
    (r"\bthe\s+first\s+to\b", "Unqualified 'the first to' claim"),
    (r"\boutperforms?\s+all\b", "Unqualified 'outperforms all' claim"),
    (r"\bwe\s+solve\b", "Unqualified 'we solve' claim"),
    (r"\bconsistently\s+outperforms?\s+(?:all|existing|state-of-the-art)\b", "Sweeping universal superiority claim"),
]

HYPE_WORDS = [
    "revolutionary", "unprecedented", "transformative", "groundbreaking",
    "pave the way", "paradigm shift",
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def add_finding(
    findings: list[dict],
    gate: str,
    severity: str,
    rule: str,
    evidence: str,
    minimum_fix: str,
    source: str = "icme2027",
    gate_effect: str | None = None,
) -> None:
    if gate_effect is None:
        gate_effect = "BLOCK" if severity == "BLOCKED" else "FAIL" if severity in {"CRITICAL", "MAJOR"} else "NONE"
    findings.append({
        "gate": gate,
        "severity": severity,
        "source": source,
        "rule": rule,
        "evidence": evidence[:800],
        "minimum_fix": minimum_fix,
        "gate_effect": gate_effect,
    })


def locate_inputs(input_path: Path, main_name: str | None) -> tuple[Path | None, Path | None, list[Path]]:
    if input_path.is_file() and input_path.suffix.lower() == ".pdf":
        return None, input_path.resolve(), [input_path.resolve()]
    if not input_path.is_dir():
        raise FileNotFoundError(f"Input path not found: {input_path}")

    tex_files = sorted(
        p for p in input_path.rglob("*.tex")
        if not any(part in EXCLUDED_DIRS for part in p.parts)
    )
    main_tex: Path | None = None
    if main_name:
        cand = input_path / main_name
        main_tex = cand.resolve() if cand.exists() else None
    elif (input_path / "main.tex").exists():
        main_tex = (input_path / "main.tex").resolve()
    else:
        for cand in tex_files:
            txt = cand.read_text(encoding="utf-8", errors="replace")
            if "\\documentclass" in txt:
                main_tex = cand.resolve()
                break
        if not main_tex and tex_files:
            main_tex = tex_files[0].resolve()

    pdf_path: Path | None = None
    if main_tex and main_tex.with_suffix(".pdf").exists():
        pdf_path = main_tex.with_suffix(".pdf").resolve()
    elif (input_path / "main.pdf").exists():
        pdf_path = (input_path / "main.pdf").resolve()
    else:
        top_pdfs = sorted(p.resolve() for p in input_path.glob("*.pdf") if p.is_file())
        if len(top_pdfs) == 1:
            pdf_path = top_pdfs[0]

    bib_files = sorted(
        p.resolve() for p in input_path.rglob("*.bib")
        if not any(part in EXCLUDED_DIRS for part in p.parts)
    )
    tracked = list(dict.fromkeys([*(p.resolve() for p in tex_files), *bib_files, *([pdf_path] if pdf_path else [])]))
    return main_tex, pdf_path, tracked


def check_tex_source(
    active_src: str,
    main_tex: Path | None,
    track: str,
    double_blind: bool,
    allow_9pt: bool,
    allow_legacy_spconf: bool,
    findings: list[dict],
) -> dict | None:
    if not active_src or not main_tex:
        return None
    tex_info = inspect_tex(str(main_tex))
    cls = tex_info["documentclass"]
    opts = tex_info["class_options"]

    if track != "rebuttal":
        if re.search(r"\\usepackage(?:\[[^\]]*\])?\{spconf\}", active_src) and not allow_legacy_spconf:
            add_finding(
                findings, "G1", "CRITICAL", "Legacy spconf.sty template",
                "Found `\\usepackage{spconf}`; ICME 2027 points to the IEEE SPS `ieeeconf.cls` v1.1 template.",
                "Migrate to `\\documentclass[doubleanonymous]{ieeeconf}` (or pass `--allow-legacy-spconf` if a workshop mandates spconf).",
            )
        elif cls == "ieeeconf":
            if "9pt" in opts and not allow_9pt:
                add_finding(
                    findings, "G2", "CRITICAL", "Unauthorized 9pt class option",
                    f"`ieeeconf` loaded with `{opts}`; default is 10pt and 9pt is allowed only if explicitly permitted.",
                    "Remove `9pt` from `\\documentclass` and condense with compliant layout levers (or pass `--allow-9pt` if permitted).",
                )
            if double_blind and "doubleanonymous" not in opts:
                add_finding(
                    findings, "G3", "CRITICAL", "Missing doubleanonymous option",
                    f"`\\documentclass[{','.join(opts)}]{{ieeeconf}}` lacks `doubleanonymous`.",
                    "Use `\\documentclass[doubleanonymous]{ieeeconf}` for Regular/Special Session review submissions.",
                )

    for pkg in sorted(FORBIDDEN_PACKAGES):
        if re.search(r"\\usepackage(?:\[[^\]]*\])?\{" + re.escape(pkg) + r"\}", active_src):
            add_finding(
                findings, "G1", "CRITICAL", "Forbidden layout-altering package",
                f"Found `\\usepackage{{{pkg}}}` in active LaTeX source.",
                f"Remove `{pkg}`; `ieeeconf.cls` forbids modifying margins, page geometry, or heading classes.",
            )

    if re.search(r"\\(?:vspace|vskip)\s*\*?\s*\{\s*-", active_src) or re.search(r"\\vskip\s*-\d", active_src):
        add_finding(
            findings, "G1", "CRITICAL", "Negative vertical spacing",
            "Found negative `\\vspace{-...}` or `\\vskip -...` in active source.",
            "Remove negative vertical spacing hacks; use `microtype`, figure bbox cropping, or table tightening instead.",
        )

    if re.search(r"\\resizebox\s*\{[^}]*\}\s*\{[^}]*\}\s*\{\s*\\begin\{tabular", active_src, re.S):
        add_finding(
            findings, "G1", "CRITICAL", "Table wrapped in \\resizebox",
            "Found `\\resizebox{...}{...}{\\begin{tabular}...}` which scales table fonts arbitrarily below 8pt.",
            "Remove `\\resizebox`; format tables at native 8pt with `booktabs`, `siunitx` (`tight-spacing=true`), and `\\tabcolsep`.",
        )

    if re.search(r"\\includegraphics\s*\[[^\]]*(?:trim\s*=|clip\b)", active_src):
        add_finding(
            findings, "G1", "BLOCKED", "In-LaTeX trim/clip on figure",
            "Found `trim=` or `clip` inside `\\includegraphics[...]`.",
            "Crop figure whitespace externally (`pdfcrop` or figure script) or visually confirm in G5 that no axis labels are clipped.",
            gate_effect="BLOCK",
        )

    # Strip figure environments before checking \tiny in prose/tables
    no_figs = re.sub(r"\\begin\{figure\*?\}.*?\\end\{figure\*?\}", "", active_src, flags=re.S)
    if re.search(r"\\tiny\b", no_figs):
        add_finding(
            findings, "G2", "CRITICAL", "Forbidden \\tiny font size",
            "Found `\\tiny` (~5pt) outside figures.",
            "Use `ieeeconf.cls` native 8pt tables/captions (or at minimum `\\scriptsize` 7pt inside wide table cells if legible).",
        )

    # ICME / ieeeconf.cls caption placement: figure captions BELOW, table captions ABOVE!
    for fenv in ("figure", "figure*"):
        for blk in re.findall(r"\\begin\{" + re.escape(fenv) + r"\}.*?\\end\{" + re.escape(fenv) + r"\}", active_src, flags=re.S):
            c_pos = blk.find("\\caption")
            g_pos = blk.find("\\includegraphics")
            if 0 <= c_pos < g_pos:
                add_finding(
                    findings, "G2", "CRITICAL", "Figure caption must be below figure",
                    f"In `{fenv}`, `\\caption` appears before `\\includegraphics`.",
                    "Place `\\caption` below the figure (`ieeeconf.cls` Section 6 requirement).",
                )
    for tenv in ("table", "table*"):
        for blk in re.findall(r"\\begin\{" + re.escape(tenv) + r"\}.*?\\end\{" + re.escape(tenv) + r"\}", active_src, flags=re.S):
            c_pos = blk.find("\\caption")
            tab_m = re.search(r"\\begin\{tabular[x*]?\}", blk)
            if c_pos >= 0 and tab_m and c_pos > tab_m.start():
                add_finding(
                    findings, "G2", "CRITICAL", "Table caption must be above table",
                    f"In `{tenv}`, `\\caption` appears after `\\begin{{tabular}}`.",
                    "Place `\\caption` above the table (`ieeeconf.cls` Section 7 requirement).",
                )

    if re.search(r"\\bibliography\{[^}]+\}.*?\\appendix\b", active_src, flags=re.S):
        add_finding(
            findings, "G4", "MINOR", "In-PDF appendix counts toward 6-page ceiling",
            "Found `\\appendix` after `\\bibliography`; ICME 2027 includes all main-PDF pages in the 6-page limit.",
            "Move extended proofs/ablations to the <=20 MB anonymized supplemental `.zip` if page budget is tight.",
            gate_effect="NONE",
        )

    # Double-blind source leaks
    if double_blind:
        for fn in tex_info["unguarded_ack_headings"]:
            add_finding(
                findings, "G3", "CRITICAL", "Unhidden Acknowledgments heading",
                f"`{fn}` uses manual `\\section*{{Acknowledgments}}`, which `[doubleanonymous]` will NOT hide.",
                "Wrap acknowledgments in `\\begin{acknowledgments}...\\end{acknowledgments}`.",
            )
        for fn, snip in tex_info["body_grant_footnotes"]:
            add_finding(
                findings, "G3", "CRITICAL", "Unhidden funding footnote in body",
                f"`{fn}` places funding disclosure in body `\\footnote`: `{snip}`.",
                "Move sponsor acknowledgments into `\\addauthor{...\\thanks{...}}` so `[doubleanonymous]` suppresses it.",
            )
        for fn, u in tex_info["tex_url_leaks"]:
            add_finding(
                findings, "G3", "CRITICAL", "Non-anonymous repository URL",
                f"`{fn}` links to `{u}`.",
                "Use `https://anonymous.4open.science/...` or bundle code inside the anonymized supplemental `.zip`.",
            )
        for fn, label, ctx in tex_info["tex_self_cites"]:
            add_finding(
                findings, "G3", "CRITICAL", "First-person self-citation",
                f"`{fn}` ({label}): `...{ctx}...`",
                "Cite your prior published papers in the third person ('As shown by Author et al. [n]...').",
            )

    # Claim & hype tone checks
    lower_src = active_src.lower()
    for pat, desc in OVERCLAIM_PATTERNS:
        m = re.search(pat, lower_src)
        if m:
            snip = " ".join(active_src[max(0, m.start() - 30):min(len(active_src), m.end() + 40)].split())
            add_finding(
                findings, "G6", "MAJOR", "Potential unqualified overclaim",
                f"{desc}: `...{snip}...`",
                "Specify the exact benchmark, backbone scale, or evaluation setting, and map the supporting table in G6.",
                source="claim-discipline",
                gate_effect="BLOCK",
            )
    for hw in HYPE_WORDS:
        if hw in lower_src:
            add_finding(
                findings, "G6", "MINOR", "AI/promotional hype vocabulary",
                f"Found promotional phrase `{hw}` in active source.",
                "Prefer neutral, measurable verbs (`reduces`, `improves`, `achieves`, `measures`).",
                source="style-guidance",
                gate_effect="NONE",
            )

    return tex_info


def pdf_normalized_fingerprint(pdf_path: Path) -> str | None:
    try:
        import fitz
        doc = fitz.open(str(pdf_path))
        txt = "\n".join(ordered_column_text(doc))
        norm = re.sub(r"\s+", " ", txt).strip()
        return hashlib.sha256(norm.encode("utf-8")).hexdigest()
    except Exception:
        return None


def compile_isolated(
    project_dir: Path,
    main_tex: Path | None,
    supplied_pdf: Path | None,
    build_dir: Path,
    findings: list[dict],
) -> bool:
    if not main_tex:
        return False
    latexmk = shutil.which("latexmk")
    if not latexmk:
        add_finding(
            findings, "G1", "BLOCKED", "latexmk unavailable for isolated build",
            "`latexmk` is not on PATH.",
            "Install TeX Live / MacTeX (`latexmk`) and rerun `--mode release`.",
        )
        return False

    build_dir.mkdir(parents=True, exist_ok=True)
    sandbox = build_dir / "paper"
    ignore_pats = [
        ".git", ".venv", "venv", "review", "build", "out", "backup", "__pycache__",
        "*.aux", "*.log", "*.bbl", "*.blg", "*.fls", "*.fdb_latexmk", "*.synctex.gz",
    ]
    try:
        rel_out = build_dir.resolve().relative_to(project_dir.resolve())
        if rel_out.parts:
            ignore_pats.append(rel_out.parts[0])
    except ValueError:
        pass

    shutil.copytree(project_dir, sandbox, ignore=shutil.ignore_patterns(*ignore_pats))
    rel_main = main_tex.resolve().relative_to(project_dir.resolve())
    proc = subprocess.run(
        [latexmk, "-pdf", "-interaction=nonstopmode", "-halt-on-error", str(rel_main)],
        cwd=sandbox, capture_output=True, text=True, check=False,
    )
    (build_dir / "latexmk.log").write_text(proc.stdout + "\n" + proc.stderr, encoding="utf-8")
    if proc.returncode != 0:
        tail = (proc.stdout + "\n" + proc.stderr)[-900:]
        add_finding(
            findings, "G1", "CRITICAL", "Isolated LaTeX build failed",
            f"`latexmk` exited {proc.returncode}: {tail}",
            "Fix LaTeX/BibTeX compilation errors and rerun the release audit.",
        )
        return False

    blg_file = (sandbox / rel_main).with_suffix(".blg")
    bw = blg_warnings(str(blg_file))
    if bw:
        add_finding(
            findings, "G1", "CRITICAL", "BibTeX .blg warnings/errors",
            f"BibTeX reported {bw} warning/error(s) in `{blg_file.name}`.",
            "Inspect `.blg` for missing fields or `%` comments inside `@entry{...}`.",
        )
        return False

    built_pdf = (sandbox / rel_main).with_suffix(".pdf")
    if supplied_pdf and built_pdf.exists():
        fp_sup = pdf_normalized_fingerprint(supplied_pdf)
        fp_blt = pdf_normalized_fingerprint(built_pdf)
        if fp_sup and fp_blt and fp_sup != fp_blt:
            add_finding(
                findings, "G1", "CRITICAL", "Stale PDF vs. LaTeX source mismatch",
                f"`{supplied_pdf.name}` text does not match a fresh compile of `{main_tex.name}`.",
                "Rebuild `main.pdf` from current source before running the release audit.",
            )
            return False
    return True


def parse_pdffonts_table(pdf_path: Path, doc=None) -> list[dict]:
    if shutil.which("pdffonts"):
        proc = subprocess.run(["pdffonts", str(pdf_path)], capture_output=True, text=True, check=False)
        lines = proc.stdout.splitlines()
        if proc.returncode == 0 and len(lines) >= 3:
            hdr = lines[0]
            cols = ("name", "type", "encoding", "emb", "sub", "uni", "object ID")
            pos = [hdr.find(c) for c in cols]
            if not any(p < 0 for p in pos):
                rows: list[dict] = []
                for raw in lines[2:]:
                    if not raw.strip():
                        continue
                    pad = raw + " " * max(0, len(hdr) - len(raw))
                    vals = [
                        pad[pos[i]:pos[i + 1]].strip() if i + 1 < len(pos) else pad[pos[i]:].strip()
                        for i in range(len(pos))
                    ]
                    rows.append({
                        "name": vals[0], "type": vals[1], "encoding": vals[2],
                        "emb": vals[3].lower(), "sub": vals[4].lower(), "raw": raw.strip(),
                    })
                return rows

    # Native PyMuPDF font inspection fallback when poppler pdffonts is not installed
    rows = []
    if doc is not None:
        seen = set()
        for pno in range(len(doc)):
            for f in doc.get_page_fonts(pno, full=True):
                xref, ext, ftype, basefont, name, enc, *_ = f
                if xref in seen:
                    continue
                seen.add(xref)
                emb = "no" if (ext or "n/a") == "n/a" and "type3" not in (ftype or "").lower() else "yes"
                t_str = "Type 3" if "type3" in (ftype or "").lower() else (ftype or "Type1")
                rows.append({
                    "name": basefont or name or f"xref-{xref}",
                    "type": t_str,
                    "encoding": enc or "",
                    "emb": emb,
                    "sub": "yes" if "+" in (basefont or "") else "no",
                    "raw": f"{basefont} ({t_str}, enc={enc}, ext={ext})",
                })
    return rows


def check_pdf_and_visuals(
    pdf_path: Path | None,
    out_dir: Path,
    profile: dict,
    allow_9pt: bool,
    identity_terms: list[str],
    tex_info: dict | None,
    release_mode: bool,
    findings: list[dict],
) -> dict:
    res = {"pdf": str(pdf_path) if pdf_path else None, "pages": None, "screenshots": [], "last_page_slack_mm": None}
    if not pdf_path or not pdf_path.exists():
        add_finding(
            findings, "G2", "BLOCKED", "Missing compiled PDF",
            "No compiled PDF found for inspection.",
            "Compile `main.tex` to `main.pdf` and rerun.",
        )
        return res

    try:
        import fitz
    except ImportError:
        add_finding(findings, "G2", "BLOCKED", "PyMuPDF missing", "`fitz` is not installed.", "Run `pip install pymupdf>=1.24`.")
        return res

    doc = fitz.open(str(pdf_path))
    res["pages"] = len(doc)
    target_pages = profile["target_pages"]
    double_blind = profile["double_blind"]
    min_body_pt = 9.0 if allow_9pt else 10.0

    file_mb = os.path.getsize(pdf_path) / (1024.0 * 1024.0)
    if file_mb > profile["pdf_max_mb"]:
        add_finding(
            findings, "G2", "CRITICAL", "PDF exceeds file-size limit",
            f"PDF is {file_mb:.2f} MB (limit {profile['pdf_max_mb']} MB).",
            "Downsample high-res raster images to 300-600 DPI at column width while keeping vector diagrams.",
        )

    w_pt, h_pt = doc[0].rect.width, doc[0].rect.height
    if abs(w_pt - 612.0) > 1.5 or abs(h_pt - 792.0) > 1.5:
        add_finding(
            findings, "G2", "CRITICAL", "Non-US-Letter page size",
            f"PDF page size is {w_pt:.1f} x {h_pt:.1f} pt (expected 612 x 792 pt US Letter).",
            "Compile with the unmodified `ieeeconf.cls` US Letter template.",
        )

    if len(doc) > target_pages:
        add_finding(
            findings, "G2", "CRITICAL", "Page limit exceeded",
            f"PDF has {len(doc)} pages; track ceiling is {target_pages} pages (all-inclusive).",
            "Use Phase A/B lossless condensation (`measure_layout.py` + `compression.md`) to fit within the page limit.",
        )

    mid = w_pt * MM / 2.0
    page_h_mm = h_pt * MM
    all_lines = []
    cols = []
    for pi, p in enumerate(doc):
        ls_raw = lines_of(p, strip_lineno=True)
        for l in ls_raw:
            if is_footer_pagenum(l, page_h_mm):
                add_finding(
                    findings, "G2", "CRITICAL", "Forbidden page number printed",
                    f"Page {pi + 1} prints footer page number `{l['text'].strip()}`.",
                    "Remove `\\pagestyle` / page numbering; `ieeeconf.cls` forbids pagination.",
                )
                break
        ls = [l for l in ls_raw if not is_footer_pagenum(l, page_h_mm)]
        all_lines.append(ls)
        L = [l["y1"] for l in ls if (l["x0"] + l["x1"]) / 2.0 < mid]
        Rr = [l["y1"] for l in ls if (l["x0"] + l["x1"]) / 2.0 >= mid]
        cols.append((max(L) if L else 17.0, max(Rr) if Rr else 17.0))

    # Headings, body font & orphan subsections
    hs = analyze_headings(doc)
    body_pt = hs["body_pt"] or 10.0
    if body_pt < min_body_pt - 0.15:
        add_finding(
            findings, "G2", "CRITICAL", "Body font below minimum",
            f"Detected primary body font `{body_pt} pt` (required >= {min_body_pt} pt).",
            "Restore 10pt default body font in `ieeeconf.cls`.",
        )
    if hs["orphan_subsections"]:
        add_finding(
            findings, "G2", "CRITICAL", "Orphan subsection (X.1 without X.2)",
            f"Found unique subsection(s) `{hs['orphan_subsections']}` inside parent section.",
            "`ieeeconf.cls` Section 5.2 forbids a unique subsection; add a second subsection or merge heading.",
        )
    if hs["count"] and (hs["extra_above_pt"] < 4.3 or hs["extra_below_pt"] < 3.0):
        add_finding(
            findings, "G2", "CRITICAL", "Section heading spacing compressed below class floor",
            f"Median major-heading extra white is {hs['extra_above_pt']} pt above / {hs['extra_below_pt']} pt below (floor 4.5 / 3.2 pt).",
            "Remove `\\@startsection` or negative `\\vspace` overrides around headings.",
        )

    # Abstract word count & float order
    texts = ordered_column_text(doc)
    full_ordered = "\n".join(texts)
    ref_matches = list(re.finditer(r"(?m)^\s*(?:\d+\.?\s+|[IVX]+\.?\s+)?(?:REFERENCES|References)\s*$", full_ordered))
    body_upto_refs = full_ordered[:ref_matches[-1].start()] if ref_matches else full_ordered

    seq = []
    for m in re.finditer(r"\b(Figs?|Figures?|Tables?|Tabs?)\.?\s*(\d+)", body_upto_refs):
        tag = ("F" if m.group(1).lower().startswith("fig") else "T") + m.group(2)
        if tag not in seq:
            seq.append(tag)
    f_nums = [int(s[1:]) for s in seq if s[0] == "F"]
    t_nums = [int(s[1:]) for s in seq if s[0] == "T"]
    if f_nums != sorted(f_nums) or t_nums != sorted(t_nums):
        add_finding(
            findings, "G2", "MAJOR", "Out-of-order float first citation",
            f"First-citation sequence in prose is `{seq}`.",
            "Declare each figure/table in `.tex` in the order it is first referenced in prose.",
        )

    # Abstract word check on page 1
    p1_left = sorted([l for l in all_lines[0] if (l["x0"] + l["x1"]) / 2.0 < mid], key=lambda l: (l["y0"], l["x0"]))
    merged_p1 = []
    for l in p1_left:
        if merged_p1 and abs(l["y0"] - merged_p1[-1]["y0"]) < 1.2:
            merged_p1[-1]["text"] += " " + l["text"].strip()
            merged_p1[-1]["y1"] = max(merged_p1[-1]["y1"], l["y1"])
        else:
            merged_p1.append(dict(l, text=l["text"].strip()))
    abs_i = next((i for i, l in enumerate(merged_p1) if re.match(r"^abstract([—\-:\.]|\s*$)", l["text"], re.I)), None)
    if abs_i is not None:
        end_i = next(
            (i for i, l in enumerate(merged_p1)
             if i > abs_i and (re.match(r"^(?:index terms|keywords)\b", l["text"], re.I) or re.match(r"^(?:1\.?|I\.?)\s+[A-Z]", l["text"]))),
            None,
        )
        if end_i is not None:
            inline_abs = not re.fullmatch(r"abstract\.?", merged_p1[abs_i]["text"], re.I)
            ab_lines = merged_p1[abs_i:end_i] if inline_abs else merged_p1[abs_i + 1:end_i]
            ab_clean = re.sub(r"^abstract[—\-:\.\s]+", "", " ".join(x["text"] for x in ab_lines), flags=re.I)
            ab_words = len(re.findall(r"[A-Za-z0-9][A-Za-z0-9\-]*", ab_clean))
            if ab_words > 175:
                add_finding(
                    findings, "G2", "BLOCKED", "Abstract exceeds ~100-150 word guidance",
                    f"Abstract is ~{ab_words} words (ICME guidance is 100-150 words; must also match CMT form).",
                    "Trim or confirm abstract length aligns with CMT submission limits.",
                )

    # Check LaTeX .log next to PDF if available
    lc = log_counts(str(pdf_path.with_suffix(".log")))
    if lc and lc["undefined"] > 0:
        add_finding(
            findings, "G1", "CRITICAL", "Undefined LaTeX references/citations",
            f"`.log` reports {lc['undefined']} undefined reference/citation warning(s).",
            "Resolve all `[?]` / `??` labels and rebuild cleanly.",
        )
    if "[?]" in body_upto_refs:
        add_finding(
            findings, "G1", "CRITICAL", "Unresolved [?] citation mark in PDF",
            "Rendered PDF contains literal `[?]`.",
            "Run full `latexmk -pdf` cycle and fix missing `.bib` keys.",
        )

    # Double-blind PDF checks (G3)
    if double_blind:
        meta = doc.metadata or {}
        author_meta = (meta.get("author") or "").strip()
        if author_meta and author_meta.lower() not in {"anonymous", "anonymous icme submission"}:
            add_finding(
                findings, "G3", "CRITICAL", "Author identity in PDF /Author metadata",
                f"PDF metadata `/Author` = `{author_meta}`.",
                "Compile with `\\documentclass[doubleanonymous]{ieeeconf}` and remove `pdfauthor` overrides.",
            )
        for mk in ("subject", "keywords", "creator", "producer"):
            mv = (meta.get(mk) or "").strip()
            if "@" in mv:
                add_finding(
                    findings, "G3", "CRITICAL", "Email in PDF metadata",
                    f"PDF metadata `{mk}` = `{mv}`.",
                    "Strip email addresses from PDF metadata.",
                )

        # Header zone above Abstract
        if abs_i is not None:
            abs_y = merged_p1[abs_i]["y0"]
            hdr_ls = [l for l in all_lines[0] if l["y1"] < abs_y - 0.8]
            max_sz = max((max(s["size"] for s in l["spans"]) for l in hdr_ls), default=20.0)
            auth_ls = [l for l in hdr_ls if max(s["size"] for s in l["spans"]) < max_sz - 2.5]
            auth_txt = " ".join(l["text"].strip() for l in auth_ls).strip()
            if auth_txt and not re.fullmatch(r"Anonymous\s+ICME\s+Submission\.?", re.sub(r"\s+", " ", auth_txt), re.I):
                if "@" in auth_txt or INST_RE.search(auth_txt) or "anonymous" not in auth_txt.lower():
                    add_finding(
                        findings, "G3", "CRITICAL", "Non-anonymous author/affiliation header in PDF",
                        f"Visible text between Title and Abstract: `{auth_txt[:140]}`.",
                        "Enable `[doubleanonymous]` on `ieeeconf` (or replace with `Anonymous ICME Submission`).",
                    )

        # Watchlist scan (user --identity-term + auto-extracted \addauthor names)
        watchlist = [t for t in identity_terms if t.strip()]
        if tex_info:
            for nm in tex_info["authors"]:
                if len(nm) >= 5 and not re.match(r"^Author\s+[A-Z]$", nm, re.I):
                    watchlist.append(nm)
        meta_blob = " ".join(str(v) for v in meta.values() if v)
        for term in dict.fromkeys(watchlist):
            pat = re.compile(r"\b" + re.escape(term) + r"\b", re.I)
            if pat.search(body_upto_refs) or pat.search(meta_blob):
                add_finding(
                    findings, "G3", "CRITICAL", "Identity term leaked in PDF",
                    f"Matched `{term}` in rendered PDF body or metadata.",
                    "Remove or anonymize all occurrences of author, lab, institution, and grant identifiers.",
                )

        for pat, label in SELF_CITE_PATTERNS:
            m = re.search(pat, body_upto_refs, re.I)
            if m:
                snip = " ".join(body_upto_refs[max(0, m.start() - 20):min(len(body_upto_refs), m.end() + 30)].split())
                add_finding(
                    findings, "G3", "CRITICAL", "First-person self-citation in PDF",
                    f"{label}: `...{snip}...`",
                    "Rewrite prior-work references in the third person.",
                )

        m_grant = GRANT_PDF_RE.search(body_upto_refs)
        if m_grant:
            snip = " ".join(body_upto_refs[max(0, m_grant.start() - 15):min(len(body_upto_refs), m_grant.end() + 35)].split())
            add_finding(
                findings, "G3", "CRITICAL", "Funding/grant disclosure visible in review PDF",
                f"`...{snip}...`",
                "Hide grant acknowledgments until the camera-ready version.",
            )

        for m_u in URL_LEAK_RE.finditer(full_ordered):
            if m_u.group(1).lower() not in {"anonymous", "anon"}:
                add_finding(
                    findings, "G3", "CRITICAL", "Non-anonymous URL in PDF",
                    f"Visible URL `{m_u.group(0)}`.",
                    "Replace with `anonymous.4open.science` or move code into anonymized supplemental `.zip`.",
                )

        # Camera-ready page-7 headroom check (G4)
        if len(doc) == target_pages and target_pages >= 6:
            last_l, last_r = cols[-1]
            slack_mm = round(max(0.0, 253.6 - last_l) + max(0.0, 253.6 - last_r), 1)
            res["last_page_slack_mm"] = slack_mm
            est_need = 36.0
            if tex_info and (tex_info["authors"] or tex_info["affiliations"]):
                a_rows = max(1, (len(tex_info["authors"]) + 3) // 4)
                f_rows = max(1, (len(tex_info["affiliations"]) + 1) // 2)
                ack_l = (tex_info["ack_env_words"] + 8) // 9 + 2 if tex_info["has_ack_env"] else 0
                est_need = round((a_rows * 5.5 + f_rows * 5.2) * 2.0 + (8.0 if tex_info["has_thanks"] else 0.0) + ack_l * 4.22, 1)
            if slack_mm < est_need:
                add_finding(
                    findings, "G4", "BLOCKED", "Tight camera-ready headroom on final page",
                    f"Page {target_pages} has {slack_mm} mm total column slack, while restoring `[cameraready]` authors/affiliations/acknowledgments needs ~{est_need} mm.",
                    "Dry-run `\\documentclass[cameraready]{ieeeconf}` to confirm <=6 pages (then sign off G4 via `gate_tool.py`), or condense ~6-10 more lines now.",
                )

    # Fonts & visual screenshots (G5)
    font_rows = parse_pdffonts_table(pdf_path, doc=doc)
    if font_rows is None and release_mode:
        add_finding(
            findings, "G5", "BLOCKED", "pdffonts tool not installed",
            "`pdffonts` (Poppler) is unavailable to prove font embedding.",
            "Install `poppler-utils` (`brew install poppler` / `apt install poppler-utils`) and rerun release audit.",
        )
    elif font_rows is not None:
        for row in font_rows:
            if "Type 3" in row["type"]:
                add_finding(
                    findings, "G5", "CRITICAL", "Type 3 bitmap font detected",
                    f"`pdffonts`: `{row['raw']}`",
                    "Re-export Matplotlib/TikZ figures with Type 1 / TrueType fonts (`pdf.fonttype = 42`).",
                )
            if row["emb"] == "no":
                add_finding(
                    findings, "G5", "CRITICAL", "Unembedded font detected",
                    f"`pdffonts`: `{row['raw']}`",
                    "Embed all fonts in figures and LaTeX output before CMT / PDF eXpress upload.",
                )
            if row["encoding"] == "Identity-H":
                add_finding(
                    findings, "G5", "MAJOR", "Identity-H font encoding requires visual check",
                    f"`pdffonts`: `{row['raw']}`",
                    "Inspect rendered pages in `screenshots/` to confirm all characters render cleanly and record in `G5_VISUAL_REVIEW.json`.",
                    gate_effect="BLOCK",
                )

    shots_dir = out_dir / "screenshots"
    shots_dir.mkdir(exist_ok=True)
    pages_to_render = {0} if not release_mode else {0, len(doc) // 2, len(doc) - 1}
    for idx in sorted(pages_to_render):
        pix = doc[idx].get_pixmap(matrix=fitz.Matrix(1.6, 1.6), alpha=False)
        out_png = shots_dir / f"page-{idx + 1:02d}.png"
        pix.save(str(out_png))
        res["screenshots"].append(out_png.name)

    return res


def check_supplement_zip(
    supp_paths: list[Path],
    profile: dict,
    identity_terms: list[str],
    tex_info: dict | None,
    findings: list[dict],
) -> None:
    if not supp_paths:
        return
    double_blind = profile["double_blind"]
    max_mb = profile["supp_max_mb"]
    if max_mb <= 0:
        add_finding(
            findings, "G4", "CRITICAL", "Supplemental material not permitted for this track",
            f"Supplied `{supp_paths[0].name}` on a track with 0 MB supplemental budget.",
            "Remove supplemental attachment for rebuttal submissions.",
        )
        return
    if len(supp_paths) > 1:
        add_finding(
            findings, "G4", "CRITICAL", "Multiple supplemental files supplied",
            f"ICME 2027 requires all supplemental files compressed into a SINGLE `.zip` archive (got {len(supp_paths)}).",
            "Bundle all supplemental materials into one `.zip` file.",
        )

    watchlist = [t for t in identity_terms if t.strip()]
    if tex_info:
        watchlist.extend(nm for nm in tex_info["authors"] if len(nm) >= 5 and not re.match(r"^Author\s+[A-Z]$", nm, re.I))

    for sp in supp_paths:
        if not sp.exists():
            add_finding(findings, "G4", "BLOCKED", "Missing supplemental file", f"`{sp}` does not exist.", "Supply valid path.")
            continue
        mb = os.path.getsize(sp) / (1024.0 * 1024.0)
        if mb > max_mb:
            add_finding(
                findings, "G4", "CRITICAL", "Supplemental archive exceeds size limit",
                f"`{sp.name}` is {mb:.2f} MB (ICME limit: {max_mb} MB).",
                f"Compress videos/assets so the single `.zip` stays under {max_mb} MB.",
            )
        if sp.suffix.lower() != ".zip":
            if profile["target_pages"] == 6:
                add_finding(
                    findings, "G4", "CRITICAL", "Supplemental material must be a single .zip",
                    f"`{sp.name}` is not a `.zip` file.",
                    "Compress supplemental material into a single `.zip` archive (ICME 2027 requirement).",
                )
            continue

        if not zipfile.is_zipfile(sp):
            add_finding(findings, "G4", "CRITICAL", "Corrupt supplemental .zip", f"`{sp.name}` is not a valid zip.", "Recreate `.zip`.")
            continue

        with zipfile.ZipFile(sp, "r") as zf:
            names = zf.namelist()
            if any(n.startswith("__MACOSX/") or n.endswith(".DS_Store") or "/.git/" in f"/{n}" for n in names):
                add_finding(
                    findings, "G4", "CRITICAL", "OS/Git metadata files inside supplemental .zip",
                    f"`{sp.name}` contains `__MACOSX`, `.DS_Store`, or `.git/` entries that often leak OS usernames/commit history.",
                    "Create a clean zip excluding hidden OS/Git directories (`zip -r supp.zip folder -x '*.DS_Store' '__MACOSX/*' '*/.git/*'`).",
                )
            if double_blind:
                joined_names = "\n".join(names)
                for term in dict.fromkeys(watchlist):
                    if term.lower() in joined_names.lower():
                        add_finding(
                            findings, "G4", "CRITICAL", "Author/institution name in supplemental filename",
                            f"Archive path inside `{sp.name}` matches `{term}`.",
                            "Rename files/folders inside supplemental `.zip` to remove identifying names.",
                        )
                # Scan small text/code/markdown/tex files & PDF metadata inside zip
                for info in zf.infolist():
                    if info.is_dir() or info.file_size > 2 * 1024 * 1024:
                        continue
                    ext = Path(info.filename).suffix.lower()
                    if ext in {".md", ".txt", ".py", ".sh", ".tex", ".yaml", ".yml", ".json", ".html"}:
                        txt = zf.read(info.filename).decode("utf-8", errors="ignore")
                        for term in dict.fromkeys(watchlist):
                            if re.search(r"\b" + re.escape(term) + r"\b", txt, re.I):
                                add_finding(
                                    findings, "G4", "CRITICAL", "Identity leak inside supplemental text/code file",
                                    f"`{sp.name}:{info.filename}` contains `{term}`.",
                                    "Scrub author names, usernames, and headers from supplemental scripts/READMEs.",
                                )
                                break
                    elif ext == ".pdf":
                        try:
                            import fitz
                            sub_doc = fitz.open(stream=zf.read(info.filename), filetype="pdf")
                            sub_auth = ((sub_doc.metadata or {}).get("author") or "").strip()
                            if sub_auth and sub_auth.lower() not in {"anonymous", "anonymous icme submission"}:
                                add_finding(
                                    findings, "G4", "CRITICAL", "PDF inside supplemental .zip leaks /Author metadata",
                                    f"`{sp.name}:{info.filename}` has `/Author={sub_auth}`.",
                                    "Strip PDF metadata from supplemental PDFs/slides.",
                                )
                        except Exception:
                            pass


def render_dashboard_png(target_png: Path, title: str, gates: dict, approval_status: str) -> None:
    """Render a crisp vector-typeset PNG status dashboard using PyMuPDF (zero extra deps)."""
    try:
        import fitz
        doc = fitz.open()
        w, h = 680, 115 + len(gates) * 34
        page = doc.new_page(width=w, height=h)
        page.draw_rect(fitz.Rect(0, 0, w, h), color=(0.98, 0.98, 0.99), fill=(0.98, 0.98, 0.99))
        page.draw_rect(fitz.Rect(16, 16, w - 16, h - 16), color=(0.82, 0.84, 0.88), fill=(1, 1, 1), width=1.2)
        page.insert_text((32, 46), title, fontsize=15, fontname="helv", color=(0.08, 0.10, 0.14))

        y = 78
        for g_id, g_data in gates.items():
            st = g_data["status"]
            if st == "PASS":
                bg, fg = (0.88, 0.96, 0.90), (0.04, 0.46, 0.18)
            elif st == "FAIL":
                bg, fg = (0.99, 0.89, 0.89), (0.70, 0.12, 0.10)
            else:
                bg, fg = (0.99, 0.95, 0.85), (0.62, 0.36, 0.00)
            page.draw_rect(fitz.Rect(32, y - 14, 128, y + 6), color=bg, fill=bg)
            page.insert_text((40, y), f"{g_id}: {st}", fontsize=10.5, fontname="hebo", color=fg)
            reason = (g_data.get("reason") or "")[:72]
            page.insert_text((142, y), reason, fontsize=10, fontname="helv", color=(0.20, 0.22, 0.26))
            y += 32

        app_fg = (0.04, 0.46, 0.18) if "APPROVED" in approval_status and "NOT" not in approval_status else (0.55, 0.15, 0.12)
        page.insert_text((32, y + 8), f"Submission Status: {approval_status}", fontsize=11.5, fontname="hebo", color=app_fg)
        pix = page.get_pixmap(matrix=fitz.Matrix(2.0, 2.0), alpha=False)
        pix.save(str(target_png))
    except Exception:
        lines = [title, ""] + [f"{g}: {d['status']} - {d.get('reason', '')}" for g, d in gates.items()] + ["", f"Status: {approval_status}"]
        target_png.with_suffix(".txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def compute_gates(
    findings: list[dict],
    profile: dict,
    main_tex: Path | None,
    pdf_path: Path | None,
    compiled_ok: bool,
    identity_terms: list[str],
    tex_info: dict | None,
    offline_cites_only: bool,
) -> dict:
    gates = {f"G{i}": {"status": "PASS", "reason": "All deterministic checks passed.", "locked": False} for i in range(8)}
    gates["G5"] = {"status": "BLOCKED", "reason": "Manual inspection of page screenshots & visual legibility required (`G5_VISUAL_REVIEW.json`).", "locked": False}
    gates["G6"] = {"status": "BLOCKED", "reason": "Manual claim-evidence mapping & citation sign-off required (`G6_CLAIM_EVIDENCE.json`).", "locked": False}

    if not main_tex:
        gates["G1"] = {"status": "BLOCKED", "reason": "PDF-only input; supply LaTeX source folder for G1 isolated compilation.", "locked": False}
    elif not compiled_ok:
        gates["G1"] = {"status": "BLOCKED", "reason": "Isolated LaTeX build was skipped (`--no-compile`).", "locked": False}

    if not pdf_path or not pdf_path.exists():
        gates["G2"] = {"status": "BLOCKED", "reason": "Compiled PDF missing.", "locked": False}

    has_auto_authors = bool(tex_info and [a for a in tex_info["authors"] if len(a) >= 5 and not re.match(r"^Author\s+[A-Z]$", a, re.I)])
    if profile["double_blind"] and not identity_terms and not has_auto_authors:
        gates["G3"] = {"status": "BLOCKED", "reason": "Supply `--identity-term` (author/lab/university names) for strict double-blind verification.", "locked": False}

    if offline_cites_only:
        gates["G6"] = {"status": "BLOCKED", "reason": "Online Crossref/arXiv lookup skipped (`--offline-citations`).", "locked": False}

    for f in findings:
        g = f["gate"]
        eff = f.get("gate_effect", "NONE")
        if eff == "FAIL":
            gates[g] = {"status": "FAIL", "reason": f["rule"], "locked": True}
        elif eff == "BLOCK" and gates[g]["status"] != "FAIL":
            gates[g] = {"status": "BLOCKED", "reason": f["rule"], "locked": False}
    return gates


def label_of(f: dict) -> str:
    return "MUST FIX" if f["gate_effect"] == "FAIL" else "CONFIRM" if f["gate_effect"] == "BLOCK" else "IMPROVE"


def sort_key(f: dict) -> tuple[int, int, str]:
    er = {"FAIL": 0, "BLOCK": 1, "NONE": 2}
    sr = {"CRITICAL": 0, "BLOCKED": 1, "MAJOR": 2, "MINOR": 3}
    return er.get(f["gate_effect"], 3), sr.get(f["severity"], 4), f["rule"]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", required=True, type=Path, help="LaTeX manuscript directory or compiled .pdf")
    ap.add_argument("--main", help="Main .tex filename relative to --input (default: auto-detect)")
    ap.add_argument("--mode", choices=["quick", "release"], default="quick")
    ap.add_argument("--track", choices=["regular", "demo", "rebuttal"], default="regular")
    ap.add_argument("--allow-9pt", action="store_true", help="Permit 9pt option on ieeeconf.cls if allowed by workshop")
    ap.add_argument("--allow-legacy-spconf", action="store_true", help="Permit legacy spconf.sty if required by a workshop")
    ap.add_argument("--no-compile", action="store_true", help="Skip isolated latexmk build in release mode (leaves G1 BLOCKED)")
    ap.add_argument("--offline-citations", action="store_true", help="Skip online Crossref/arXiv lookup in release mode")
    ap.add_argument("--supplement", action="append", type=Path, default=[], help="Supplemental .zip archive(s) to audit and hash-bind")
    ap.add_argument("--identity-term", action="append", default=[], help="Author, lab, university, handle, or grant string to scan for leaks")
    ap.add_argument("--output", type=Path, help="Output directory for audit reports")
    args = ap.parse_args()

    profile = TRACK_PROFILES[args.track]
    release_mode = args.mode == "release"
    root_dir = args.input.resolve() if args.input.is_dir() else args.input.resolve().parent
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    out_dir = (args.output.resolve() if args.output else root_dir / "review" / f"icme27-{args.mode}-{stamp}")
    out_dir.mkdir(parents=True, exist_ok=True)

    main_tex, pdf_path, tracked = locate_inputs(args.input.resolve(), args.main)
    active_src, active_tex_files = collect_active_tex(main_tex) if main_tex else ("", [])

    findings: list[dict] = []
    tex_info = check_tex_source(
        active_src, main_tex, args.track, profile["double_blind"],
        args.allow_9pt, args.allow_legacy_spconf, findings,
    )

    compiled_ok = False
    if release_mode and args.input.is_dir() and not args.no_compile:
        compiled_ok = compile_isolated(args.input.resolve(), main_tex, pdf_path, out_dir / "build" / "isolated", findings)

    # Active source scan for user-supplied identity terms (excluding hidden \addauthor / \addaffiliation / acknowledgments)
    if profile["double_blind"] and active_src and args.identity_term:
        visible_src = re.sub(r"\\addauthor\s*\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}\s*\{[^}]*\}", " ", active_src)
        visible_src = re.sub(r"\\addaffiliation\s*\{[^}]*\}(?:\s*\{[^}]*\})?\s*\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}", " ", visible_src)
        visible_src = re.sub(r"\\begin\{acknowledgments\}.*?\\end\{acknowledgments\}", " ", visible_src, flags=re.S)
        for term in args.identity_term:
            if term.strip() and term.lower() in visible_src.lower():
                add_finding(
                    findings, "G3", "CRITICAL", "Identity term in visible LaTeX source",
                    f"Found `{term}` outside `[doubleanonymous]`-suppressed author/acknowledgment macros.",
                    "Remove or anonymize this identifier and rebuild.",
                )

    pdf_res = check_pdf_and_visuals(
        pdf_path, out_dir, profile, args.allow_9pt,
        args.identity_term, tex_info, release_mode, findings,
    )

    check_supplement_zip(args.supplement, profile, args.identity_term, tex_info, findings)

    bib_paths = discover_bib_paths(active_src, main_tex) if main_tex else []
    cite_report = offline_citation_audit(active_src, bib_paths)
    if release_mode and not args.offline_citations and cite_report["cited_keys"]:
        cite_report = verify_citations_online(cite_report)
    cite_report_slim = {k: v for k, v in cite_report.items() if k != "entries"}

    for it in cite_report["items"]:
        eff = it["gate_effect"]
        if eff == "NONE":
            continue
        sev = "CRITICAL" if eff == "FAIL" else "BLOCKED"
        fix = (
            "Fix the mismatched/corrupt BibTeX entry or key and rerun."
            if eff == "FAIL"
            else "Confirm against DOI/publisher/arXiv landing page and record URL in `manual/G6_CLAIM_EVIDENCE.json`."
        )
        add_finding(findings, "G6", sev, f"Citation {it['check']}", f"`{it['key']}`: {it['evidence']}", fix, "citation-audit", eff)

    ordered = sorted(findings, key=sort_key)
    counts = {lab: sum(label_of(f) == lab for f in ordered) for lab in ("MUST FIX", "CONFIRM", "IMPROVE")}

    # ================= QUICK REPORT =================
    if not release_mode:
        top5 = ordered[:5]
        md = [
            f"# ICME 2027 Quick Self-Check ({args.track})",
            "",
            "Fast daily iteration report (no Gate state or advisor approval artifacts created).",
            "",
            "## Summary",
            "",
            f"- **MUST FIX**: {counts['MUST FIX']}",
            f"- **CONFIRM**: {counts['CONFIRM']}",
            f"- **IMPROVE**: {counts['IMPROVE']}",
            "",
            "## Top Priority Actions (at most 5)",
            "",
        ]
        if not top5:
            md.append("No deterministic issue found. When prose and experiments stabilize, run `reviewer` simulation and `--mode release`.")
        for idx, f in enumerate(top5, 1):
            md += [
                f"### {idx}. [{label_of(f)}] {f['rule']} ({f['gate']})",
                f"- **Evidence**: {f['evidence']}",
                f"- **Minimum fix**: {f['minimum_fix']}",
                "",
            ]
        if len(ordered) > 5:
            md.append(f"*{len(ordered) - 5} lower-priority item(s) omitted; see `FINDINGS.json` for full list.*\n")
        (out_dir / "QUICK_REPORT.md").write_text("\n".join(md) + "\n", encoding="utf-8")
        (out_dir / "FINDINGS.json").write_text(json.dumps(ordered, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(out_dir)
        return 0

    # ================= RELEASE GATEKEEPER =================
    bound_files: list[Path] = [*active_tex_files, *bib_paths]
    if pdf_path and pdf_path.exists():
        bound_files.append(pdf_path)
    for sp in args.supplement:
        if sp.exists() and sp.is_file():
            bound_files.append(sp.resolve())
    manifest = {str(p.resolve()): sha256_file(p.resolve()) for p in dict.fromkeys(bound_files) if p.exists()}

    gates = compute_gates(
        ordered, profile, main_tex, pdf_path, compiled_ok,
        args.identity_term, tex_info, args.offline_citations,
    )

    unresolved_cites = sorted({it["key"] for it in cite_report["items"] if it["status"] == "UNVERIFIED"})
    mismatch_cites = sorted({it["key"] for it in cite_report["items"] if it["status"] == "MISMATCH"})

    state = {
        "schema_version": "1.0",
        "venue": profile["label"],
        "track": args.track,
        "created_at": datetime.now().isoformat(),
        "sources": OFFICIAL_SOURCES,
        "gates": gates,
        "manifest": manifest,
        "pdf": pdf_res,
        "citation_audit": {
            "summary": cite_report["summary"],
            "unresolved_keys": unresolved_cites,
            "mismatch_keys": mismatch_cites,
        },
        "approval": None,
    }

    (out_dir / "FINDINGS.json").write_text(json.dumps(ordered, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out_dir / "CITATION_AUDIT.json").write_text(json.dumps(cite_report_slim, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out_dir / "GATE_STATE.json").write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out_dir / "RULES_SNAPSHOT.md").write_text(
        f"# ICME 2027 Rules Snapshot\n\nTrack: **{profile['label']}**\n\n" + "\n".join(f"- {u}" for u in OFFICIAL_SOURCES) + "\n",
        encoding="utf-8",
    )

    rep = [f"# ICME 2027 Release Gatekeeper Report ({args.track})", "", "## Gate Summary", ""]
    for g_id, g_data in gates.items():
        rep.append(f"- **{g_id}**: `{g_data['status']}` — {g_data['reason']}")
    rep += ["", "## Findings Breakdown", "", f"- **MUST FIX (`FAIL`)**: {counts['MUST FIX']}",
            f"- **CONFIRM (`BLOCK`)**: {counts['CONFIRM']}", f"- **IMPROVE (`NONE`)**: {counts['IMPROVE']}", ""]
    for idx, f in enumerate(ordered, 1):
        rep += [
            f"### {idx}. [{label_of(f)}] {f['rule']} ({f['gate']})",
            f"- **Evidence**: {f['evidence']}",
            f"- **Minimum fix**: {f['minimum_fix']}",
            "",
        ]
    rep += [
        "## Required Manual Sign-Offs Before Advisor Review",
        "- **G5**: Inspect `screenshots/page-*.png` for figure legibility, layout collisions, and font rendering; complete `manual/G5_VISUAL_REVIEW.json`.",
        "- **G6**: Map headline claims in Abstract/Intro to supporting tables/figures and verify all `UNVERIFIED` citations in `manual/G6_CLAIM_EVIDENCE.json`.",
        "",
        "## Submission Status",
        "`NOT APPROVED — AWAITING GATE COMPLETION & ORAL ADVISOR APPROVAL`",
    ]
    (out_dir / "AUDIT_REPORT.md").write_text("\n".join(rep) + "\n", encoding="utf-8")

    pkt = [
        "# ICME 2027 Advisor Approval Packet",
        "",
        f"- **Track**: {profile['label']}",
        f"- **Compiled PDF**: `{pdf_res['pdf']}` ({pdf_res['pages']} pages)",
        f"- **Tracked files in SHA-256 manifest**: {len(manifest)}",
        "",
        "| Gate | Status | Summary |",
        "|---|---|---|",
    ]
    for g_id, g_data in gates.items():
        pkt.append(f"| {g_id} | **{g_data['status']}** | {g_data['reason']} |")
    pkt += [
        "",
        "Present `GATE_DASHBOARD.png`, `screenshots/`, and `main.pdf` to the advisor.",
        "Record approval via `scripts/gate_tool.py approve` **only** after explicit oral confirmation from the advisor.",
    ]
    (out_dir / "APPROVAL_PACKET.md").write_text("\n".join(pkt) + "\n", encoding="utf-8")

    manual_dir = out_dir / "manual"
    manual_dir.mkdir(exist_ok=True)
    g5_tpl = {
        "reviewer": "",
        "reviewed_at": "",
        "items": [
            {"id": "page-01-header-and-teaser", "status": "pass/fail", "evidence": ""},
            {"id": "multi-panel-figures-and-tables", "status": "pass/fail", "evidence": ""},
            {"id": "final-page-balance-and-fonts", "status": "pass/fail", "evidence": ""},
        ],
    }
    g6_tpl = {
        "reviewer": "",
        "reviewed_at": "",
        "claims": [
            {"claim": "", "location": "Abstract / Section 1", "evidence": "Table X / Fig. Y", "status": "supported"},
        ],
        "citations": [
            {"key": k, "status": "manual_verified", "evidence": "https://doi.org/... or publisher URL"}
            for k in unresolved_cites
        ],
    }
    (manual_dir / "G5_VISUAL_REVIEW.json").write_text(json.dumps(g5_tpl, indent=2) + "\n", encoding="utf-8")
    (manual_dir / "G6_CLAIM_EVIDENCE.json").write_text(json.dumps(g6_tpl, indent=2) + "\n", encoding="utf-8")

    all_pass = all(d["status"] == "PASS" for d in gates.values())
    banner = "AWAITING ADVISOR APPROVAL (ALL GATES PASS)" if all_pass else "NOT READY (UNRESOLVED GATES)"
    render_dashboard_png(out_dir / "GATE_DASHBOARD.png", f"ICME 2027 GATE DASHBOARD ({args.track.upper()})", gates, banner)

    print(out_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
