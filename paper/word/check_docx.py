"""Number and wording check for the Word version of the paper.

Run from the repository root after build_docx.py:
    python paper/word/check_docx.py

1. Extracts the text of paper/XFed_Paper_IEEE.docx from the abstract to the end of the
   body (title, authors, running headers and the reference list are skipped), including
   the text inside Word equations and tables.
2. Converts the conference version of paper/main.tex to plain text with the same
   converter build_docx.py uses, and compares the two lists of numbers token by token.
   Every difference is listed; the expected ones come from the reworded abstract.
3. Checks that every number in the Word text was verified against a results file by
   paper/number_check.py (it appears as a matched number in paper/number_check.md).
4. Checks the locked wording is present.
Writes paper/word/docx_number_check.md. Exit code 1 on any unexplained difference.
"""
import collections
import os
import re
import sys

from docx import Document
from docx.oxml.ns import qn

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_docx as B  # noqa: E402

PAPER = os.path.dirname(HERE)
NUM = re.compile(r"(?<![A-Za-z@_\\])(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?(?![A-Za-z_])")
NAMES = [r"Jaccard@\s?\d+", r"CICIDS2017", r"SHA256", r"\bV4\b", r"\bF1\b", r"fp32", r"fp16", r"int8",
         r"Llama\s3\.1", r"\b8B\b", r"llama3\.1:8b-instruct-q4_K_M", r"\[\d+\](\u2013\[\d+\])?", r"Fig\.\s?\d+",
         r"(?:Sections?|Table)\s(?:[IVX]+(?:-[A-H])?(?:,\s|\sand\s)?)+", r"\b[IVX]+-[A-H]\b", r"\b\d\)\s",
         r"top-\$?k\$?", r"\{0,\s?3(,\s?5)?\}|\{0,\s?1,\s?9\}|\{2,\s?7(,\s?9)?\}", r"fedavg_a0\.5_s42",
         r"docs/test_set_exposure_audit\.md", r"RTX\s4050"]
LOCKED = [
    "Both effects are present. A real compositional confound saturates some silos\u2019 flag rates independent of "
    "any attack; real attack-responsive detection is also present and becomes visible where silos are not already "
    "saturated. Seed 42\u2019s apparent null was partly a ceiling artifact of that seed\u2019s unusually bimodal "
    "composition.",
    "produces decisions plus a rationale of measured fidelity",
    "directional, not significant",
    "worst-case",
    "Multi-Krum excluded a malicious silo",
]


EQ = re.compile(r"\u27e6(.*?)\u27e7", re.S)   # equations are wrapped in white square brackets


def numbers(text):
    # inside equations every digit run counts (k^2 and 2k both hold a "2"), on both sides alike
    eq_nums = []
    for m in EQ.finditer(text):
        body = re.sub(r"\\[A-Za-z]+", " ", m.group(1))
        eq_nums += re.findall(r"\d+(?:\.\d+)?", body)
    text = EQ.sub(" ", text)
    for pat in NAMES:
        text = re.sub(pat, " ", text)
    return [a + (b or "") for a, b in NUM.findall(text.replace("\u2009", " ").replace("\u00a0", " "))] + eq_nums


def docx_text(path):
    doc = Document(path)
    out, on = [], False
    for p in doc.element.body.iter(qn("w:p")):
        style = p.find(qn("w:pPr") + "/" + qn("w:pStyle"))
        sid = style.get(qn("w:val")) if style is not None else ""
        # equation text is wrapped in white square brackets; its pieces (m:t) are space-separated
        parts = []
        for el in p.iter():
            if el.tag == qn("w:t") and not any(a.tag == "{%s}oMath" % B.M for a in el.iterancestors()):
                parts.append(el.text or "")
            elif el.tag == "{%s}oMath" % B.M:
                parts.append("⟦" + " ".join(t.text or "" for t in el.iter("{%s}t" % B.M)) + "⟧")
        txt = "".join(parts)
        if sid == "Abstract":
            on = True
        if sid == "Heading5" and txt.strip() == "References":
            break
        if on:
            out.append(txt)
    return "\n".join(out)


