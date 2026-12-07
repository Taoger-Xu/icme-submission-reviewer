#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Jintao Xu (github.com/Taoger-Xu)
# Source: https://github.com/Taoger-Xu/icme-submission-reviewer
# Adapted from icassp-paper-condense (Copyright (c) 2026 WaIdo, MIT License)
"""Measure a directory of accepted ICME / IEEE SPS papers to establish an empirical baseline.

Prints per-PDF layout, typography, and prose-texture metrics so your manuscript
can be compared directly against accepted papers built on the same template class
(note `body_pt`: compare 10.0pt ieeeconf.cls papers separately from legacy 9.0pt
spconf.sty papers!):

  * pages, detected body font size (pt), title first-line y (mm), header row count
  * abstract word count and ink height (mm)
  * last-page right-column gap to text block (mm) and median reference entry gap (mm)
  * major-heading extra white above / below (pt, net of paragraph line gap)
  * smallest text span size, body semicolon/colon density per 1000 words, caption semicolon density
  * float & reference first-citation inversions

Usage:
  corpus_baseline.py papers/ICME/ [--also main.pdf]
"""
import argparse
import collections
import glob
import os
import re
import statistics as st
import sys

try:
    import fitz
except ImportError:
    sys.exit("PyMuPDF missing: pip install pymupdf")

from measure_layout import MM, analyze_headings, lines_of, ordered_column_text


