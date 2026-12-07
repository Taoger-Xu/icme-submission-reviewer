#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Jintao Xu (github.com/Taoger-Xu)
# Source: https://github.com/Taoger-Xu/icme-submission-reviewer
# Adapted from icassp-paper-condense (Copyright (c) 2026 WaIdo, MIT License)
"""One-shot layout and format-compliance report for an ICME 2027 / ieeeconf.cls PDF.

Checks every physical and structural metric that decides whether an ICME 2027
manuscript is format-compliant, properly packed, and free of silent LaTeX/BibTeX
defects:

  * page count (Regular/Special Session: <= 6 all-inclusive; Demo: <= 2; Rebuttal: <= 1)
  * US Letter page size (612 x 792 pt) and PDF file size (MB)
  * embedded fonts & Type-3 bitmap font check (via pdffonts, if installed)
  * per-page, per-column bottom y (mm) and final-page column balance / gap
    (immune to margin line numbers added by [doubleanonymous] / [singleanonymous])
  * LaTeX .log counts (Overfull / Underfull boxes, undefined references) and .blg warnings
  * references: count, cited set, uncited items, "[?]", first-citation inversions
  * figure / table first-citation order (Fig. 1..N, Table 1..M)
  * section heading spacing (14pt/12pt major headings) and orphan-subsection audit
    (ieeeconf.cls forbids a single X.1 subsection without X.2)
  * abstract word count (~100-150 words guidance), line count, and ink height (mm)
  * font-size ladder check (10pt body default; 8pt captions/tables/footnotes/references)
  * forbidden page numbers check (distinguishing review margin line numbers from footers)

Usage:
  measure_layout.py main.pdf [--track regular|demo|rebuttal] [--target-pages 6]
                             [--body-pages 6] [--allow-9pt] [--max-mb 20] [--json]

Requires: PyMuPDF (pip install pymupdf); optional poppler pdffonts on PATH.
"""
import argparse
import collections
import json
import os
import re
import shutil
import statistics as st
import subprocess
import sys

try:
    import fitz  # PyMuPDF
except ImportError:
    sys.exit("PyMuPDF missing: pip install pymupdf")

MM = 25.4 / 72.0

# ieeeconf.cls US Letter print area: left col [17.3, 105.8], right col [110.1, 198.6] mm
# Allow slight slack so legacy spconf (19.0..197.0 mm) also falls cleanly inside.
COL_LEFT_MIN_MM = 15.8
COL_LEFT_MAX_MM = 107.2
COL_RIGHT_MIN_MM = 108.8
COL_RIGHT_MAX_MM = 200.5

HEAD_NUM_RE = re.compile(r"^\s*(\d+(?:\.\d+)*)\.?\s+\S")
ROMAN_HEAD_RE = re.compile(r"^\s*([IVX]{1,4})\.\s+[A-Z][A-Z0-9\s\-:&/]{2,55}$")


def is_footer_pagenum(l, page_h_mm=279.4):
    """Standalone 1-3 digit token below the 253.6-255.2 mm IEEE print area."""
    return l["y0"] > 255.6 and bool(re.fullmatch(r"\s*\d{1,3}\s*", l["text"]))


def is_margin_lineno(x0_mm, x1_mm, y0_mm, page_h_mm, text):
    """Return True if a short numeric line sits in the outer/gutter lineno margin within the text block."""
    if y0_mm > 255.6:
        return False
    t = text.strip()
    if not re.fullmatch(r"\d{1,4}", t):
        return False
    in_left = COL_LEFT_MIN_MM <= x0_mm and x1_mm <= COL_LEFT_MAX_MM
    in_right = COL_RIGHT_MIN_MM <= x0_mm and x1_mm <= COL_RIGHT_MAX_MM
    return not (in_left or in_right)