def latex_conference_text():
    aux = os.path.join(B.BUILD, "main_conference.aux")
    labels = B.read_labels(aux)
    bib = B.read_bbl(os.path.join(B.BUILD, "main_conference.bbl"))
    conv = B.Inline(labels, {k: n for n, (k, _) in enumerate(bib, start=1)})

    def plain(s):
        return "".join(r[1] if r[0] == "t" else "⟦" + r[1] + "⟧" for r in conv.runs(s))

    tex = open(os.path.join(PAPER, "main.tex"), encoding="utf-8").read()
    abstract = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", tex, re.S).group(1)
    abstract = "\n".join(re.sub(r"(?<!\\)%.*$", "", ln) for ln in abstract.split("\n"))
    parts = [plain(abstract)]
    for blk in B.parse_blocks(B.conference_body()):
        if blk[0] in ("h1", "h2", "para", "enumerate", "quote"):
            parts.append(plain(blk[1].replace("\\item", " ")))
        elif blk[0] in ("figure", "table"):
            env = blk[1]
            cap, _ = B.Inline.group(env, env.index("\\caption") + len("\\caption"))
            parts.append(plain(cap))
            if blk[0] == "table":
                rows, _, notes = B.parse_tabular(env)
                for cells in rows:
                    parts.append(" ".join(plain(c) for c, _ in cells))
                parts.extend(plain(n.replace("\\scriptsize", "")) for n in notes)
    return "\n".join(parts), plain(abstract)


def main():
    wtxt = docx_text(B.OUT_DOCX)
    ltxt, labs = latex_conference_text()
    wn, ln = collections.Counter(numbers(wtxt)), collections.Counter(numbers(ltxt))
    only_word, only_tex = wn - ln, ln - wn
    # expected: the abstract was reworded around symbols (top-10 Jaccard, interval written in words)
    expected_word = collections.Counter({"10": 1})
    unexplained_word = only_word - expected_word
    unexplained_tex = only_tex

    verified = set()
    for line in open(os.path.join(PAPER, "number_check.md"), encoding="utf-8"):
        m = re.match(r"\| paper/(?:main|appendix)\.tex \| \d+ \| ([^|]+) \| [^|]* \| match", line)
        if m:
            verified.add(m.group(1).strip().replace(",", ""))
    untraced = sorted({n for n in wn if n.replace(",", "") not in verified})

    missing_locked = [s for s in LOCKED if s not in wtxt]
    with open(os.path.join(HERE, "docx_number_check.md"), "w", encoding="utf-8") as f:
        f.write("# Word version: number and wording check\n\n")
        f.write("Generated by `python paper/word/check_docx.py`. Compares every number in "
                "`paper/XFed_Paper_IEEE.docx` (abstract to acknowledgment, tables, captions and equations) "
                "with the conference version of `paper/main.tex`, converted to text by the same code that "
                "builds the .docx, and checks each Word number against the numbers `paper/number_check.py` "
                "matched to a results file.\n\n")
        f.write(f"- Numbers in the Word text: **{sum(wn.values())}** ({len(wn)} distinct)\n")
        f.write(f"- Numbers in the LaTeX conference text: **{sum(ln.values())}**\n")
        f.write(f"- In Word but not LaTeX: {dict(only_word) or 'none'} (expected from the reworded abstract: "
                f"{dict(expected_word)})\n")
        f.write(f"- In LaTeX but not Word: {dict(only_tex) or 'none'}\n")
        f.write(f"- Word numbers not among the source-verified numbers: {untraced or 'none'}\n")
        f.write(f"- Locked wording missing: {missing_locked or 'none'}\n")
    print(f"word numbers {sum(wn.values())}, latex numbers {sum(ln.values())}")
    print("only in word:", dict(only_word), "| only in latex:", dict(only_tex))
    print("untraced:", untraced, "| locked wording missing:", missing_locked)
    bad = bool(unexplained_word or unexplained_tex or untraced or missing_locked)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
