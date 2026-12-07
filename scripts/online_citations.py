#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Jintao Xu (github.com/Taoger-Xu)
# Source: https://github.com/Taoger-Xu/icme-submission-reviewer
"""Offline structural audit and online Crossref / arXiv verification for BibTeX citations.

Designed to prevent two distinct classes of bibliography failures before ICME submission:
  1. Silent BibTeX defects ('%' inside @entry{...} dropping entries, missing keys,
     duplicate DOIs/titles, placeholder strings like TODO/TBD).
  2. Hallucinated or mismatched AI-generated references: queries Crossref and arXiv
     using Python's standard library only. Distinguishes authoritative MISMATCH (FAIL)
     from inconclusive UNVERIFIED (BLOCK for manual evidence), never falsely accusing
     an offline or unindexed record of fabrication.

Can be imported by scripts/audit.py or run directly:
  python3 scripts/online_citations.py --main main.tex [--online] [--json]
"""
from __future__ import annotations

import argparse
import concurrent.futures
import difflib
import http.client
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Callable

USER_AGENT = "icme-submission-reviewer/1.0 (https://github.com/Taoger-Xu/icme-submission-reviewer)"
PLACEHOLDER_TOKENS = {"todo", "tbd", "xxx", "placeholder", "citation needed", "insert title"}


def normalize_text(val: str) -> str:
    val = re.sub(r"\\[a-zA-Z]+\*?(?:\[[^\]]*\])?", " ", val)
    val = val.replace("{", " ").replace("}", " ").replace("~", " ")
    val = unicodedata.normalize("NFKD", val).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", " ", val.lower()).strip()


def strip_tex_comments(text: str) -> str:
    lines = [re.sub(r"(?<!\\)%.*$", "", ln) for ln in text.splitlines()]
    joined = "\n".join(lines)
    prev = None
    while prev != joined:
        prev = joined
        joined = re.sub(r"\\iffalse\b.*?\\fi\b", "", joined, flags=re.S)
    return joined


def collect_active_tex(main_tex: Path) -> tuple[str, list[Path]]:
    visited: set[Path] = set()
    ordered: list[Path] = []
    chunks: list[str] = []

    def walk(p: Path) -> None:
        p = p.resolve()
        if p in visited or not p.exists():
            return
        visited.add(p)
        ordered.append(p)
        cleaned = strip_tex_comments(p.read_text(encoding="utf-8", errors="replace"))
        chunks.append(cleaned)
        for target in re.findall(r"\\(?:input|include)\{([^}]+)\}", cleaned):
            t = target.strip()
            cand = p.parent / (t if t.endswith(".tex") else t + ".tex")
            walk(cand)

    walk(main_tex)
    return "\n".join(chunks), ordered


def extract_cited_keys(source: str) -> tuple[list[str], set[str]]:
    cited: set[str] = set()
    bstctl: set[str] = set()
    for grp in re.findall(r"\\bstctlcite\{([^}]+)\}", source):
        for k in grp.split(","):
            if k.strip():
                bstctl.add(k.strip())
    for grp in re.findall(r"\\cite[a-zA-Z]*\*?(?:\s*\[[^\]]*\]){0,2}\s*\{([^}]+)\}", source):
        for k in grp.split(","):
            k = k.strip()
            if k and k != "*" and k not in bstctl:
                cited.add(k)
    return sorted(cited), bstctl


def _iter_bib_blocks(raw: str) -> list[tuple[str, str]]:
    blocks: list[tuple[str, str]] = []
    pos = 0
    pat = re.compile(r"@([a-zA-Z]+)\s*([\{\(])")
    while m := pat.search(raw, pos):
        etype = m.group(1).lower()
        open_ch = m.group(2)
        close_ch = "}" if open_ch == "{" else ")"
        depth = 1
        in_quote = False
        esc = False
        idx = m.end()
        while idx < len(raw) and depth > 0:
            ch = raw[idx]
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_quote = not in_quote
            elif not in_quote and ch == open_ch:
                depth += 1
            elif not in_quote and ch == close_ch:
                depth -= 1
            idx += 1
        if depth == 0:
            blocks.append((etype, raw[m.end():idx - 1]))
            pos = idx
        else:
            pos = m.end()
    return blocks


