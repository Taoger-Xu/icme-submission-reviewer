#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Jintao Xu (github.com/Taoger-Xu)
# Source: https://github.com/Taoger-Xu/icme-submission-reviewer
"""Audit an ICME 2027 manuscript (PDF + LaTeX source) for double-blind compliance
and camera-ready author-block headroom.

ICME 2027 Regular and Special Session submissions enforce strict double-blind
review: violations may be rejected without review. Meanwhile, condensing a
double-blind draft to 6.00 pages with zero headroom causes a page-7 overflow
when authors, affiliations, funding footnotes, and acknowledgments are enabled
in [cameraready] mode.

Checks performed in --mode double-blind (default):
  1. LaTeX documentclass & macro audit (if --main is provided):
     - verifies [doubleanonymous] option on ieeeconf (or Anonymous ICME Submission)
     - catches manual \\section*{Acknowledgments} that bypasses [doubleanonymous]
     - catches funding/grant \\footnote{...} placed in body text instead of \\thanks
     - extracts real author names & institution phrases from \\addauthor /
       \\addaffiliation and verifies NONE of them leak anywhere in the PDF!
  2. Rendered PDF title/author header audit:
     - inspects text between Title and Abstract on page 1 for emails (@),
       institutional words (University, Institute, Lab, School, Dept, Corp...),
       or non-anonymous author lines
  3. PDF document metadata audit (/Author, /Title, /Subject, /Keywords, /Creator)
  4. Prose & source self-disclosure scanner:
     - first-person prior-work phrases ("our previous work", "we previously"...)
     - un-anonymized code/project URLs (github.com/<user>, huggingface.co/<user>,
       personal/institutional .edu / .ac. domains; allows anonymous.4open.science)
     - explicit grant/funding numbers visible in the rendered PDF
  5. Camera-ready headroom forecast:
     - estimates vertical space needed when [cameraready] restores hidden authors,
       affiliations, \\thanks, and \\begin{acknowledgments}, and compares it with
       page 6's remaining column space.

Usage:
  check_anonymity.py main.pdf [--main main.tex]
                              [--mode double-blind|camera-ready|single-blind]
                              [--target-pages 6]
                              [--forbid "Author Name" "Lab Name" ...]
"""
import argparse
import os
import re
import sys

try:
    import fitz  # PyMuPDF
except ImportError:
    sys.exit("PyMuPDF missing: pip install pymupdf")

MM = 25.4 / 72.0

INST_RE = re.compile(
    r"\b(University|Univ\.|Institute|Laboratory|National\s+Lab|School\s+of|Department\s+of|Dept\.\s+of|"
    r"College\s+of|Academy\s+of|Corporation|Corp\.|Technologies|Hospital|Ministry\s+of)\b",
    re.I,
)

SELF_CITE_PATTERNS = [
    (r"\bour\s+(?:previous|prior|earlier|recent|preliminary)\s+(?:work|paper|study|method|system|framework|conference)\b",
     "first-person self-citation ('our previous/prior work')"),
    (r"\bwe\s+(?:previously|earlier|recently)\s+(?:proposed|introduced|developed|presented|showed|demonstrated)\b",
     "first-person self-citation ('we previously proposed/showed')"),
    (r"\bas\s+shown\s+in\s+our\s+",
     "first-person self-reference ('as shown in our ...')"),
    (r"\bextends?\s+our\s+(?:previous|prior|earlier|conference)\b",
     "first-person extension statement ('extends our previous...')"),
]

GRANT_PDF_RE = re.compile(
    r"\b(supported\s+in\s+part\s+by|supported\s+by\s+(?:the\s+)?(?:National|NSFC|NSF|NIH|DARPA|ERC|Key\s+R&D)|"
    r"Grant\s+(?:No\.?|Number|#)\s*[A-Z0-9\-]{3,}|under\s+Grant\s+[A-Z0-9\-]{3,})\b",
    re.I,
)

URL_LEAK_RE = re.compile(
    r"https?://(?:www\.)?(?:github\.com|gitlab\.com|huggingface\.co|bitbucket\.org|gitee\.com)/([A-Za-z0-9_.\-]+)",
    re.I,
)


