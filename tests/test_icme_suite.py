#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Jintao Xu (github.com/Taoger-Xu)
"""Automated fault-injection, zero-false-positive, and gatekeeper lifecycle test suite
for icme-submission-reviewer."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import fitz  # PyMuPDF

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import audit as audit_mod
import online_citations as oc_mod


def build_synthetic_icme_pdf(
    pdf_path: Path,
    pages: int = 5,
    letter: bool = True,
    add_margin_linenos: bool = True,
    add_page_number: bool = False,
    leak_header_author: str | None = None,
    pdf_meta_author: str = "",
    metric_val: str = "91.42",
    fill_page6_tight: bool = False,
) -> None:
    """Create a realistic two-column PDF matching ieeeconf.cls v1.1 geometry."""
    doc = fitz.open()
    w, h = (612, 792) if letter else (595, 842)  # Letter vs A4
    for pno in range(pages):
        pg = doc.new_page(width=w, height=h)
        if add_margin_linenos:
            for ln_i in range(1, 35):
                pg.insert_text((22, 60 + ln_i * 18), str(ln_i + pno * 35), fontsize=7, fontname="times-roman")

        if pno == 0:
            pg.insert_text((110, 66), "Cross-Modal Video-Audio Alignment for Multimedia Retrieval", fontsize=20, fontname="times-roman")
            if leak_header_author:
                pg.insert_text((150, 96), leak_header_author, fontsize=12, fontname="times-roman")
            pg.insert_text((140, 128), "Abstract", fontsize=14, fontname="times-bold")
            for k in range(8):
                pg.insert_text((52, 148 + k * 12), f"We study cross-modal multimedia representation learning line {k + 1}.", fontsize=10, fontname="times-roman")
            pg.insert_text((52, 260), "1. Introduction", fontsize=14, fontname="times-bold")
            pg.insert_text((52, 281), f"Multimedia retrieval achieves {metric_val} R@1 as shown in Fig. 1 and Table 1 [1], [2].", fontsize=10, fontname="times-roman")
            for k in range(25):
                pg.insert_text((52, 295 + k * 12), f"Left column body paragraph prose sentence number {k + 1} with normal words.", fontsize=10, fontname="times-roman")
            for k in range(42):
                pg.insert_text((315, 148 + k * 12), f"Right column body prose sentence {k + 1} citing Fig. 2 and Table 2.", fontsize=10, fontname="times-roman")
        elif pno < pages - 1:
            pg.insert_text((52, 60), f"{pno + 1}. Technical Method", fontsize=14, fontname="times-bold")
            for k in range(50):
                pg.insert_text((52, 81 + k * 12), f"Method analysis line {k + 1} in the left column of page {pno + 1}.", fontsize=10, fontname="times-roman")
                pg.insert_text((315, 81 + k * 12), f"Experiment details line {k + 1} in the right column of page {pno + 1}.", fontsize=10, fontname="times-roman")
            pg.insert_text((315, 712), "Fig. 1. Qualitative cross-modal attention comparison at 8pt.", fontsize=8, fontname="times-roman")
        else:
            # Final page with References in 8pt
            pg.insert_text((52, 60), "References", fontsize=14, fontname="times-bold")
            pg.insert_text((52, 80), "[1] A. Smith and B. Jones, 'Audio-visual pretraining,' in Proc. ICME, 2025, pp. 1-6.", fontsize=8, fontname="times-roman")
            pg.insert_text((52, 95), "[2] C. Lee, 'Multimodal transformers,' IEEE Trans. Multimedia, vol. 28, pp. 10-22, 2026.", fontsize=8, fontname="times-roman")
            if fill_page6_tight:
                pg.insert_text((52, 716), "Bottom of left reference column packed completely tight.", fontsize=8, fontname="times-roman")
                pg.insert_text((315, 716), "Bottom of right reference column packed completely tight.", fontsize=8, fontname="times-roman")
            else:
                pg.insert_text((315, 220), "End of balanced references leaving ample headroom.", fontsize=8, fontname="times-roman")

        if add_page_number:
            pg.insert_text((300, 765), str(pno + 1), fontsize=10, fontname="times-roman")

    doc.set_metadata({"author": pdf_meta_author, "title": "ICME Test Manuscript"})
    doc.save(str(pdf_path))
    doc.close()


class IcmeSubmissionReviewerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="icme27-tests-"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_repository_structure_and_evals_schema(self) -> None:
        required = [
            "SKILL.md", "LICENSE", "NOTICE", "README.md", "README.zh-CN.md", "requirements.txt",
            "agents/openai.yaml", "assets/REVIEW_REPORT.template.md", "evals/evals.json",
            "references/rules.md", "references/measurements.md", "references/compression.md",
            "references/anonymity-and-authors.md", "references/fact-check.md",
            "references/pitfalls.md", "references/reviewer-mode.md", "references/gates-and-approval.md",
            "scripts/audit.py", "scripts/gate_tool.py", "scripts/online_citations.py",
            "scripts/measure_layout.py", "scripts/check_anonymity.py", "scripts/find_runts.py",
            "scripts/check_citations.py", "scripts/diff_numbers.py", "scripts/corpus_baseline.py",
            "scripts/verify_all.sh",
        ]
        for rel in required:
            self.assertTrue((REPO_ROOT / rel).exists(), f"Missing required file: {rel}")

        evals_data = json.loads((REPO_ROOT / "evals/evals.json").read_text(encoding="utf-8"))
        self.assertEqual(evals_data["skill_name"], "icme-submission-reviewer")
        self.assertGreaterEqual(len(evals_data["evals"]), 12)

    def test_tex_checks_allow_hyperref_and_catch_icme_violations(self) -> None:
        # 1. Clean ieeeconf.cls v1.1 source with hyperref & cleveref -> 0 findings!
        clean_tex = self.tmp / "clean.tex"
        clean_tex.write_text(r"""