def _split_bib_fields(body: str) -> list[str]:
    parts: list[str] = []
    start = 0
    depth = 0
    in_quote = False
    esc = False
    for i, ch in enumerate(body):
        if esc:
            esc = False
        elif ch == "\\":
            esc = True
        elif ch == '"':
            in_quote = not in_quote
        elif not in_quote and ch == "{":
            depth += 1
        elif not in_quote and ch == "}":
            depth = max(0, depth - 1)
        elif ch == "," and not in_quote and depth == 0:
            parts.append(body[start:i])
            start = i + 1
    parts.append(body[start:])
    return parts


def _unwrap_val(v: str) -> str:
    v = v.strip().rstrip(",").strip()
    while len(v) >= 2 and ((v[0] == "{" and v[-1] == "}") or (v[0] == '"' and v[-1] == '"')):
        v = v[1:-1].strip()
    return re.sub(r"\s+", " ", v)


def parse_bib_files(bib_paths: list[Path]) -> tuple[dict[str, dict], list[str], list[str]]:
    entries: dict[str, dict] = {}
    duplicates: list[str] = []
    percent_traps: list[str] = []
    for path in bib_paths:
        if not path.exists():
            continue
        raw = path.read_text(encoding="utf-8", errors="replace")
        for etype, block in _iter_bib_blocks(raw):
            if etype in {"comment", "preamble", "string"}:
                continue
            parts = _split_bib_fields(block)
            key = parts[0].strip() if parts else ""
            if not key:
                continue
            if re.search(r"(?m)^\s*%", block):
                percent_traps.append(key)
            fields: dict[str, str] = {}
            for p in parts[1:]:
                if "=" not in p:
                    continue
                fk, fv = p.split("=", 1)
                fields[fk.strip().lower()] = _unwrap_val(fv)
            rec = {"key": key, "entry_type": etype, "bib_file": str(path), **fields}
            if key in entries:
                duplicates.append(key)
            else:
                entries[key] = rec
    return entries, sorted(set(duplicates)), sorted(set(percent_traps))


def extract_doi(entry: dict) -> str | None:
    cand = entry.get("doi", "")
    if not cand:
        m = re.search(r"(?:doi\.org/|doi:\s*)(10\.\d{4,9}/[^\s\}]+)", entry.get("url", ""), re.I)
        cand = m.group(1) if m else ""
    cand = re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", cand.strip(), flags=re.I)
    return cand.rstrip(".,;)") or None


def extract_arxiv_id(entry: dict) -> str | None:
    for field in ("eprint", "url", "journal", "note", "howpublished"):
        raw = entry.get(field, "")
        m = re.search(r"(?:arxiv[:./\s]+|abs/)(\d{4}\.\d{4,5}(?:v\d+)?)", raw, re.I)
        if m:
            return m.group(1)
        if field == "eprint" and re.fullmatch(r"\d{4}\.\d{4,5}(?:v\d+)?", raw.strip()):
            return raw.strip()
    return None


def _item(key: str, status: str, check: str, evidence: str, gate_effect: str) -> dict:
    return {"key": key, "status": status, "check": check, "evidence": evidence, "gate_effect": gate_effect}


def _summarize(items: list[dict], cited_keys: list[str]) -> dict:
    return {
        "cited": len(cited_keys),
        "verified": sum(x["status"] == "VERIFIED" for x in items),
        "mismatch": sum(x["status"] == "MISMATCH" for x in items),
        "unverified": sum(x["status"] == "UNVERIFIED" for x in items),
    }


