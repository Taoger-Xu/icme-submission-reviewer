#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Jintao Xu (github.com/Taoger-Xu)
# Source: https://github.com/Taoger-Xu/icme-submission-reviewer
# Adapted from icassp-paper-condense (Copyright (c) 2026 WaIdo, MIT License)
"""Audit citations and bibliography hygiene for an ICME 2027 LaTeX manuscript
(optimized for IEEEtran.bst as well as legacy IEEEbib.bst).

Catches silent BibTeX and citation failures that pdflatex will not report:
  * every \\cite key resolves to a .bib entry (ignoring \\bstctlcite control entries)
  * every .bbl \\bibitem is cited at least once, and .bbl count matches cited keys
  * '%' comment lines inside an @entry{...} block (causes BibTeX to drop/truncate entries!)
  * manual 'and others' on short author lists vs. IEEEtran.bst automatic >6-author et al.
  * entries missing a year, or missing pages/volume when not arXiv/misc/electronic
  * duplicate titles across distinct citation keys
  * (~80 chars) prose context before each \\cite so mis-keyed citations stand out

Usage:
  check_citations.py --main main.tex [--bbl main.bbl] [--bib refs.bib ...] [--quiet-contexts]
"""
import argparse
import os
import re
import sys


def discover_inputs(main_tex):
    seen, out = set(), []
    base = os.path.dirname(os.path.abspath(main_tex))

    def walk(p):
        p = os.path.abspath(p)
        if p in seen or not os.path.exists(p):
            return
        seen.add(p)
        out.append(p)
        src = re.sub(r"(?m)^\s*%.*$", "", open(p, errors="ignore").read())
        for m in re.finditer(r"\\(?:input|include)\{([^}]+)\}", src):
            t = m.group(1).strip()
            t = t if t.endswith(".tex") else t + ".tex"
            walk(t if os.path.isabs(t) else os.path.join(base, t))

    walk(main_tex)
    return out


def parse_bib(path):
    """Parse .bib entries into {key: {field: value}} + list of keys with '%' inside @entry{...}."""
    text = open(path, errors="ignore").read()
    entries, percent_inside = {}, []
    for m in re.finditer(r"@(\w+)\s*\{\s*([^,\s]+)\s*,", text):
        etype, key = m.group(1).lower(), m.group(2)
        if etype in ("string", "preamble", "comment"):
            continue
        depth = 0
        end_j = len(text)
        for j in range(text.index("{", m.start()), len(text)):
            if text[j] == "{":
                depth += 1
            elif text[j] == "}":
                depth -= 1
                if depth == 0:
                    end_j = j
                    break
        body = text[m.end():end_j]
        if re.search(r"(?m)^\s*%", body):
            percent_inside.append(key)
        fields = {}
        for fm in re.finditer(r"(\w+)\s*=\s*(\{(?:[^{}]|\{(?:[^{}]|\{[^{}]*\})*\})*\}|\"[^\"]*\"|[^,\n]+)", body):
            v = fm.group(2).strip().strip(",").strip()
            if v[:1] in "{\"" and v[-1:] in "}\"":
                v = v[1:-1]
            fields[fm.group(1).lower()] = re.sub(r"\s+", " ", v)
        fields["_type"] = etype
        entries[key] = fields
    return entries, percent_inside