\documentclass[10pt,doubleanonymous]{ieeeconf}
\usepackage{hyperref}
\usepackage{booktabs}
\usepackage[capitalize]{cleveref}
\addauthor{Real Student Name}{1}
\addaffiliation{1}{Xiamen University}
\begin{document}
\maketitle
\begin{figure}[t]
\includegraphics[width=\columnwidth]{fig1.pdf}
\caption{Caption properly below figure.}
\end{figure}
\begin{table}[t]
\caption{Caption properly above table.}
\begin{tabular}{lc}\toprule A & B \\\bottomrule\end{tabular}
\end{table}
\begin{acknowledgments}
Supported by Grant 12345 (hidden automatically by doubleanonymous).
\end{acknowledgments}
\end{document}
""", encoding="utf-8")
        clean_findings: list[dict] = []
        src, _ = oc_mod.collect_active_tex(clean_tex)
        audit_mod.check_tex_source(src, clean_tex, "regular", True, False, False, clean_findings)
        self.assertEqual(clean_findings, [], f"Expected 0 findings on valid ieeeconf source, got: {clean_findings}")

        # 2. Fault-injected source -> must catch every ICME violation
        bad_tex = self.tmp / "bad.tex"
        bad_tex.write_text(r"""
\documentclass[9pt]{ieeeconf}
\usepackage{geometry}
\usepackage{savetrees}
\begin{document}
\vspace{-6pt}
In our previous work \cite{foo}, we are the first to outperform all methods.
Code is at https://github.com/realstudent/icme-net.
\footnote{Supported by NSFC Grant 6250001.}
\begin{figure}[t]
\caption{Wrongly placed above image!}
\includegraphics[width=\columnwidth]{a.pdf}
\end{figure}
\begin{table}[t]
\resizebox{\columnwidth}{!}{\begin{tabular}{cc}1 & 2\end{tabular}}
\caption{Wrongly placed below tabular!}
\end{table}
\section*{Acknowledgments}
Thanks to our lab.
\end{document}
""", encoding="utf-8")
        bad_findings: list[dict] = []
        bad_src, _ = oc_mod.collect_active_tex(bad_tex)
        audit_mod.check_tex_source(bad_src, bad_tex, "regular", True, False, False, bad_findings)
        rules = {f["rule"] for f in bad_findings}
        self.assertIn("Unauthorized 9pt class option", rules)
        self.assertIn("Missing doubleanonymous option", rules)
        self.assertIn("Forbidden layout-altering package", rules)
        self.assertIn("Negative vertical spacing", rules)
        self.assertIn("Table wrapped in \\resizebox", rules)
        self.assertIn("Figure caption must be below figure", rules)
        self.assertIn("Table caption must be above table", rules)
        self.assertIn("Unhidden Acknowledgments heading", rules)
        self.assertIn("Unhidden funding footnote in body", rules)
        self.assertIn("Non-anonymous repository URL", rules)
        self.assertIn("First-person self-citation", rules)
        self.assertIn("Potential unqualified overclaim", rules)

    def test_pdf_checks_margin_lineno_immunity_and_fault_detection(self) -> None:
        ok_pdf = self.tmp / "ok_review.pdf"
        build_synthetic_icme_pdf(ok_pdf, pages=5, letter=True, add_margin_linenos=True)
        proc = subprocess.run(
            ["python3", str(SCRIPTS_DIR / "measure_layout.py"), str(ok_pdf), "--json"],
            capture_output=True, text=True, check=True,
        )
        rep = json.loads(proc.stdout)
        self.assertEqual(rep["pages"], 5)
        self.assertTrue(rep["is_letter"])
        self.assertTrue(rep["review_line_numbers_detected"])
        self.assertEqual(rep["page_numbers_found"], [])
        self.assertEqual(rep["references"]["list_count"], 2)
        self.assertEqual(rep["references"]["uncited"], [])
        self.assertTrue(rep["font_sizes"]["body_font_ok"])

        # Faulty 7-page A4 PDF with footer page numbers
        bad_pdf = self.tmp / "bad_7p_a4.pdf"
        build_synthetic_icme_pdf(bad_pdf, pages=7, letter=False, add_page_number=True)
        proc_bad = subprocess.run(
            ["python3", str(SCRIPTS_DIR / "measure_layout.py"), str(bad_pdf)],
            capture_output=True, text=True, check=True,
        )
        self.assertIn("!! pages 7 (ICME regular limit 6)", proc_bad.stdout)
        self.assertIn("!! page size [595.0, 842.0] pt", proc_bad.stdout)
        self.assertIn("!! page numbers found:", proc_bad.stdout)

    def test_diff_numbers_ignores_review_linenos_and_catches_lost_metric(self) -> None:
        old_pdf = self.tmp / "old_review.pdf"
        new_pdf = self.tmp / "new_camready.pdf"
        build_synthetic_icme_pdf(old_pdf, pages=5, add_margin_linenos=True, metric_val="91.42")
        build_synthetic_icme_pdf(new_pdf, pages=5, add_margin_linenos=False, metric_val="91.12")
        proc = subprocess.run(
            ["python3", str(SCRIPTS_DIR / "diff_numbers.py"), str(old_pdf), str(new_pdf), "--pages", "6"],
            capture_output=True, text=True, check=True,
        )
        self.assertIn("decimals: lost 1, gained 1", proc.stdout)
        self.assertIn("- 91.42", proc.stdout)
        self.assertIn("+ 91.12", proc.stdout)
        # Crucial: toggling 150+ margin line numbers between review and camera-ready must produce ZERO integer diffs!
        self.assertIn("integers: lost 0, gained 0", proc.stdout)

    def test_online_citations_offline_traps_and_mocked_crossref_arxiv(self) -> None:
        bib = self.tmp / "refs.bib"
        bib.write_text("""