def offline_citation_audit(source: str, bib_paths: list[Path]) -> dict:
    cited_keys, bstctl_keys = extract_cited_keys(source)
    entries, duplicates, percent_traps = parse_bib_files(bib_paths)
    items: list[dict] = []

    for key in cited_keys:
        if key not in entries:
            items.append(_item(key, "MISMATCH", "missing-bib-key",
                               f"Cited key `{key}` is absent from active .bib files.", "FAIL"))
    for key in bstctl_keys:
        if entries and key not in entries:
            items.append(_item(key, "MISMATCH", "missing-bstctl-key",
                               f"\\bstctlcite key `{key}` is absent from active .bib files.", "FAIL"))
    for key in percent_traps:
        if key in cited_keys or key in bstctl_keys:
            items.append(_item(key, "MISMATCH", "percent-comment-in-entry",
                               f"Entry `{key}` contains a `%` line inside braces; BibTeX silently drops/corrupts it.", "FAIL"))
    for key in duplicates:
        if key in cited_keys:
            items.append(_item(key, "UNVERIFIED", "duplicate-bib-key",
                               f"BibTeX key `{key}` is defined multiple times.", "BLOCK"))

    doi_map: dict[str, list[str]] = defaultdict(list)
    title_map: dict[str, list[str]] = defaultdict(list)
    max_valid_year = datetime.now().year + 2

    for key in cited_keys:
        entry = entries.get(key)
        if not entry or entry.get("entry_type") == "ieeetranbstctl":
            continue
        title = entry.get("title", "")
        author = entry.get("author", "")
        year = entry.get("year", "")
        norm_title = normalize_text(title)

        if not title or (not author and entry["entry_type"] not in {"misc", "online", "electronic", "manual"}):
            items.append(_item(key, "UNVERIFIED", "missing-core-metadata",
                               "Entry is missing title or author.", "BLOCK"))
        if any(tok in norm_title for tok in PLACEHOLDER_TOKENS):
            items.append(_item(key, "MISMATCH", "placeholder-metadata",
                               f"Placeholder token found in title: `{title}`.", "FAIL"))
        if not year:
            items.append(_item(key, "UNVERIFIED", "missing-year", "Entry has no `year` field.", "BLOCK"))
        elif not re.fullmatch(r"\d{4}", year.strip()) or not (1850 <= int(year.strip()) <= max_valid_year):
            items.append(_item(key, "UNVERIFIED", "implausible-year", f"Implausible year `{year}`.", "BLOCK"))

        doi = extract_doi(entry)
        if doi:
            doi_map[doi.lower()].append(key)
            if not re.fullmatch(r"10\.\d{4,9}/\S+", doi, re.I):
                items.append(_item(key, "UNVERIFIED", "malformed-doi", f"Malformed DOI `{doi}`.", "BLOCK"))
        if norm_title:
            title_map[norm_title].append(key)

    for doi, ks in doi_map.items():
        if len(ks) > 1:
            for k in ks:
                items.append(_item(k, "UNVERIFIED", "duplicate-doi",
                                   f"DOI `{doi}` is shared across cited keys: {', '.join(ks)}.", "BLOCK"))
    for _, ks in title_map.items():
        if len(ks) > 1:
            for k in ks:
                items.append(_item(k, "UNVERIFIED", "duplicate-title",
                                   f"Identical title shared across cited keys: {', '.join(ks)}.", "BLOCK"))

    return {
        "mode": "offline",
        "cited_keys": cited_keys,
        "entries": entries,
        "items": items,
        "summary": _summarize(items, cited_keys),
    }


def default_http_fetch(url: str, accept: str, timeout: float = 5.5) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": accept, "Connection": "close"})
    for attempt in range(2):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except urllib.error.HTTPError as err:
            if err.code not in {429, 500, 502, 503, 504} or attempt == 1:
                raise
        except (urllib.error.URLError, http.client.HTTPException, TimeoutError, OSError):
            if attempt == 1:
                raise
        time.sleep(0.35 * (attempt + 1))
    raise RuntimeError("HTTP retry exhausted")


def _first_author_surname(entry: dict) -> str:
    first = entry.get("author", "").split(" and ")[0].strip()
    if not first:
        return ""
    if "," in first:
        surname = first.split(",", 1)[0]
    else:
        toks = first.split()
        surname = toks[-1] if toks else ""
    return normalize_text(surname)


def _compare_record(entry: dict, remote_title: str, remote_year: str, remote_surname: str) -> tuple[str, str]:
    local_title = normalize_text(entry.get("title", ""))
    sim = difflib.SequenceMatcher(None, local_title, normalize_text(remote_title)).ratio()
    local_year = re.sub(r"\D", "", entry.get("year", ""))
    year_ok = (not local_year or not remote_year or abs(int(local_year) - int(remote_year)) <= 2)
    local_surname = _first_author_surname(entry)
    author_ok = (not local_surname or not remote_surname or local_surname == normalize_text(remote_surname))

    detail = f"title_sim={sim:.2f}, year_ok={year_ok}, first_author_ok={author_ok}"
    if sim >= 0.85 and year_ok and author_ok:
        return "VERIFIED", detail
    if sim < 0.52 or (sim < 0.75 and not year_ok and not author_ok):
        return "MISMATCH", detail
    return "UNVERIFIED", detail