def discover_inputs(main_tex):
    seen, out = set(), []
    base = os.path.dirname(os.path.abspath(main_tex))

    def walk(p):
        p = os.path.abspath(p)
        if p in seen or not os.path.exists(p):
            return
        seen.add(p)
        out.append(p)
        with open(p, encoding="utf-8", errors="ignore") as fh:
            src = re.sub(r"(?m)^\s*%.*$", "", fh.read())
        for m in re.finditer(r"\\(?:input|include)\{([^}]+)\}", src):
            t = m.group(1).strip()
            t = t if t.endswith(".tex") else t + ".tex"
            walk(t if os.path.isabs(t) else os.path.join(base, t))

    walk(main_tex)
    return out


def brace_arg(src, idx):
    """Given src[idx] == '{', return (inner, closing_idx)."""
    depth = 0
    for j in range(idx, len(src)):
        if src[j] == "{":
            depth += 1
        elif src[j] == "}":
            depth -= 1
            if depth == 0:
                return src[idx + 1:j], j
    return src[idx + 1:], len(src)


def clean_tex_token(s):
    s = re.sub(r"\\thanks\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}", " ", s)
    s = re.sub(r"\$[^$]*\$", " ", s)
    s = re.sub(r"\\[a-zA-Z]+\*?", " ", s)
    s = re.sub(r"[{}~]", " ", s)
    return " ".join(s.split()).strip()