def lines_of(page, strip_lineno=True):
    """Return list of text-line dicts in mm, optionally excluding review margin line numbers."""
    out = []
    page_h_mm = page.rect.height * MM
    for b in page.get_text("dict")["blocks"]:
        if b.get("type", 0) != 0:
            continue
        for ln in b["lines"]:
            spans = ln["spans"]
            if not spans:
                continue
            x0, y0, x1, y1 = [v * MM for v in ln["bbox"]]
            text = "".join(s["text"] for s in spans)
            if not text.strip():
                continue
            if strip_lineno and is_margin_lineno(x0, x1, y0, page_h_mm, text):
                continue
            out.append(dict(
                x0=x0, y0=y0, x1=x1, y1=y1,
                x0_pt=ln["bbox"][0], y0_pt=ln["bbox"][1],
                x1_pt=ln["bbox"][2], y1_pt=ln["bbox"][3],
                text=text, spans=spans, blk=b["number"]
            ))
    return out


def analyze_headings(doc):
    """Measure major section heading spacing (pt) and detect orphan subsections (X.1 without X.2)."""
    cols = []
    for page in doc:
        mid_mm = page.rect.width * MM / 2.0
        ls = lines_of(page, strip_lineno=True)
        left = sorted([r for r in ls if (r["x0"] + r["x1"]) / 2.0 < mid_mm], key=lambda r: r["y0_pt"])
        right = sorted([r for r in ls if (r["x0"] + r["x1"]) / 2.0 >= mid_mm], key=lambda r: r["y0_pt"])
        for c in (left, right):
            if c:
                cols.append(c)

    if not cols:
        return dict(body_pt=None, count=0, extra_above_pt=None, extra_below_pt=None,
                    headings=[], orphan_subsections=[])

    hist = collections.Counter()
    for c in cols:
        for r in c:
            sp = max(r["spans"], key=lambda s: len(s["text"]))
            hist[round(sp["size"] * 2) / 2.0] += len(r["text"].strip())
    body_pt = max(hist, key=hist.get)

    gaps = []
    for c in cols:
        for a, b in zip(c, c[1:]):
            sa = max(a["spans"], key=lambda s: len(s["text"]))["size"]
            sb = max(b["spans"], key=lambda s: len(s["text"]))["size"]
            g = b["y0_pt"] - a["y1_pt"]
            if a["blk"] == b["blk"] and abs(sa - body_pt) < 0.35 and abs(sb - body_pt) < 0.35 and 0 <= g < 8:
                gaps.append(g)
    lg = st.median(gaps) if gaps else 2.0

    major_rows = []
    sec_numbers = []
    for c in cols:
        for i, r in enumerate(c):
            t = r["text"].strip()
            m = HEAD_NUM_RE.match(t)
            m_rom = ROMAN_HEAD_RE.match(t) if not m else None
            if (not m and not m_rom) or len(t) > 75:
                continue
            sp = max(r["spans"], key=lambda s: len(s["text"]))
            font = sp["font"]
            sz = sp["size"]
            is_bold = any(k in font for k in ("Medi", "Bold", "-B", "CMBX"))
            is_serif = any(k in font for k in ("Rom", "Times", "Nimbus", "TeX", "Termes", "CMR", "CMBX"))
            if m:
                if not (is_bold and is_serif):
                    continue
                parts = m.group(1).split(".")
                sec_numbers.append(parts)
                is_major = len(parts) == 1
            else:
                if not is_serif:
                    continue
                is_major = True
            if is_major and -0.5 <= (sz - body_pt) <= 5.0 and 0 < i < len(c) - 1:
                ab = r["y0_pt"] - c[i - 1]["y1_pt"]
                be = c[i + 1]["y0_pt"] - r["y1_pt"]
                if 0 <= ab < 45 and 0 <= be < 45:
                    major_rows.append((t[:45], round(ab - lg, 2), round(be - lg, 2), round(sz, 1)))

    # Orphan subsection check: if parent "X" has only one child "X.1" (or "X.Y" has only one "X.Y.1")
    children_by_parent = collections.defaultdict(set)
    for parts in sec_numbers:
        if len(parts) >= 2:
            parent = ".".join(parts[:-1])
            children_by_parent[parent].add(".".join(parts))
    orphans = sorted(
        list(kids)[0]
        for parent, kids in children_by_parent.items()
        if len(kids) == 1
    )

    if not major_rows:
        return dict(body_pt=body_pt, count=0, extra_above_pt=None, extra_below_pt=None,
                    headings=[], orphan_subsections=orphans)

    return dict(
        body_pt=body_pt,
        count=len(major_rows),
        extra_above_pt=round(st.median([x[1] for x in major_rows]), 2),
        extra_below_pt=round(st.median([x[2] for x in major_rows]), 2),
        headings=[dict(text=t, above_pt=a2, below_pt=b2, size_pt=sz) for t, a2, b2, sz in major_rows],
        orphan_subsections=orphans,
    )