def _query_crossref(entry: dict, fetch_fn: Callable[[str, str], bytes]) -> tuple[str, str]:
    doi = extract_doi(entry)
    if doi:
        url = "https://api.crossref.org/works/" + urllib.parse.quote(doi, safe="")
    else:
        title = entry.get("title", "")
        if not title:
            return "UNVERIFIED", "No title or DOI available for Crossref lookup."
        params = urllib.parse.urlencode({"query.title": title, "rows": 3, "select": "title,author,issued,DOI"})
        url = f"https://api.crossref.org/works?{params}"

    data = json.loads(fetch_fn(url, "application/json"))
    msg = data.get("message", {})
    candidates = [msg] if doi else msg.get("items", [])
    if not candidates:
        return "UNVERIFIED", "Crossref returned 0 candidates."

    local_norm = normalize_text(entry.get("title", ""))
    best_cand = max(
        candidates,
        key=lambda c: difflib.SequenceMatcher(None, local_norm, normalize_text((c.get("title") or [""])[0])).ratio(),
    )
    r_title = (best_cand.get("title") or [""])[0]
    issued = (best_cand.get("issued") or {}).get("date-parts") or []
    r_year = str(issued[0][0]) if issued and issued[0] else ""
    authors = best_cand.get("author") or []
    r_surname = authors[0].get("family", "") if authors else ""

    verdict, detail = _compare_record(entry, r_title, r_year, r_surname)
    if verdict == "VERIFIED":
        return "VERIFIED", f"Crossref matched ({detail})."
    # Only declare hard MISMATCH if an explicit DOI pointed to a conflicting paper
    if doi and verdict == "MISMATCH":
        return "MISMATCH", f"DOI `{doi}` resolved to `{r_title}` ({detail})."
    return "UNVERIFIED", f"Crossref lookup inconclusive ({detail}; top candidate: `{r_title[:80]}`)."


def _query_arxiv(entry: dict, fetch_fn: Callable[[str, str], bytes]) -> tuple[str, str]:
    aid = extract_arxiv_id(entry)
    if not aid:
        return "UNVERIFIED", "No arXiv ID present."
    clean_id = re.sub(r"v\d+$", "", aid)
    url = "https://export.arxiv.org/api/query?" + urllib.parse.urlencode({"id_list": clean_id})
    xml_bytes = fetch_fn(url, "application/atom+xml")
    root = ET.fromstring(xml_bytes)
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    recs = root.findall("atom:entry", ns)
    if not recs:
        return "UNVERIFIED", f"arXiv returned no entry for `{aid}`."
    rec = recs[0]
    r_title = (rec.findtext("atom:title", default="", namespaces=ns) or "").strip()
    if not r_title or r_title.lower() == "error":
        return "UNVERIFIED", f"arXiv ID `{aid}` did not resolve."
    pub = rec.findtext("atom:published", default="", namespaces=ns)
    r_year = pub[:4] if pub else ""
    first_name = rec.findtext("atom:author/atom:name", default="", namespaces=ns)
    r_surname = first_name.split()[-1] if first_name.split() else ""

    verdict, detail = _compare_record(entry, r_title, r_year, r_surname)
    if verdict == "VERIFIED":
        return "VERIFIED", f"arXiv `{aid}` matched ({detail})."
    if verdict == "MISMATCH":
        return "MISMATCH", f"arXiv `{aid}` resolved to `{r_title}` ({detail})."
    return "UNVERIFIED", f"arXiv `{aid}` inconclusive ({detail})."