def author_count(author_field):
    if not author_field:
        return 0, False
    parts = [p.strip() for p in re.split(r"\s+and\s+", author_field) if p.strip()]
    return len(parts), any(p.lower() == "others" for p in parts)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--main", required=True)
    ap.add_argument("--bbl")
    ap.add_argument("--bib", nargs="*")
    ap.add_argument("--max-authors", type=int, default=6,
                    help="IEEE rule: list up to 6 authors in full, >6 as First Author et al.")
    ap.add_argument("--quiet-contexts", action="store_true")
    a = ap.parse_args()

    base = os.path.dirname(os.path.abspath(a.main))
    tex_files = discover_inputs(a.main)
    main_src = re.sub(r"(?m)^\s*%.*$", "", open(a.main, errors="ignore").read())

    bst_m = re.search(r"\\bibliographystyle\{([^}]+)\}", main_src)
    bst_name = bst_m.group(1).strip() if bst_m else "IEEEtran"
    uses_ieeetran_bst = "ieeetran" in bst_name.lower()

    bibs = a.bib
    if not bibs:
        m = re.search(r"\\bibliography\{([^}]+)\}", main_src)
        bibs = [
            os.path.join(base, b.strip() + ("" if b.strip().endswith(".bib") else ".bib"))
            for b in m.group(1).split(",")
        ] if m else []
    bbl = a.bbl or os.path.splitext(a.main)[0] + ".bbl"

    # ---- collect \cite and \bstctlcite keys -------------------------------
    uses = {}
    bstctl_keys = set()
    for f in tex_files:
        src_nc = re.sub(r"(?m)^\s*%.*$", "", open(f, errors="ignore").read())
        for m in re.finditer(r"\\bstctlcite\{([^}]*)\}", src_nc):
            for k in m.group(1).split(","):
                if k.strip():
                    bstctl_keys.add(k.strip())
        for m in re.finditer(r"\\cite[tp]?\*?(?:\[[^\]]*\])?\{([^}]*)\}", src_nc):
            ctx = re.sub(r"\s+", " ", src_nc[max(0, m.start() - 90):m.start()]).strip()[-80:]
            for k in m.group(1).split(","):
                if k.strip():
                    uses.setdefault(k.strip(), []).append((os.path.basename(f), ctx))

    # ---- .bbl items (either external .bbl or inline \begin{thebibliography}) ----
    order = []
    if os.path.exists(bbl):
        order = re.findall(r"\\bibitem(?:\[[^\]]*\])?\{([^}]*)\}", open(bbl, errors="ignore").read())
    else:
        for f in tex_files:
            src_nc = re.sub(r"(?m)^\s*%.*$", "", open(f, errors="ignore").read())
            if "\\begin{thebibliography}" in src_nc:
                order += re.findall(r"\\bibitem(?:\[[^\]]*\])?\{([^}]*)\}", src_nc)
    num = {k: i + 1 for i, k in enumerate(order)}

    entries, percent_keys = {}, []
    for b in bibs:
        if os.path.exists(b):
            e, p = parse_bib(b)
            entries.update(e)
            percent_keys += p
        else:
            print(f"!! bib file not found: {b}")

    problems = 0
    manual_others = []
    long_author_lists_legacy = []

    def flag(msg):
        nonlocal problems
        problems += 1
        print("!! " + msg)

    print(f"tex files: {len(tex_files)}   bst: {bst_name}   bib files: {len(bibs)}   "
          f"bbl items: {len(order)}   distinct cited keys: {len(uses)}")

    if order and len(order) != len(uses):
        flag(f"bibliography has {len(order)} items but {len(uses)} distinct keys are cited")
    for k in bstctl_keys:
        if entries and k not in entries:
            flag(f"\\bstctlcite key not found in .bib: {k}")
    for k in uses:
        if bibs and entries and k not in entries:
            flag(f"cited key not in any .bib: {k}")
        if order and k not in num:
            flag(f"cited key missing from .bbl (did BibTeX skip it?): {k}")
    for k in order:
        if k not in uses:
            flag(f"uncited bibliography item: {k}")
    for k in percent_keys:
        if k in uses or k in bstctl_keys:
            flag(f"'%' comment inside @entry body -> BibTeX silently skips/corrupts it: {k}")

    # ---- per-entry hygiene ------------------------------------------------
    titles = {}
    url_bloat_count = 0
    for k, e in entries.items():
        if k not in uses or e.get("_type") == "ieeetranbstctl":
            continue
        n, has_others = author_count(e.get("author", ""))
        if has_others:
            manual_others.append((k, n))
        elif n > a.max_authors and not uses_ieeetran_bst:
            long_author_lists_legacy.append((k, n))
            flag(f"{k}: {n} authors in full under {bst_name} (legacy bst will not auto-truncate >{a.max_authors})")

        if not e.get("year"):
            flag(f"{k}: missing year")
        v = (e.get("journal", "") + " " + e.get("booktitle", "") + " " + e.get("howpublished", "")).lower()
        is_preprint = (
            e["_type"] in ("misc", "unpublished", "electronic", "online")
            or "arxiv" in v
            or "arxiv" in e.get("eprint", "").lower()
        )
        if not e.get("pages") and not is_preprint:
            flag(f"{k}: missing pages ({e['_type']}, {v.strip()[:40]})")
        if (e.get("url") or e.get("doi")) and not is_preprint:
            url_bloat_count += 1

        t = re.sub(r"\W", "", e.get("title", "").lower())[:55]
        if t:
            titles.setdefault(t, []).append(k)

    for _, ks in titles.items():
        if len(ks) > 1:
            flag(f"duplicate title across distinct keys: {ks}")

    if manual_others:
        print(f"info: {len(manual_others)} cited entry/entries hard-code 'and others' in .bib: {[k for k, _ in manual_others]}\n"
              f"      (IEEEtran.bst truncates >{a.max_authors} authors automatically; confirm none of these actually has <={a.max_authors} authors.)")
    if uses_ieeetran_bst and url_bloat_count >= 3 and not bstctl_keys:
        print(f"tip:  {url_bloat_count} published .bib entries carry url/doi fields. If References need space compression,\n"
              f"      add an @IEEEtranBSTCTL entry with CTLuse_url=\"no\" (saves lines cleanly without editing prose).")

    if not a.quiet_contexts:
        print("\n  #  key                     where            context before \\cite")
        for k in (order if order else sorted(uses)):
            if k not in uses:
                continue
            for i, (f, ctx) in enumerate(uses[k]):
                print(f"{(num.get(k, '?') if i == 0 else ''):>3} {(k if i == 0 else ''):24s} {f[:16]:16s} ...{ctx}")

    print(f"\n{'OK: no citation problems found' if problems == 0 else f'{problems} citation problem(s) above'}")
    sys.exit(min(problems, 99))


if __name__ == "__main__":
    main()