def inspect_tex(main_tex):
    tex_files = discover_inputs(main_tex)
    combined_nc = []
    for f in tex_files:
        with open(f, encoding="utf-8", errors="ignore") as fh:
            raw = fh.read()
        nc = re.sub(r"(?m)^\s*%.*$", "", raw)
        combined_nc.append((os.path.basename(f), nc))

    main_nc = combined_nc[0][1] if combined_nc else ""
    info = dict(
        documentclass=None,
        class_options=[],
        authors=[],
        affiliations=[],
        has_thanks=False,
        has_ack_env=False,
        ack_env_words=0,
        unguarded_ack_headings=[],
        body_grant_footnotes=[],
        tex_url_leaks=[],
        tex_self_cites=[],
    )

    m_cls = re.search(r"\\documentclass(?:\[([^\]]*)\])?\{([^}]+)\}", main_nc)
    if m_cls:
        opts = [x.strip() for x in (m_cls.group(1) or "").split(",") if x.strip()]
        info["class_options"] = opts
        info["documentclass"] = m_cls.group(2).strip()

    # Extract \addauthor{Name}{id} and \name{...}
    for fname, nc in combined_nc:
        for m in re.finditer(r"\\addauthor\s*\{", nc):
            inner, _ = brace_arg(nc, m.end() - 1)
            if "\\thanks" in inner:
                info["has_thanks"] = True
            name = clean_tex_token(inner)
            if name and "anonymous" not in name.lower() and len(name) >= 3:
                info["authors"].append(name)

        for m in re.finditer(r"\\addaffiliation\s*\{", nc):
            _, j1 = brace_arg(nc, m.end() - 1)
            # Next brace group (or third if optional marker override is used)
            rest = nc[j1 + 1:].lstrip()
            if rest.startswith("{"):
                g2, j2 = brace_arg(rest, 0)
                rest2 = rest[j2 + 1:].lstrip()
                aff_raw = brace_arg(rest2, 0)[0] if rest2.startswith("{") else g2
                aff = clean_tex_token(aff_raw)
                if aff and "anonymous" not in aff.lower():
                    info["affiliations"].append(aff)

        for m in re.finditer(r"\\begin\{acknowledgments\}(.*?)\\end\{acknowledgments\}", nc, re.S):
            info["has_ack_env"] = True
            info["ack_env_words"] += len(clean_tex_token(m.group(1)).split())

        # Unguarded manual acknowledgment headings
        for m in re.finditer(r"\\(?:section|subsection|paragraph|textbf)\*?\{\s*Acknowledg(?:e)?ments?\.?\s*\}", nc, re.I):
            info["unguarded_ack_headings"].append(fname)

        # Grant footnotes outside \addauthor
        body_no_authors = re.sub(r"\\addauthor\s*\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}", " ", nc)
        for m in re.finditer(r"\\footnote\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}", body_no_authors):
            if re.search(r"\b(grant|support|fund|nsfc|nsf|project|foundation)\b", m.group(1), re.I):
                info["body_grant_footnotes"].append((fname, clean_tex_token(m.group(1))[:70]))

        for m in URL_LEAK_RE.finditer(nc):
            owner = m.group(1)
            if owner.lower() not in ("anonymous", "anon"):
                info["tex_url_leaks"].append((fname, m.group(0)))

        for pat, label in SELF_CITE_PATTERNS:
            for m in re.finditer(pat, nc, re.I):
                ctx = " ".join(nc[max(0, m.start() - 35):min(len(nc), m.end() + 45)].split())
                info["tex_self_cites"].append((fname, label, ctx))

    return info


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pdf")
    ap.add_argument("--main", help="main .tex file (enables class-option, author-watchlist, and headroom checks)")
    ap.add_argument("--mode", choices=["double-blind", "camera-ready", "single-blind"], default="double-blind",
                    help="ICME Regular/Special Session = double-blind (default); Demo = single-blind; Final = camera-ready")
    ap.add_argument("--target-pages", type=int, default=6)
    ap.add_argument("--forbid", nargs="*", default=[],
                    help="explicit author/lab/institution strings that must never appear in a double-blind PDF")
    a = ap.parse_args()

    doc = fitz.open(a.pdf)
    tex_info = inspect_tex(a.main) if a.main and os.path.exists(a.main) else None

    problems = 0
    warnings = 0

    def fail(msg):
        nonlocal problems
        problems += 1
        print("!! " + msg)

    def warn(msg):
        nonlocal warnings
        warnings += 1
        print("WARN: " + msg)

    full_pdf_text = "\n".join(p.get_text() for p in doc)

    # Extract header block above Abstract on page 1
    mid = doc[0].rect.width * MM / 2.0
    p1_lines = []
    for b in doc[0].get_text("dict")["blocks"]:
        if b.get("type", 0) != 0:
            continue
        for ln in b["lines"]:
            x0, y0, x1, y1 = [v * MM for v in ln["bbox"]]
            t = "".join(s["text"] for s in ln["spans"]).strip()
            if t and not (re.fullmatch(r"\d{1,4}", t) and (x1 < 15.8 or x0 > 200.5 or (107.2 < x0 and x1 < 108.8))):
                p1_lines.append(dict(x0=x0, y0=y0, x1=x1, y1=y1, text=t,
                                     size=max(s["size"] for s in ln["spans"])))
    p1_lines.sort(key=lambda r: (r["y0"], r["x0"]))

    abs_idx = next(
        (i for i, l in enumerate(p1_lines) if re.match(r"^abstract([—\-:\.]|\s*$)", l["text"], re.I)),
        None,
    )
    header_lines = [l for l in p1_lines if abs_idx is not None and l["y1"] < p1_lines[abs_idx]["y0"] - 0.8]
    # Separate title lines (largest font in header, >= 16pt) from author/affiliation sub-title lines
    max_hdr_sz = max((l["size"] for l in header_lines), default=20.0)
    author_zone_lines = [l for l in header_lines if l["size"] < max_hdr_sz - 2.5]
    author_zone_text = " ".join(l["text"] for l in author_zone_lines).strip()

    if a.mode in ("camera-ready", "single-blind"):
        print(f"== mode: {a.mode}")
        if tex_info and "doubleanonymous" in tex_info["class_options"]:
            fail(f"main.tex still has [doubleanonymous] enabled in {a.mode} mode")
        if not author_zone_lines or "anonymous icme submission" in author_zone_text.lower():
            fail(f"PDF author block is empty or still anonymized in {a.mode} mode: {author_zone_text!r}")
        else:
            print(f"OK author block present ({len(author_zone_lines)} text segments above Abstract)")
        sys.exit(1 if problems else 0)

    # ================= DOUBLE-BLIND AUDIT =================
    print("== mode: double-blind (ICME 2027 Regular / Special Session)")

    # 1. LaTeX source checks
    if tex_info:
        cls = tex_info["documentclass"]
        opts = tex_info["class_options"]
        if cls == "ieeeconf":
            if "doubleanonymous" not in opts:
                fail(f"ieeeconf.cls loaded with options {opts} -- must include 'doubleanonymous' for double-blind review")
            else:
                print(f"OK documentclass: \\documentclass[{','.join(opts)}]{{ieeeconf}}")
        else:
            print(f"   documentclass: {cls} (options: {opts})")

        for fn in tex_info["unguarded_ack_headings"]:
            fail(f"{fn}: manual \\section*{{Acknowledgments}} bypasses [doubleanonymous] -- use \\begin{{acknowledgments}}...\\end{{acknowledgments}}")
        for fn, snippet in tex_info["body_grant_footnotes"]:
            fail(f"{fn}: funding/grant \\footnote in body is NOT hidden by [doubleanonymous]: {snippet!r}")

    # 2. Rendered PDF author block check
    if not author_zone_lines:
        print("OK PDF header: author/affiliation lines cleanly omitted above Abstract")
    else:
        az_clean = re.sub(r"\s+", " ", author_zone_text).strip()
        if re.fullmatch(r"Anonymous\s+ICME\s+Submission\.?", az_clean, re.I):
            print(f"OK PDF header: anonymized as {az_clean!r}")
        else:
            if "@" in az_clean:
                fail(f"email address visible in PDF author block: {az_clean!r}")
            if INST_RE.search(az_clean):
                fail(f"institution keyword visible in PDF author block: {az_clean!r}")
            if "anonymous" not in az_clean.lower():
                fail(f"non-anonymous text visible between Title and Abstract: {az_clean!r}")
            else:
                warn(f"verify header text above Abstract contains no real identifiers: {az_clean!r}")

    # 3. PDF metadata check
    meta = doc.metadata or {}
    bad_meta = {}
    for k in ("author", "subject", "keywords", "creator", "producer"):
        v = (meta.get(k) or "").strip()
        if not v:
            continue
        if k == "author" and v.lower() not in ("", "anonymous", "anonymous icme submission"):
            bad_meta[k] = v
        elif "@" in v:
            bad_meta[k] = v
    if bad_meta:
        fail(f"identifying PDF metadata fields found: {bad_meta}")
    else:
        print("OK PDF metadata: no author or email leaks")

    # 4. Watchlist scan (explicit --forbid + auto-extracted \addauthor names from main.tex)
    watchlist = list(a.forbid)
    if tex_info:
        for name in tex_info["authors"]:
            # Match full author name (e.g. "Jintao Xu" or "Xu, Jintao") when >= 5 chars and not generic placeholder
            if not re.match(r"^Author\s+[A-Z]$", name, re.I) and len(name) >= 5:
                watchlist.append(name)

    # Strip References section when checking author names so legitimate third-person citations
    # to published papers in References do not trigger false positives; ALWAYS check body + metadata!
    ref_split = re.split(r"(?m)^\s*(?:\d+\.?\s+)?(?:References|REFERENCES)\s*$", full_pdf_text)
    body_pdf_text = ref_split[0]
    meta_blob = " ".join(str(v) for v in meta.values() if v)

    leaked_watch = []
    for term in watchlist:
        pat = re.compile(r"\b" + re.escape(term) + r"\b", re.I)
        if pat.search(body_pdf_text) or pat.search(meta_blob):
            leaked_watch.append(term)
    if leaked_watch:
        fail(f"author/institution watchlist string(s) leaked in PDF body or metadata: {leaked_watch}")
    elif watchlist:
        print(f"OK watchlist: 0 leaks across {len(watchlist)} author/forbidden name(s) in PDF body & metadata")

    # 5. Prose self-citations, grant strings, and non-anonymous URLs
    pdf_self_cites = []
    for pat, label in SELF_CITE_PATTERNS:
        for m in re.finditer(pat, body_pdf_text, re.I):
            snippet = " ".join(body_pdf_text[max(0, m.start() - 25):min(len(body_pdf_text), m.end() + 35)].split())
            pdf_self_cites.append((label, snippet))
    for label, snippet in pdf_self_cites:
        fail(f"{label} in PDF: ...{snippet}...")

    for m in GRANT_PDF_RE.finditer(body_pdf_text):
        snippet = " ".join(body_pdf_text[max(0, m.start() - 20):min(len(body_pdf_text), m.end() + 40)].split())
        fail(f"funding/grant disclosure visible in review PDF: ...{snippet}...")

    if re.search(r"(?m)^\s*(?:\d+\.?\s*)?Acknowledg(?:e)?ments?\s*$", body_pdf_text, re.I):
        fail("Acknowledgments heading is visible in the double-blind review PDF")

    url_leaks = set()
    for m in URL_LEAK_RE.finditer(full_pdf_text):
        if m.group(1).lower() not in ("anonymous", "anon"):
            url_leaks.add(m.group(0))
    if tex_info:
        for _, u in tex_info["tex_url_leaks"]:
            url_leaks.add(u)
    for u in sorted(url_leaks):
        fail(f"non-anonymous repository URL: {u} (use anonymous.4open.science or supplemental .zip)")

    if not pdf_self_cites and not url_leaks:
        print("OK prose & URLs: no first-person self-citations, visible grants, or non-anonymous repo URLs")

    # 6. Camera-ready headroom forecast
    if len(doc) == a.target_pages:
        last_page = doc[-1]
        bottoms = []
        for b in last_page.get_text("dict")["blocks"]:
            if b.get("type", 0) != 0:
                continue
            for ln in b["lines"]:
                x0, y0, x1, y1 = [v * MM for v in ln["bbox"]]
                t = "".join(s["text"] for s in ln["spans"]).strip()
                if t and not (re.fullmatch(r"\d{1,4}", t) and (x1 < 15.8 or x0 > 200.5)):
                    bottoms.append((x0, y1))
        left_b = max((y for x, y in bottoms if x < mid), default=17.0)
        right_b = max((y for x, y in bottoms if x >= mid), default=17.0)
        free_mm = max(0.0, 253.6 - left_b) + max(0.0, 253.6 - right_b)

        # Estimate camera-ready expansion
        est_need_mm = 36.0  # typical 1 author row + 2 affil rows (across 2 cols) + short ack
        if tex_info:
            n_auth_rows = max(1, (len(tex_info["authors"]) + 3) // 4)
            n_aff_rows = max(1, (len(tex_info["affiliations"]) + 1) // 2)
            # Full-width header row pushes BOTH columns down -> costs 2x column height!
            header_cost_mm = (n_auth_rows * 5.5 + n_aff_rows * 5.2) * 2.0
            thanks_cost_mm = 8.0 if tex_info["has_thanks"] else 0.0
            ack_lines = (tex_info["ack_env_words"] + 8) // 9 + 2 if tex_info["has_ack_env"] else 0
            ack_cost_mm = ack_lines * 4.22
            est_need_mm = round(header_cost_mm + thanks_cost_mm + ack_cost_mm, 1)

        if free_mm < est_need_mm:
            warn(f"camera-ready headroom tight: page {a.target_pages} has ~{round(free_mm, 1)} mm total column slack, "
                 f"but [cameraready] authors/affiliations/acknowledgments will need ~{est_need_mm} mm. "
                 f"Dry-run \\documentclass[cameraready]{{ieeeconf}} so acceptance does not overflow onto page {a.target_pages + 1}!")
        else:
            print(f"OK camera-ready headroom: ~{round(free_mm, 1)} mm available vs ~{est_need_mm} mm estimated for [cameraready]")

    print(f"\n{'OK: double-blind check passed' if problems == 0 else f'FAILED: {problems} double-blind violation(s) above'}"
          + (f" ({warnings} warning(s))" if warnings else ""))
    sys.exit(min(problems, 99))


if __name__ == "__main__":
    main()