def measure(pdf):
    d = fitz.open(pdf)
    mid = d[0].rect.width * MM / 2.0
    hs = analyze_headings(d)
    r = dict(file=os.path.basename(pdf), pages=len(d), body_pt=hs["body_pt"])

    # Title block & abstract on page 1
    p1_raw = lines_of(d[0], strip_lineno=True)
    left_raw = sorted([l for l in p1_raw if (l["x0"] + l["x1"]) / 2.0 < mid], key=lambda l: (l["y0"], l["x0"]))
    left = []
    for l in left_raw:
        if left and abs(l["y0"] - left[-1]["y0"]) < 1.2:
            left[-1]["y1"] = max(left[-1]["y1"], l["y1"])
            left[-1]["text"] = left[-1]["text"].rstrip() + " " + l["text"].lstrip()
            left[-1]["spans"] = left[-1]["spans"] + l["spans"]
        else:
            left.append(dict(l))
    try:
        i0 = next(i for i, l in enumerate(left) if re.match(r"^abstract([—\-:\.]|\s*$)", l["text"].strip(), re.I))
        i1 = next(
            i for i, l in enumerate(left)
            if i > i0 and (
                re.match(r"^(?:index terms|keywords)\b", l["text"].strip(), re.I)
                or re.match(r"^(?:1\.?|I\.?)\s+[A-Z]", l["text"].strip())
            )
        )
        inline_abs = not re.fullmatch(r"abstract\.?", left[i0]["text"].strip(), re.I)
        ab = left[i0:i1] if inline_abs else left[i0 + 1:i1]
        ab_txt = re.sub(r"^abstract[—\-:\.\s]+", "", " ".join(l["text"].strip() for l in ab), flags=re.I)
        r["abs_words"] = len(re.findall(r"[A-Za-z0-9][A-Za-z0-9\-]*", ab_txt))
        r["abs_mm"] = round(ab[-1]["y1"] - ab[0]["y0"], 1) if ab else None
        tb_raw = sorted([l for l in p1_raw if l["y1"] < left[i0]["y0"] - 0.8], key=lambda l: l["y0"])
        tb_rows = []
        for l in tb_raw:
            if not tb_rows or abs(l["y0"] - tb_rows[-1]["y0"]) >= 1.2:
                tb_rows.append(l)
        r["title_y"] = round(tb_rows[0]["y0"], 1) if tb_rows else None
        r["tb_rows"] = len(tb_rows)
    except StopIteration:
        r.update(abs_words=None, abs_mm=None, title_y=None, tb_rows=None)

    # Column bottoms & last gap
    bottoms = []
    for p in d:
        ls = lines_of(p, strip_lineno=True)
        L = [l["y1"] for l in ls if (l["x0"] + l["x1"]) / 2.0 < mid]
        Rr = [l["y1"] for l in ls if (l["x0"] + l["x1"]) / 2.0 >= mid]
        bottoms.append((max(L) if L else 0.0, max(Rr) if Rr else 0.0))
    ref_b = max(b for pair in bottoms[:-1] for b in pair) if len(bottoms) > 1 else max(bottoms[0])
    last_b = bottoms[-1][1] or bottoms[-1][0]
    r["last_gap_mm"] = round(ref_b - last_b, 1) if last_b else None

    # Reference entry vertical gap proxy (mm)
    gaps = []
    for p in d[max(0, len(d) - 2):]:
        prev, prevcol = None, None
        for l in sorted(lines_of(p, strip_lineno=True), key=lambda l: ((l["x0"] + l["x1"]) / 2.0 >= mid, l["y0"])):
            col = (l["x0"] + l["x1"]) / 2.0 >= mid
            if re.match(r"^\[\d+\]", l["text"].strip()) and prev is not None and prevcol == col:
                g = l["y0"] - prev
                if 0 < g < 8:
                    gaps.append(g)
            prev, prevcol = l["y1"], col
    r["ref_gap_mm"] = round(st.median(gaps), 2) if gaps else None

    # Font sizes & split body/caption punctuation ledgers
    sizes = collections.Counter()
    cap_chunks, body_chunks = [], []
    for pi, p in enumerate(d):
        for l in lines_of(p, strip_lineno=True):
            for s in l["spans"]:
                if len(s["text"].strip()) > 3:
                    sizes[round(s["size"], 1)] += 1
        for b in p.get_text("dict")["blocks"]:
            if b.get("type", 0) != 0:
                continue
            t = "".join("".join(sp["text"] for sp in ln["spans"]) for ln in b["lines"])
            if re.match(r"\s*(?:Fig|Figure|Table|Tab)\s*\.?\s*\d", t, re.I):
                cap_chunks.append(t)
            else:
                body_chunks.append(t)

    texts = ordered_column_text(d)
    full_ordered = "\n".join(texts)
    ref_matches = list(re.finditer(r"(?m)^\s*(?:\d+\.?\s+|[IVX]+\.?\s+)?(?:REFERENCES|References)\s*$", full_ordered))
    body_upto_refs = full_ordered[:ref_matches[-1].start()] if ref_matches else full_ordered

    strip_cites = lambda x: re.sub(r"\[\d+[^\]]*\]", "", x)
    body_only = strip_cites(body_upto_refs)
    caps_only = strip_cites("".join(cap_chunks))
    bw = len(re.findall(r"[A-Za-z][A-Za-z-]+", body_only)) or 1
    cw = len(re.findall(r"[A-Za-z][A-Za-z-]+", caps_only)) or 1

    r["semi_per_k"] = round(1000.0 * body_only.count(";") / bw, 2)
    r["colon_per_k"] = round(1000.0 * body_only.count(":") / bw, 2)
    r["cap_semi_per_k"] = round(1000.0 * caps_only.count(";") / cw, 2)
    r["min_size"] = min(sizes) if sizes else None

    seq = []
    for m in re.finditer(r"\b(Figs?|Figures?|Tables?)\.?\s*(\d+)", body_upto_refs):
        tag = ("F" if m.group(1).lower().startswith("fig") else "T") + m.group(2)
        if tag not in seq:
            seq.append(tag)
    fn = [int(s[1:]) for s in seq if s[0] == "F"]
    tn = [int(s[1:]) for s in seq if s[0] == "T"]
    r["float_inv"] = (
        sum(1 for i in range(len(fn) - 1) if fn[i + 1] < fn[i])
        + sum(1 for i in range(len(tn) - 1) if tn[i + 1] < tn[i])
    )

    order = []
    for m in re.finditer(r"\[(\d+(?:\s*[-–,]\s*\d+)*)\]", body_upto_refs):
        raw_ints = [int(x) for x in re.findall(r"\d+", m.group(1))]
        if 0 in raw_ints or (len(raw_ints) >= 3 and len(set(raw_ints)) < len(raw_ints)) or any(x > 90 for x in raw_ints):
            continue
        for n in raw_ints:
            if n not in order:
                order.append(n)
    r["ref_inv"] = sum(1 for i in range(len(order) - 1) if order[i + 1] < order[i])
    r["head_ab_pt"] = hs["extra_above_pt"]
    r["head_be_pt"] = hs["extra_below_pt"]
    return r


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("corpus_dir")
    ap.add_argument("--also", nargs="*", default=[], help="extra PDFs (e.g. main.pdf) appended below corpus")
    a = ap.parse_args()

    pdfs = sorted(glob.glob(os.path.join(a.corpus_dir, "*.pdf")))
    if not pdfs:
        sys.exit("no PDFs found in " + a.corpus_dir)

    rows = [measure(p) for p in pdfs]
    extra = [measure(p) for p in a.also]
    cols = [
        "pages", "body_pt", "title_y", "tb_rows", "abs_words", "abs_mm",
        "last_gap_mm", "ref_gap_mm", "head_ab_pt", "head_be_pt", "min_size",
        "semi_per_k", "colon_per_k", "cap_semi_per_k", "float_inv", "ref_inv",
    ]
    hdr = f"{'file':24s} " + " ".join(f"{c:>11s}" for c in cols)
    print(hdr)
    for r in rows + extra:
        print(f"{r['file'][:24]:24s} " + " ".join(f"{str(r.get(c)):>11s}" for c in cols))
    print("-" * len(hdr))
    for lab, fn in (("median", st.median), ("max", max), ("min", min)):
        vals = []
        for c in cols:
            xs = [r[c] for r in rows if isinstance(r.get(c), (int, float))]
            vals.append(f"{fn(xs):>11.2f}" if xs else f"{'':>11s}")
        print(f"{lab:24s} " + " ".join(vals))


if __name__ == "__main__":
    main()