@inproceedings{good_icme,
  author = {Smith, Alice and Jones, Bob},
  title = {Audio-Visual Pretraining for Multimedia Retrieval},
  booktitle = {Proc. IEEE ICME},
  year = {2025},
  doi = {10.1109/ICME.2025.00001}
}
@article{fake_doi,
  author = {Hallucinator, Bot},
  title = {Quantum Hyper-Graphs for Zero-Shot Smell Generation},
  journal = {IEEE Trans. Multimedia},
  year = {2026},
  doi = {10.1109/REAL.2020.99999}
}
@misc{good_arxiv,
  author = {Lee, Carol},
  title = {Multimodal Transformers at Scale},
  year = {2026},
  eprint = {2601.12345},
  archivePrefix = {arXiv}
}
@inproceedings{percent_trap,
  author = {Doe, Jane},
  % Illegal comment inside entry braces!
  title = {Dropped Entry},
  year = {2024}
}
""", encoding="utf-8")
        src = r"\cite{good_icme,fake_doi,good_arxiv,percent_trap,missing_key}"
        off = oc_mod.offline_citation_audit(src, [bib])
        checks = {(it["key"], it["check"]): it["gate_effect"] for it in off["items"]}
        self.assertEqual(checks[("missing_key", "missing-bib-key")], "FAIL")
        self.assertEqual(checks[("percent_trap", "percent-comment-in-entry")], "FAIL")

        def mock_fetch(url: str, accept: str) -> bytes:
            if "10.1109%2FICME.2025.00001" in url:
                return json.dumps({"message": {
                    "title": ["Audio-Visual Pretraining for Multimedia Retrieval"],
                    "issued": {"date-parts": [[2025]]},
                    "author": [{"family": "Smith"}],
                }}).encode("utf-8")
            if "10.1109%2FREAL.2020.99999" in url:
                return json.dumps({"message": {
                    "title": ["Unrelated Survey on Optical Fiber Cables"],
                    "issued": {"date-parts": [[2020]]},
                    "author": [{"family": " Brown"}],
                }}).encode("utf-8")
            if "id_list=2601.12345" in url:
                return b"""<?xml version="1.0" encoding="UTF-8"?>
                <feed xmlns="http://www.w3.org/2005/Atom">
                  <entry>
                    <title>Multimodal Transformers at Scale</title>
                    <published>2026-01-15T00:00:00Z</published>
                    <author><name>Carol Lee</name></author>
                  </entry>
                </feed>"""
            raise TimeoutError("simulated timeout")

        on = oc_mod.verify_citations_online(off, fetch_fn=mock_fetch, delay_seconds=0.0)
        by_key = {it["key"]: it for it in on["items"] if it["check"] == "online-authority"}
        self.assertEqual(by_key["good_icme"]["status"], "VERIFIED")
        self.assertEqual(by_key["good_icme"]["gate_effect"], "NONE")
        self.assertEqual(by_key["good_arxiv"]["status"], "VERIFIED")
        self.assertEqual(by_key["fake_doi"]["status"], "MISMATCH")
        self.assertEqual(by_key["fake_doi"]["gate_effect"], "FAIL")

    def test_supplement_zip_scanner_catches_os_and_identity_leaks(self) -> None:
        profile = audit_mod.TRACK_PROFILES["regular"]
        clean_zip = self.tmp / "clean_supp.zip"
        with zipfile.ZipFile(clean_zip, "w") as zf:
            zf.writestr("README.md", "Anonymized supplementary material and ablation video notes.\n")
        clean_f: list[dict] = []
        audit_mod.check_supplement_zip([clean_zip], profile, ["Xiamen University"], None, clean_f)
        self.assertEqual(clean_f, [])

        leaky_zip = self.tmp / "leaky_supp.zip"
        with zipfile.ZipFile(leaky_zip, "w") as zf:
            zf.writestr("__MACOSX/._demo.mp4", "macosfork")
            zf.writestr("scripts/train.py", "# Author: MediaLab at Xiamen University\nprint('hi')\n")
        leaky_f: list[dict] = []
        audit_mod.check_supplement_zip([leaky_zip], profile, ["Xiamen University"], None, leaky_f)
        rules = {f["rule"] for f in leaky_f}
        self.assertIn("OS/Git metadata files inside supplemental .zip", rules)
        self.assertIn("Identity leak inside supplemental text/code file", rules)

    def test_quick_and_release_to_advisor_sha256_approval_lifecycle(self) -> None:
        paper_dir = self.tmp / "paper"
        paper_dir.mkdir()
        main_tex = paper_dir / "main.tex"
        main_tex.write_text(r"""