def verify_citations_online(
    offline_report: dict,
    fetch_fn: Callable[[str, str], bytes] = default_http_fetch,
    delay_seconds: float = 0.0,
    max_workers: int = 2,
) -> dict:
    items = list(offline_report["items"])
    hard_failed = {x["key"] for x in items if x["gate_effect"] == "FAIL"}
    entries = offline_report["entries"]

    # Deduplicate online tasks by canonical identifier (DOI / arXiv / normalized title)
    tasks_by_ckey: dict[str, dict] = {}
    key_to_ckey: dict[str, str] = {}
    web_only_keys: list[tuple[str, str]] = []

    for key in offline_report["cited_keys"]:
        if key in hard_failed:
            continue
        entry = entries.get(key)
        if not entry or entry.get("entry_type") == "ieeetranbstctl":
            continue
        if entry.get("entry_type") in {"misc", "online", "electronic"} and not extract_doi(entry) and not extract_arxiv_id(entry) and entry.get("url"):
            web_only_keys.append((key, entry.get("url", "")[:60]))
            continue
        ckey = extract_doi(entry) or extract_arxiv_id(entry) or normalize_text(entry.get("title", ""))
        key_to_ckey[key] = ckey
        tasks_by_ckey.setdefault(ckey, entry)

    def _lookup_one(entry: dict) -> tuple[str, str]:
        try:
            if extract_arxiv_id(entry) and not extract_doi(entry):
                return _query_arxiv(entry, fetch_fn)
            return _query_crossref(entry, fetch_fn)
        except (urllib.error.URLError, urllib.error.HTTPError, http.client.HTTPException,
                TimeoutError, OSError, json.JSONDecodeError, ET.ParseError, ValueError) as exc:
            return "UNVERIFIED", f"Online lookup unavailable ({type(exc).__name__}: {exc})."

    cache: dict[str, tuple[str, str]] = {}
    if fetch_fn is not default_http_fetch or max_workers <= 1:
        for ckey, ent in tasks_by_ckey.items():
            cache[ckey] = _lookup_one(ent)
            if delay_seconds > 0:
                time.sleep(delay_seconds)
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as pool:
            futs = {pool.submit(_lookup_one, ent): ckey for ckey, ent in tasks_by_ckey.items()}
            for fut in concurrent.futures.as_completed(futs):
                cache[futs[fut]] = fut.result()

    for key, u in web_only_keys:
        items.append(_item(key, "UNVERIFIED", "web-resource", f"Web resource (`{u}`); confirm link resolves.", "BLOCK"))

    for key in offline_report["cited_keys"]:
        if key not in key_to_ckey:
            continue
        status, evidence = cache[key_to_ckey[key]]
        effect = "FAIL" if status == "MISMATCH" else "BLOCK" if status == "UNVERIFIED" else "NONE"
        items.append(_item(key, status, "online-authority", evidence, effect))

    return {
        "mode": "online",
        "cited_keys": offline_report["cited_keys"],
        "items": items,
        "summary": _summarize(items, offline_report["cited_keys"]),
    }


def discover_bib_paths(source: str, main_tex: Path) -> list[Path]:
    decls = re.findall(r"\\bibliography\{([^}]+)\}", source) + re.findall(r"\\addbibresource(?:\[[^\]]*\])?\{([^}]+)\}", source)
    names = [n.strip() for grp in decls for n in grp.split(",") if n.strip()]
    if not names:
        return sorted(main_tex.parent.glob("*.bib"))
    paths: list[Path] = []
    for n in names:
        cand = main_tex.parent / (n if n.lower().endswith(".bib") else n + ".bib")
        if cand.exists():
            paths.append(cand.resolve())
    return list(dict.fromkeys(paths))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--main", required=True, type=Path, help="Path to main .tex file")
    ap.add_argument("--bib", nargs="*", type=Path, help="Explicit .bib files (optional)")
    ap.add_argument("--online", action="store_true", help="Verify every cited entry against Crossref / arXiv")
    ap.add_argument("--json", action="store_true", help="Print full JSON report")
    args = ap.parse_args()

    source, _ = collect_active_tex(args.main)
    bibs = [p.resolve() for p in args.bib] if args.bib else discover_bib_paths(source, args.main)
    report = offline_citation_audit(source, bibs)
    if args.online:
        report = verify_citations_online(report)

    if args.json:
        out = dict(report)
        out.pop("entries", None)
        print(json.dumps(out, indent=2, ensure_ascii=False))
    else:
        s = report["summary"]
        print(f"mode: {report['mode']}   cited: {s['cited']}   verified: {s['verified']}   "
              f"mismatch (FAIL): {s['mismatch']}   unverified (CONFIRM): {s['unverified']}")
        for it in report["items"]:
            if it["gate_effect"] != "NONE":
                tag = "!! FAIL" if it["gate_effect"] == "FAIL" else "CONFIRM"
                print(f"  [{tag:7s}] {it['key']:24s} ({it['check']}) {it['evidence']}")

    has_fail = any(it["gate_effect"] == "FAIL" for it in report["items"])
    return 1 if has_fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