def check_pdf_fonts(pdf_path, doc=None):
    """Run poppler pdffonts if available; otherwise fall back to PyMuPDF native font inspection."""
    if shutil.which("pdffonts"):
        proc = subprocess.run(["pdffonts", pdf_path], capture_output=True, text=True)
        if proc.returncode == 0:
            lines = proc.stdout.strip().splitlines()[2:]
            unembedded, type3, total = [], [], 0
            for ln in lines:
                cols = ln.split()
                if len(cols) < 5:
                    continue
                total += 1
                if re.search(r"\bType 3\b", ln):
                    type3.append(cols[0])
                flags = re.findall(r"\b(yes|no)\b", ln)
                if flags and flags[0] == "no":
                    unembedded.append(cols[0])
            return dict(backend="pdffonts", total=total, unembedded=unembedded, type3=type3)

    # Native PyMuPDF fallback (works even without poppler-utils installed!)
    d = doc or fitz.open(pdf_path)
    seen_xrefs = set()
    unembedded, type3 = [], []
    for pno in range(len(d)):
        for f in d.get_page_fonts(pno, full=True):
            xref, ext, ftype, basefont, *_ = f
            if xref in seen_xrefs:
                continue
            seen_xrefs.add(xref)
            label = basefont or f"xref-{xref}"
            if "type3" in (ftype or "").lower():
                type3.append(label)
            elif (ext or "n/a") == "n/a":
                unembedded.append(label)
    return dict(backend="pymupdf", total=len(seen_xrefs), unembedded=unembedded, type3=type3)


def log_counts(log_path):
    if not log_path or not os.path.exists(log_path):
        return None
    s = open(log_path, errors="ignore").read()
    return dict(
        overfull=len(re.findall(r"Overfull \\hbox", s)),
        underfull_hbox=len(re.findall(r"Underfull \\hbox", s)),
        underfull_vbox=len(re.findall(r"Underfull \\vbox", s)),
        undefined=len(re.findall(r"LaTeX Warning: (?:Reference|Citation) .* undefined", s)),
    )


def blg_warnings(blg_path):
    if not blg_path or not os.path.exists(blg_path):
        return None
    s = open(blg_path, errors="ignore").read()
    return len(re.findall(r"(?m)^Warning--", s)) + len(re.findall(r"You're missing|I found no", s))