\documentclass[10pt,doubleanonymous]{ieeeconf}
\addauthor{Jintao Xu}{1}
\addaffiliation{1}{Xiamen University}
\begin{document}
\maketitle
\begin{abstract}
We present a cross-modal retrieval framework evaluated on standard benchmarks.
\end{abstract}
\section{Introduction}
Cross-modal alignment improves retrieval \cite{smith2025}.
\bibliographystyle{IEEEtran}
\bibliography{refs}
\end{document}
""", encoding="utf-8")
        (paper_dir / "refs.bib").write_text("""
@inproceedings{smith2025,
  author = {Smith, A. and Jones, B.},
  title = {Audio-visual pretraining},
  booktitle = {Proc. ICME},
  year = {2025},
  pages = {1--6}
}
""", encoding="utf-8")
        build_synthetic_icme_pdf(paper_dir / "main.pdf", pages=5, add_margin_linenos=True)
        orig_tex = main_tex.read_text(encoding="utf-8")

        # 1. Quick mode: read-only, creates QUICK_REPORT.md, never creates GATE_STATE.json
        quick_out = self.tmp / "quick_out"
        subprocess.run(
            ["python3", str(SCRIPTS_DIR / "audit.py"), "--mode", "quick", "--input", str(paper_dir), "--output", str(quick_out)],
            check=True,
        )
        self.assertEqual(main_tex.read_text(encoding="utf-8"), orig_tex)
        self.assertTrue((quick_out / "QUICK_REPORT.md").exists())
        self.assertFalse((quick_out / "GATE_STATE.json").exists())

        # 2. Release mode (--no-compile --offline-citations for fast offline unit test)
        rel_out = self.tmp / "rel_out"
        subprocess.run([
            "python3", str(SCRIPTS_DIR / "audit.py"), "--mode", "release",
            "--input", str(paper_dir), "--no-compile", "--offline-citations",
            "--identity-term", "Xiamen University", "--output", str(rel_out),
        ], check=True)
        self.assertTrue((rel_out / "GATE_DASHBOARD.png").exists())
        self.assertTrue((rel_out / "screenshots" / "page-01.png").exists())
        state = json.loads((rel_out / "GATE_STATE.json").read_text(encoding="utf-8"))
        self.assertEqual(state["gates"]["G2"]["status"], "PASS")
        self.assertEqual(state["gates"]["G3"]["status"], "PASS")
        self.assertEqual(state["gates"]["G4"]["status"], "PASS")
        self.assertEqual(state["gates"]["G5"]["status"], "BLOCKED")
        self.assertEqual(state["gates"]["G6"]["status"], "BLOCKED")

        # Premature approve must fail while gates are BLOCKED
        premature = subprocess.run([
            "python3", str(SCRIPTS_DIR / "gate_tool.py"), "approve",
            "--audit-dir", str(rel_out), "--approver", "Prof. Advisor", "--confirmation", "ok",
        ], capture_output=True, text=True)
        self.assertNotEqual(premature.returncode, 0)

        # Complete manual G1 (since --no-compile), G5, and G6 sign-offs
        g5_file = rel_out / "manual" / "G5_VISUAL_REVIEW.json"
        g5_file.write_text(json.dumps({
            "reviewer": "Jintao Xu",
            "reviewed_at": "2026-12-07T19:30:00Z",
            "items": [{"id": "all-pages", "status": "pass", "evidence": "Checked page renders; fonts embedded and legible."}],
        }), encoding="utf-8")
        g6_file = rel_out / "manual" / "G6_CLAIM_EVIDENCE.json"
        g6_file.write_text(json.dumps({
            "reviewer": "Jintao Xu",
            "reviewed_at": "2026-12-07T19:30:00Z",
            "claims": [{"claim": "91.42 R@1", "location": "Section 1", "evidence": "Table 1", "status": "supported"}],
            "citations": [],
        }), encoding="utf-8")

        subprocess.run(["python3", str(SCRIPTS_DIR / "gate_tool.py"), "set-gate", "--audit-dir", str(rel_out),
                        "--gate", "G1", "--status", "PASS", "--evidence", "Verified build in CI."], check=True)
        subprocess.run(["python3", str(SCRIPTS_DIR / "gate_tool.py"), "set-gate", "--audit-dir", str(rel_out),
                        "--gate", "G5", "--status", "PASS", "--evidence", "Visual review passed.", "--evidence-file", str(g5_file)], check=True)
        subprocess.run(["python3", str(SCRIPTS_DIR / "gate_tool.py"), "set-gate", "--audit-dir", str(rel_out),
                        "--gate", "G6", "--status", "PASS", "--evidence", "Claims verified.", "--evidence-file", str(g6_file)], check=True)

        # Record advisor approval -> generates FINAL_APPROVED.png and passes verify
        subprocess.run([
            "python3", str(SCRIPTS_DIR / "gate_tool.py"), "approve",
            "--audit-dir", str(rel_out), "--approver", "Prof. Advisor",
            "--confirmation", "Advisor inspected dashboard and screenshots and approved CMT upload.",
        ], check=True)
        self.assertTrue((rel_out / "FINAL_APPROVED.png").exists())
        ver_ok = subprocess.run(["python3", str(SCRIPTS_DIR / "gate_tool.py"), "verify", "--audit-dir", str(rel_out)], capture_output=True, text=True)
        self.assertEqual(ver_ok.returncode, 0, ver_ok.stdout)

        # Tamper with main.tex by 1 single character after advisor approval -> verify MUST fail!
        main_tex.write_text(orig_tex + "\n", encoding="utf-8")
        ver_tampered = subprocess.run(["python3", str(SCRIPTS_DIR / "gate_tool.py"), "verify", "--audit-dir", str(rel_out)], capture_output=True, text=True)
        self.assertNotEqual(ver_tampered.returncode, 0)
        self.assertIn("hashes invalidated", ver_tampered.stdout)


if __name__ == "__main__":
    unittest.main()
