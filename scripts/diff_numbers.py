#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Jintao Xu (github.com/Taoger-Xu)
# Source: https://github.com/Taoger-Xu/icme-submission-reviewer
# Adapted from icassp-paper-condense (Copyright (c) 2026 WaIdo, MIT License)
"""List every number that disappeared from, or appeared in, an ICME PDF between two builds.

Last safety gate after any edit: compares all pages (default: 6) of the previous
PDF snapshot and the current build, stripping margin review line numbers so
[doubleanonymous] <-> [cameraready] switches do not pollute the diff.

Every entry in the 'lost' list must be explainable (e.g., a renumbered citation);
any unexplained loss means an experimental metric or hyperparameter was deleted!

Usage:
  diff_numbers.py old.pdf new.pdf [--pages 6] [--min-digits 2]

Requires PyMuPDF.
"""
import argparse
import collections
import re
import sys

try:
    import fitz  # PyMuPDF
except ImportError:
    sys.exit("PyMuPDF missing: pip install pymupdf")

MM = 25.4 / 72.0
COL_LEFT_MIN_MM = 15.8
COL_LEFT_MAX_MM = 107.2
COL_RIGHT_MIN_MM = 108.8
COL_RIGHT_MAX_MM = 200.5


def clean_page_text(page):
    chunks = []
    for b in page.get_text("dict")["blocks"]:
        if b.get("type", 0) != 0:
            continue
        for ln in b["lines"]:
            x0, _, x1, _ = [v * MM for v in ln["bbox"]]
            txt = "".join(s["text"] for s in ln["spans"])
            t = txt.strip()
            if not t:
                continue
            if re.fullmatch(r"\d{1,4}", t):
                in_l = COL_LEFT_MIN_MM <= x0 and x1 <= COL_LEFT_MAX_MM
                in_r = COL_RIGHT_MIN_MM <= x0 and x1 <= COL_RIGHT_MAX_MM
                if not (in_l or in_r):
                    continue
            chunks.append(txt)
    return "\n".join(chunks)


def numbers(pdf, pages, min_digits):
    doc = fitz.open(pdf)
    t = "\n".join(clean_page_text(doc[i]) for i in range(min(pages, len(doc)))).replace("−", "-")
    dec = re.findall(r"-?\d+\.\d+", t)
    # Remove decimals first so their integer/fractional parts aren't double-counted as integers
    t_no_dec = re.sub(r"-?\d+\.\d+", " ", t)
    ints = re.findall(r"\b\d{%d,}\b" % min_digits, t_no_dec)
    return collections.Counter(dec), collections.Counter(ints)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("old")
    ap.add_argument("new")
    ap.add_argument("--pages", type=int, default=6, help="compare the first N pages (ICME default: 6)")
    ap.add_argument("--min-digits", type=int, default=2)
    a = ap.parse_args()

    od, oi = numbers(a.old, a.pages, a.min_digits)
    nd, ni = numbers(a.new, a.pages, a.min_digits)

    def show(label, old, new):
        lost = sorted((k, old[k], new[k]) for k in old if new[k] < old[k])
        gained = sorted((k, old[k], new[k]) for k in new if new[k] > old[k])
        print(f"{label}: lost {len(lost)}, gained {len(gained)}")
        for k, o, n in lost:
            print(f"   - {k}  ({o} -> {n})")
        for k, o, n in gained:
            print(f"   + {k}  ({o} -> {n})")
        return len(lost) + len(gained)

    changed = show("decimals", od, nd) + show("integers", oi, ni)
    print("\nexplain every line above before accepting the edit." if changed else "\nno numeric change on the compared pages.")


if __name__ == "__main__":
    main()