def ordered_column_text(doc):
    """Extract document text strictly in reading order (page 1..N, left col then right col),
    excluding margin review line numbers."""
    pages_out = []
    for page in doc:
        mid_mm = page.rect.width * MM / 2.0
        ls = lines_of(page, strip_lineno=True)
        left = sorted([l for l in ls if (l["x0"] + l["x1"]) / 2.0 < mid_mm], key=lambda l: l["y0"])
        right = sorted([l for l in ls if (l["x0"] + l["x1"]) / 2.0 >= mid_mm], key=lambda l: l["y0"])
        col_text = "\n".join(l["text"].strip() for l in left + right)
        pages_out.append(col_text)
    return pages_out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pdf")
    ap.add_argument("--track", choices=["regular", "demo", "rebuttal", "custom"], default="regular",
                    help="ICME 2027 track preset: regular=6p, demo=2p, rebuttal=1p (default: regular)")
    ap.add_argument("--target-pages", type=int, default=None,
                    help="allowed total pages including references (overrides --track)")
    ap.add_argument("--body-pages", type=int, default=None,
                    help="pages allowed to carry technical body content (default: equals --target-pages)")
    ap.add_argument("--abstract-max-words", type=int, default=165,
                    help="ICME guidance is ~100-150 words (flag above this; default 165)")
    ap.add_argument("--allow-9pt", action="store_true",
                    help="permit 9pt body font instead of ieeeconf.cls default 10pt")
    ap.add_argument("--max-mb", type=float, default=20.0,
                    help="maximum allowed PDF file size in MB (default: 20.0)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    preset_pages = {"regular": 6, "demo": 2, "rebuttal": 1, "custom": 6}[a.track]
    target_pages = a.target_pages if a.target_pages is not None else preset_pages
    body_pages_limit = a.body_pages if a.body_pages is not None else target_pages
    min_body_pt = 9.0 if a.allow_9pt else 10.0

    doc = fitz.open(a.pdf)
    stem = os.path.splitext(a.pdf)[0]
    file_mb = round(os.path.getsize(a.pdf) / (1024.0 * 1024.0), 2)

    R = {}
    R["track"] = a.track
    R["pages"] = len(doc)
    R["target_pages"] = target_pages
    R["body_pages_limit"] = body_pages_limit
    R["file_size_mb"] = file_mb
    R["page_size_pt"] = [round(doc[0].rect.width, 1), round(doc[0].rect.height, 1)]
    R["is_letter"] = abs(doc[0].rect.width - 612.0) < 1.5 and abs(doc[0].rect.height - 792.0) < 1.5

    # ---- columns, page numbers & overflow measurement ---------------------
    mid = doc[0].rect.width * MM / 2.0
    cols = []
    all_lines = []
    raw_lines_with_lineno = []
    pn = []
    for pi, page in enumerate(doc):
        page_h_mm = page.rect.height * MM
        ls_all = lines_of(page, strip_lineno=True)
        ls_raw = lines_of(page, strip_lineno=False)
        for l in ls_all:
            if is_footer_pagenum(l, page_h_mm):
                pn.append(dict(page=pi + 1, text=l["text"].strip()))
        ls = [l for l in ls_all if not is_footer_pagenum(l, page_h_mm)]
        all_lines.append(ls)
        raw_lines_with_lineno.append(ls_raw)
        L = [l for l in ls if (l["x0"] + l["x1"]) / 2.0 < mid]
        Rr = [l for l in ls if (l["x0"] + l["x1"]) / 2.0 >= mid]
        cols.append(dict(
            page=pi + 1,
            left_top=round(min(l["y0"] for l in L), 1) if L else None,
            left_bottom=round(max(l["y1"] for l in L), 1) if L else None,
            right_top=round(min(l["y0"] for l in Rr), 1) if Rr else None,
            right_bottom=round(max(l["y1"] for l in Rr), 1) if Rr else None,
        ))
    R["columns"] = cols
    R["page_numbers_found"] = pn
    review_linenos_detected = sum(len(r) - len(c) for r, c in zip(raw_lines_with_lineno, all_lines)) > 5
    R["review_line_numbers_detected"] = review_linenos_detected

    full_bottoms = [c[k] for c in cols[:-1] for k in ("left_bottom", "right_bottom") if c[k]]
    if not full_bottoms and cols:
        full_bottoms = [cols[0][k] for k in ("left_bottom", "right_bottom") if cols[0][k]]
    ref_bottom = max(full_bottoms) if full_bottoms else 253.6
    R["text_block_bottom_mm"] = round(ref_bottom, 1)

    last = cols[-1]
    last_active_bottom = last["right_bottom"] or last["left_bottom"]
    R["last_column_gap_mm"] = round(ref_bottom - last_active_bottom, 1) if last_active_bottom else None
    R["last_page_column_imbalance_mm"] = (
        round(abs(last["left_bottom"] - last["right_bottom"]), 1)
        if last["left_bottom"] and last["right_bottom"] else None
    )

    # Calculate total overflow in mm beyond target_pages
    overflow_mm = 0.0
    if len(doc) > target_pages:
        for c in cols[target_pages:]:
            if c["left_bottom"] and c["left_top"]:
                overflow_mm += max(0.0, c["left_bottom"] - c["left_top"])
            if c["right_bottom"] and c["right_top"]:
                overflow_mm += max(0.0, c["right_bottom"] - c["right_top"])
    R["overflow_mm"] = round(overflow_mm, 1)

    # ---- headings & orphan subsections ------------------------------------
    hs = analyze_headings(doc)
    R["heading_spacing"] = hs
    detected_body_pt = hs["body_pt"] or 10.0

    # ---- references (case-insensitive; pick the heading followed by [1] or the last match) ----
    texts = ordered_column_text(doc)
    ref_pat = re.compile(r"(?m)^\s*(?:\d+\.?\s+|[IVX]+\.?\s+)?(?:REFERENCES|References)\s*$")
    ref_candidates = []
    for i, t in enumerate(texts):
        for m in ref_pat.finditer(t):
            tail_preview = t[m.end():] + ("\n" + texts[i + 1][:400] if i + 1 < len(texts) else "")
            has_item1 = bool(re.search(r"(?m)^\s*\[1\]", tail_preview[:600]))
            ref_candidates.append((has_item1, i, m))

    if ref_candidates:
        _, ref_page, m_ref = sorted(ref_candidates, key=lambda x: (x[0], x[1], x[2].start()))[-1]
        body_upto_refs = "\n".join(texts[:ref_page]) + "\n" + texts[ref_page][:m_ref.start()]
        ref_tail = texts[ref_page][m_ref.end():] + "\n" + "\n".join(texts[ref_page + 1:])
        # Stop before Appendix if present after References
        m_app = re.search(r"(?m)^\s*(?:Appendix|APPENDIX)\b", ref_tail)
        ref_text = ref_tail[:m_app.start()] if m_app else ref_tail
    else:
        ref_page = None
        body_upto_refs = "\n".join(texts)
        ref_text = ""

    ref_entries = [int(x) for x in re.findall(r"(?m)^\s*\[(\d+)\]", ref_text)]
    n_refs = len(set(ref_entries))
    max_plausible_cite = max(n_refs + 8, 60) if n_refs > 0 else 250
    order = []
    for m in re.finditer(r"\[(\d+(?:\s*[-–,]\s*\d+)*)\]", body_upto_refs):
        raw_grp = m.group(1)
        raw_ints = [int(x) for x in re.findall(r"\d+", raw_grp)]
        # Ignore math intervals starting with 0 (e.g. [0, 1]), neural layer arrays with repeated
        # sizes (e.g. [256, 128, 64, 64, 32]), or architectural dimension lists way above n_refs.
        if 0 in raw_ints:
            continue
        if len(raw_ints) >= 3 and len(set(raw_ints)) < len(raw_ints):
            continue
        if n_refs > 0 and any(x > max_plausible_cite for x in raw_ints):
            continue
        for token in re.split(r"\s*,\s*", raw_grp):
            rng = re.split(r"\s*[-–]\s*", token.strip())
            if len(rng) == 2 and rng[0].isdigit() and rng[1].isdigit():
                lo_n, hi_n = int(rng[0]), int(rng[1])
                seq_nums = range(lo_n, hi_n + 1) if lo_n <= hi_n <= lo_n + 50 else [lo_n, hi_n]
            else:
                seq_nums = [int(x) for x in re.findall(r"\d+", token)]
            for n in seq_nums:
                if n not in order:
                    order.append(n)
    # Also handle IEEEtran style "[2]–[4]" where range dash sits outside brackets
    for m in re.finditer(r"\[(\d+)\]\s*[-–]\s*\[(\d+)\]", body_upto_refs):
        lo_n, hi_n = int(m.group(1)), int(m.group(2))
        if lo_n < hi_n <= lo_n + 50:
            for n in range(lo_n + 1, hi_n):
                if n not in order:
                    idx = order.index(lo_n)
                    order.insert(idx + 1, n)

    inversions = [(order[i], order[i + 1]) for i in range(len(order) - 1) if order[i + 1] < order[i]]
    R["references"] = dict(
        list_count=n_refs,
        cited_count=len(order),
        uncited=[i for i in range(1, n_refs + 1) if i not in order],
        cited_beyond_list=[i for i in order if i > n_refs] if n_refs > 0 else [],
        unresolved_marks="[?]" in body_upto_refs,
        first_citation_inversions=inversions,
        references_start_page=(ref_page + 1) if ref_page is not None else None,
    )

    # ---- floats first-citation order --------------------------------------
    seq = []
    for m in re.finditer(r"\b(Figs?|Figures?|Tables?|Tabs?)\.?\s*(\d+)", body_upto_refs):
        kind = "F" if m.group(1).lower().startswith("fig") else "T"
        tag = kind + m.group(2)
        if tag not in seq:
            seq.append(tag)
    fig_nums = [int(s[1:]) for s in seq if s[0] == "F"]
    tab_nums = [int(s[1:]) for s in seq if s[0] == "T"]
    R["float_citation_order"] = dict(
        sequence=seq,
        figures_ascending=fig_nums == sorted(fig_nums),
        tables_ascending=tab_nums == sorted(tab_nums),
    )

    # ---- pages beyond body_pages_limit (only if body_pages_limit < target_pages) ----
    extra = []
    for i in range(body_pages_limit, len(doc)):
        heads = re.findall(r"(?m)^\s*(?:\d+(?:\.\d+)*\.?\s+\S[^\n]{2,50}|References|REFERENCES|Acknowledgments|ACKNOWLEDGMENTS)\s*$", texts[i])
        extra.append(dict(page=i + 1, headings=heads))
    R["pages_beyond_body"] = extra

    # ---- abstract & title block -------------------------------------------
    # Merge words sitting on the same y baseline in page 1 left column so justified words
    # split across blocks by PyMuPDF are counted as single lines.
    p1_left_raw = sorted([l for l in all_lines[0] if (l["x0"] + l["x1"]) / 2.0 < mid], key=lambda l: (l["y0"], l["x0"]))
    p1_left = []
    for l in p1_left_raw:
        if p1_left and abs(l["y0"] - p1_left[-1]["y0"]) < 1.2:
            prev = p1_left[-1]
            prev["x0"] = min(prev["x0"], l["x0"])
            prev["x1"] = max(prev["x1"], l["x1"])
            prev["y1"] = max(prev["y1"], l["y1"])
            prev["text"] = prev["text"].rstrip() + " " + l["text"].lstrip()
            prev["spans"] = prev["spans"] + l["spans"]
        else:
            p1_left.append(dict(l))

    try:
        i0 = next(
            i for i, l in enumerate(p1_left)
            if re.match(r"^abstract([—\-:\.]|\s*$)", l["text"].strip(), re.I)
        )
        i1 = next(
            i for i, l in enumerate(p1_left)
            if i > i0 and (
                re.match(r"^(?:index terms|keywords)\b", l["text"].strip(), re.I)
                or re.match(r"^(?:1\.?|I\.?)\s+[A-Z]", l["text"].strip())
            )
        )
        # Handle inline "Abstract—Text..." vs standalone heading "Abstract"
        inline_abs = not re.fullmatch(r"abstract\.?", p1_left[i0]["text"].strip(), re.I)
        ab = p1_left[i0:i1] if inline_abs else p1_left[i0 + 1:i1]
        ab_text = " ".join(l["text"].strip() for l in ab)
        ab_text_clean = re.sub(r"^abstract[—\-:\.\s]+", "", ab_text, flags=re.I)
        ab_words = len(re.findall(r"[A-Za-z0-9][A-Za-z0-9\-]*", ab_text_clean))
        R["abstract"] = dict(
            lines=len(ab),
            words=ab_words,
            max_words_guidance=a.abstract_max_words,
            ink_height_mm=round(ab[-1]["y1"] - ab[0]["y0"], 1) if ab else 0.0,
        )
        abs_y = p1_left[i0]["y0"]
        tb_raw = sorted([l for l in all_lines[0] if l["y1"] < abs_y - 0.8], key=lambda l: (l["y0"], l["x0"]))
        # Group side-by-side affiliations sharing the same row y0 (within 1.2 mm)
        tb_rows = []
        for l in tb_raw:
            if tb_rows and abs(l["y0"] - tb_rows[-1]["y0"]) < 1.2:
                tb_rows[-1]["x0"] = min(tb_rows[-1]["x0"], l["x0"])
                tb_rows[-1]["x1"] = max(tb_rows[-1]["x1"], l["x1"])
                tb_rows[-1]["text"] += " | " + l["text"].strip()
                tb_rows[-1]["spans"] += l["spans"]
            else:
                tb_rows.append(dict(l, text=l["text"].strip(), spans=list(l["spans"])))
        R["title_block"] = dict(
            rows=len(tb_rows),
            first_line_y_mm=round(tb_rows[0]["y0"], 1) if tb_rows else None,
            widths_mm=[round(r["x1"] - r["x0"], 1) for r in tb_rows],
            sizes_pt=[round(max(sp["size"] for sp in r["spans"]), 1) for r in tb_rows],
        )
    except StopIteration:
        R["abstract"] = None
        R["title_block"] = None

    # ---- font sizes & pdffonts check --------------------------------------
    hist = collections.Counter()
    tiny_spans = []
    for pi, ls in enumerate(all_lines):
        for l in ls:
            for s in l["spans"]:
                t = s["text"].strip()
                if len(t) > 5:
                    sz = round(s["size"], 1)
                    hist[sz] += 1
                    # In ieeeconf.cls, 8.0pt is standard for captions/tables/footnotes/references.
                    # Flag spans < 7.8pt with > 8 chars for manual verification (table body vs illegal caption shrink).
                    if sz < 7.8 and len(t) > 8:
                        tiny_spans.append(dict(page=pi + 1, size=sz, text=t[:60]))
    R["font_sizes"] = dict(
        detected_body_pt=detected_body_pt,
        required_min_body_pt=min_body_pt,
        body_font_ok=detected_body_pt >= min_body_pt - 0.15,
        histogram=dict(sorted(hist.items())),
        below_8pt=tiny_spans[:40],
        below_8pt_count=len(tiny_spans),
    )
    R["pdf_fonts"] = check_pdf_fonts(a.pdf, doc=doc)
    R["latex_log"] = log_counts(stem + ".log")
    R["bibtex_warnings"] = blg_warnings(stem + ".blg")

    if a.json:
        print(json.dumps(R, ensure_ascii=False, indent=2))
        return

    # ---- human-readable report --------------------------------------------
    ok = lambda cond: "OK " if cond else "!! "
    print(f"{ok(R['pages'] <= target_pages)}pages {R['pages']} (ICME {a.track} limit {target_pages})   "
          f"{ok(R['is_letter'])}page size {R['page_size_pt']} pt (US Letter 612x792)   "
          f"{ok(file_mb <= a.max_mb)}file size {file_mb} MB (limit {a.max_mb} MB)")
    print("    column bottoms (mm):", "  ".join(
        f"p{c['page']} L{c['left_bottom']} R{c['right_bottom']}" for c in cols))
    line_mm = 4.22 if detected_body_pt >= 9.6 else 3.90
    print(f"    text block bottom ~{R['text_block_bottom_mm']} mm; last column gap {R['last_column_gap_mm']} mm; "
          f"last-page L/R imbalance {R['last_page_column_imbalance_mm']} mm"
          + ("  [review margin line numbers filtered]" if review_linenos_detected else ""))
    if overflow_mm > 0:
        est_lines = round(overflow_mm / line_mm, 1)
        print(f"!! overflow beyond page {target_pages}: {overflow_mm:.1f} mm (~{est_lines} body lines at {detected_body_pt}pt)")

    if R["pdf_fonts"]:
        pf = R["pdf_fonts"]
        fonts_ok = not pf["unembedded"] and not pf["type3"]
        print(f"{ok(fonts_ok)}pdffonts: {pf['total']} font(s), unembedded {pf['unembedded']}, Type-3 {pf['type3']}")

    if R["latex_log"]:
        L = R["latex_log"]
        print(f"{ok(L['overfull'] == 0 and L['undefined'] == 0)}log: Overfull {L['overfull']}  "
              f"Underfull-hbox {L['underfull_hbox']}  Underfull-vbox {L['underfull_vbox']}  undefined {L['undefined']}")
    else:
        print("    log: (no .log next to the PDF)")

    if R["bibtex_warnings"] is not None:
        print(f"{ok(R['bibtex_warnings'] == 0)}bibtex warnings {R['bibtex_warnings']}")

    rr = R["references"]
    refs_ok = rr["list_count"] > 0 and not rr["uncited"] and not rr["unresolved_marks"] and not rr["cited_beyond_list"]
    print(f"{ok(refs_ok)}references: list {rr['list_count']}, cited {rr['cited_count']}, uncited {rr['uncited']}, "
          f"beyond-list {rr['cited_beyond_list']}, [?] {rr['unresolved_marks']}, start page {rr['references_start_page']}")
    if rr["first_citation_inversions"]:
        print(f"    first-citation inversions {rr['first_citation_inversions']} "
              f"(floats execute \\cite where declared; 1 float-induced inversion is normal)")

    fo = R["float_citation_order"]
    print(f"{ok(fo['figures_ascending'] and fo['tables_ascending'])}float first-citation order {fo['sequence']}")

    if R["abstract"]:
        ab = R["abstract"]
        words_ok = ab["words"] <= a.abstract_max_words
        print(f"{ok(words_ok)}abstract: ~{ab['words']} words (ICME target ~100-150), "
              f"{ab['lines']} lines, ink height {ab['ink_height_mm']} mm")

    if R["title_block"]:
        tb = R["title_block"]
        widths_ok = all(w <= 183.0 for w in tb["widths_mm"])
        print(f"{ok(widths_ok)}title block: {tb['rows']} row(s), first line y={tb['first_line_y_mm']} mm "
              f"(ieeeconf 10pt ref: ~20.2 mm), widths {tb['widths_mm']} mm (max 181.4), sizes {tb['sizes_pt']} pt")

    print(f"{ok(not pn)}page numbers found: {pn if pn else 'none'}")

    if hs["count"]:
        # ieeeconf.cls v1.1 stock template measures ~10.4pt above, ~3.6pt below (spec floor: 4.5pt / 3.2pt)
        sp_ok = hs["extra_above_pt"] >= 4.4 and hs["extra_below_pt"] >= 3.1
        print(f"{ok(sp_ok)}major heading spacing: {hs['count']} headings, median extra white above "
              f"{hs['extra_above_pt']} pt, below {hs['extra_below_pt']} pt "
              f"(ieeeconf.cls v1.1 stock: ~10.4 / 3.6 pt; class floor: 4.5 / 3.2 pt)")
    if hs["orphan_subsections"]:
        print(f"!! orphan subsection(s) {hs['orphan_subsections']} "
              f"(ieeeconf.cls forbids a single X.1 subsection without X.2)")

    fs = R["font_sizes"]
    print(f"{ok(fs['body_font_ok'])}body font: {fs['detected_body_pt']} pt "
          f"(required >= {fs['required_min_body_pt']} pt); histogram (>5 chars): {fs['histogram']}")
    if fs["below_8pt"]:
        print(f"    spans below 8.0pt (>8 chars): {fs['below_8pt_count']} "
              f"(8.0pt is standard for captions/tables/refs; <8pt is acceptable only inside dense table bodies or figures)")
        for s in fs["below_8pt"][:10]:
            print(f"      p{s['page']} {s['size']}pt  {s['text']}")


if __name__ == "__main__":
    main()
