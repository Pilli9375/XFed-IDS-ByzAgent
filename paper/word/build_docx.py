"""Build the Word version of the conference paper in the guide's IEEE template.

Run from the repository root (Windows, Microsoft Word installed):
    python paper/word/build_docx.py

Inputs
  paper/Template_For_Full_Paper.doc   guide's IEEE conference template (styles, page, columns, headers)
  paper/main.tex                       LaTeX source; the conference version (no appendices) is converted
  paper/figs/*.pdf                     figures, rendered here to 600-dpi PNG
Outputs
  paper/XFed_Paper_IEEE.docx and paper/XFed_Paper_IEEE.pdf (PDF exported through Word)

How it works
  * Word converts the .doc template to .docx; the script keeps the template's title and
    author sections (page size, margins, column layout, headers) and its own styles:
    paper title, Author, Abstract, Keywords, Heading 1/2/5, Body Text, table head,
    table col head, table copy, table footnote, figure caption, references.
    All template instruction text is removed.
  * tectonic compiles main_conference.tex once to get the .aux (figure, table and section
    numbers) and the IEEEtran .bbl (reference text, numbered in citation order).
  * The LaTeX body between \\maketitle and the bibliography is converted with the
    conference-version switch (\\iffullversion blocks dropped, \\fullref -> "the extended
    version"). Inline symbols become italic text; structured formulas become Word
    equations (OMML) via latex2mathml and Office's MML2OMML.XSL.
  * The abstract follows the template rule (no symbols, special characters or math), so
    it is written out here in words; every number in it is the same as in the LaTeX
    abstract. The capstone footnote is not used in this version.
"""
import copy
import os
import re
import shutil
import subprocess
import sys

import pymupdf
from docx import Document
from docx.enum.text import WD_BREAK
from docx.oxml.ns import qn
from docx.shared import Inches, Pt
from latex2mathml.converter import convert as latex_to_mathml
from lxml import etree

HERE = os.path.dirname(os.path.abspath(__file__))
PAPER = os.path.dirname(HERE)
ROOT = os.path.dirname(PAPER)
BUILD = os.path.join(HERE, "build")
TEMPLATE_DOC = os.path.join(PAPER, "Template_For_Full_Paper.doc")
TEMPLATE_DOCX = os.path.join(BUILD, "template.docx")
OUT_DOCX = os.path.join(PAPER, "XFed_Paper_IEEE.docx")
OUT_PDF = os.path.join(PAPER, "XFed_Paper_IEEE.pdf")
TECTONIC = os.environ.get("TECTONIC", r"C:\Users\nagaa\tectonic_env\Library\bin\tectonic.exe")
MML2OMML = os.environ.get("MML2OMML", r"C:\Program Files\Microsoft Office\root\Office16\MML2OMML.XSL")

TITLE = "XFed-IDS-ByzAgent: Explainable and Trust-Aware Federated Intrusion Detection"
AFFIL = ["School of Computer Science and Engineering", "VIT-AP University", "Amaravati, India"]
AUTHORS = [
    ("M. Gargi", "gargilucky@gmail.com"),
    ("V. Naga Adithya", "adithya.23bce9062@vitapstudent.ac.in"),
    ("T. Shaun", "shaun.23bce9916@vitapstudent.ac.in"),
    ("P. Sampath", "sampath.23bce8614@vitapstudent.ac.in"),
    ("D. Tharun", "tharun.23bce8818@vitapstudent.ac.in"),
]
# Template rule: no symbols, special characters, footnotes or math in the abstract.
# Same content and the same numbers as the LaTeX abstract, reworded around the symbols.
ABSTRACT = (
    "Federated learning lets organisations train one network intrusion detector without pooling "
    "their traffic. Two questions are usually left open: do the participants’ models flag attacks "
    "for the same reasons, and is any participant poisoning the shared model? We examine both in one "
    "system built on the corrected CICIDS2017 data (Distrinet V4), spread over ten silos with "
    "Dirichlet label skew alpha of 0.1, 0.5 and 5.0 and three seeds. FedAvg reaches a mean test "
    "macro-F1 of 0.516, 0.941 and 0.990, with standard deviations of 0.048, 0.057 and 0.001. "
    "Client-side SHAP rankings match the global model at a median top-10 Jaccard agreement of 0.333, "
    "0.538 and 0.667, against a chance level of 0.065 and a seed-noise floor of 0.429 measured "
    "between centralized models that differ only by seed. The alpha 0.1 value lies under that floor, "
    "but the result is directional, not significant: its cluster-bootstrap interval, 0.250 to 0.429, "
    "touches the floor range. In a separate experiment, a language-model trust agent (ByzAgent) reads "
    "per-silo training statistics under a worst-case label-flipping attack. It produces decisions plus "
    "a rationale of measured fidelity, and part of what it flags is silo composition rather than "
    "attack. Multi-Krum excluded a malicious silo 0 percent of the time."
)
KEYWORDS = ("federated learning, intrusion detection, explainable artificial intelligence, "
            "Byzantine robustness, large language models")
ACKNOWLEDGMENT = (
    "We thank the School of Computer Science and Engineering, VIT-AP University, for its guidance "
    "and support throughout this project. We also thank the Canadian Institute for Cybersecurity "
    "(CIC) at the University of New Brunswick for releasing CICIDS2017, and the DistriNet group at "
    "KU Leuven for the corrected version on which every experiment here was run."
)
COL_WIDTH_IN = 3.45      # body column: (8.5 - 2 x 0.62 margins - 0.25 gap) / 2 = 3.505 in
COL_WIDTH_TW = 5040      # twips, matches the template's equation right tab

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
M = "http://schemas.openxmlformats.org/officeDocument/2006/math"


# ------------------------------------------------------------------ preparation
def word_app():
    import win32com.client
    app = win32com.client.DispatchEx("Word.Application")
    app.Visible = False
    app.DisplayAlerts = 0
    return app


def convert_template():
    os.makedirs(BUILD, exist_ok=True)
    if os.path.exists(TEMPLATE_DOCX) and os.path.getmtime(TEMPLATE_DOCX) > os.path.getmtime(TEMPLATE_DOC):
        return
    app = word_app()
    try:
        d = app.Documents.Open(TEMPLATE_DOC, ReadOnly=True)
        d.SaveAs2(TEMPLATE_DOCX, FileFormat=16)
        d.Close(False)
    finally:
        app.Quit()


def latex_intermediates():
    aux = os.path.join(BUILD, "main_conference.aux")
    subprocess.run([TECTONIC, "-X", "compile", "main_conference.tex", "--keep-intermediates", "-o", BUILD],
                   cwd=PAPER, check=True, capture_output=True)
    return aux, os.path.join(BUILD, "main_conference.bbl"), os.path.join(BUILD, "main_conference.pdf")


def render_figures(conf_pdf):
    out = {}
    for name in ("fig_agreement_alpha", "fig_byzagent_lift"):
        p = os.path.join(BUILD, name + ".png")
        pymupdf.open(os.path.join(PAPER, "figs", name + ".pdf"))[0].get_pixmap(dpi=600).save(p)
        out[name] = p
    # Fig. 1 is TikZ inside main.tex: crop it from the compiled conference PDF.
    d = pymupdf.open(conf_pdf)
    for page in d:
        hits = page.search_for("Fig. 1.")
        if not hits:
            continue
        cap = hits[0]
        rects = [x["rect"] for x in page.get_drawings()
                 if x["rect"].x0 >= cap.x0 - 5 and x["rect"].y1 <= cap.y0 + 1 and x["rect"].y0 > cap.y0 - 260]
        u = rects[0]
        for r in rects[1:]:
            u |= r
        clip = pymupdf.Rect(u.x0 - 4, u.y0 - 4, u.x1 + 4, u.y1 + 4)
        p = os.path.join(BUILD, "fig_pipeline.png")
        page.get_pixmap(dpi=600, clip=clip).save(p)
        out["pipeline"] = p
        break
    return out


# ------------------------------------------------------------------ labels and references
def read_labels(aux):
    labels = {}
    for m in re.finditer(r"\\newlabel\{([^}]+)\}\{\{(.*?)\}\{", open(aux, encoding="utf-8").read()):
        v = re.sub(r"\\mbox\s*\{([^}]*)\}", r"\1", m.group(2)).strip()
        labels[m.group(1)] = v
    return labels


def read_bbl(bbl):
    text = open(bbl, encoding="utf-8").read()
    items = re.findall(r"\\bibitem\{([^}]+)\}(.*?)(?=\\bibitem|\\end\{thebibliography\})", text, re.S)
    return [(k, v.strip()) for k, v in items]


# ------------------------------------------------------------------ inline LaTeX
ACCENTS = {'"': "\u0308", "'": "\u0301", "`": "\u0300", "^": "\u0302", "~": "\u0303", "v": "\u030c", "c": "\u0327", "=": "\u0304"}
GREEK = {"alpha": "\u03b1", "beta": "\u03b2", "tau": "\u03c4", "mu": "\u03bc", "delta": "\u03b4", "rho": "\u03c1",
         "sigma": "\u03c3", "eta": "\u03b7", "epsilon": "\u03b5", "lambda": "\u03bb"}
SYMBOLS = {"pm": "\u00b1", "times": "\u00d7", "le": "\u2264", "leq": "\u2264", "ge": "\u2265", "geq": "\u2265",
           "in": "\u2208", "to": "\u2192", "dagger": "\u2020", "cdot": "\u00b7", "approx": "\u2248", "sim": "~",
           "ldots": "\u2026", "dots": "\u2026", "quad": "\u2003", "qquad": "\u2003\u2003"}
IGNORE = {"small", "footnotesize", "scriptsize", "normalsize", "centering", "noindent", "relax", "newblock",
          "BIBentryALTinterwordspacing", "BIBentrySTDinterwordspacing", "label", "par", "hfill", "medskip"}


class Inline:
    """Turns a LaTeX fragment into a list of runs: ('t', text, fmt) or ('m', latex)."""

    def __init__(self, labels, citenum):
        self.labels = labels
        self.citenum = citenum

    def cite(self, keys):
        nums = sorted(self.citenum[k.strip()] for k in keys.split(","))
        parts, i = [], 0
        while i < len(nums):
            j = i
            while j + 1 < len(nums) and nums[j + 1] == nums[j] + 1:
                j += 1
            if j - i >= 2:
                parts.append(f"[{nums[i]}]\u2013[{nums[j]}]")
            else:
                parts.extend(f"[{n}]" for n in nums[i:j + 1])
            i = j + 1
        return ", ".join(parts)

    @staticmethod
    def group(s, i):
        """s[i] == '{'; return (content, index after the closing brace)."""
        depth, j = 0, i
        while j < len(s):
            if s[j] == "\\":
                j += 2
                continue
            if s[j] == "{":
                depth += 1
            elif s[j] == "}":
                depth -= 1
                if depth == 0:
                    return s[i + 1:j], j + 1
            j += 1
        raise ValueError("unbalanced braces: " + s[i:i + 60])

    def runs(self, s, fmt=None):
        fmt = dict(fmt or {})
        out, buf = [], []

        def flush():
            if buf:
                out.append(("t", "".join(buf), dict(fmt)))
                buf.clear()

        i = 0
        while i < len(s):
            c = s[i]
            if c == "\\":
                m = re.match(r"\\([A-Za-z]+)\*?\s*", s[i:])
                if not m:
                    ch = s[i + 1] if i + 1 < len(s) else ""
                    if ch in ACCENTS and i + 2 < len(s):
                        j = i + 2
                        if s[j] == "{":
                            arg, j = self.group(s, j)
                        else:
                            arg, j = s[j], j + 1
                        arg = arg.replace("\\", "")
                        buf.append(arg[0] + ACCENTS[ch] + arg[1:] if arg else "")
                        i = j
                        continue
                    buf.append({",": "\u2009", " ": " ", "\\": " ", "&": "&", "%": "%", "_": "_", "#": "#",
                                "$": "$", "{": "{", "}": "}", "-": ""}.get(ch, ch))
                    i += 2
                    continue
                name = m.group(1)
                j = i + len(m.group(0))
                if name in ("emph", "textit", "textbf", "texttt", "mbox", "textrm", "textnormal", "url", "path"):
                    if s[j] == "|":  # \path|...|
                        k = s.index("|", j + 1)
                        arg, j = s[j + 1:k], k + 1
                    else:
                        arg, j = self.group(s, j)
                    flush()
                    f2 = dict(fmt)
                    if name in ("emph", "textit"):
                        f2["i"] = not fmt.get("i")
                    elif name == "textbf":
                        f2["b"] = True
                    elif name in ("texttt", "url", "path"):
                        f2["mono"] = True
                    out.extend(self.runs(arg, f2))
                elif name == "cite":
                    arg, j = self.group(s, j)
                    buf.append(self.cite(arg))
                elif name == "ref":
                    arg, j = self.group(s, j)
                    buf.append(self.labels[arg])
                elif name == "fullref":
                    _, j = self.group(s, j)
                    buf.append("the extended version")
                elif name == "cmark":
                    buf.append("\u2713")
                elif name in IGNORE:
                    if name == "label" and j < len(s) and s[j] == "{":
                        _, j = self.group(s, j)
                elif name in ("v", "c", "u", "H", "r") and j <= len(s):
                    marks = {"v": "̌", "c": "̧", "u": "̆", "H": "̋", "r": "̊"}
                    if j < len(s) and s[j] == "{":
                        arg, j = self.group(s, j)
                    else:
                        arg, j = s[j], j + 1
                    arg = arg.replace("\\", "")
                    buf.append(arg[0] + marks[name] + arg[1:] if arg else "")
                elif name == "i":
                    buf.append("ı")
                elif name in GREEK or name in SYMBOLS:
                    buf.append(GREEK.get(name) or SYMBOLS[name])
                else:
                    raise ValueError(f"unhandled command \\{name} in: {s[max(0, i - 40):i + 40]}")
                i = j
                continue
            if c == "$":
                k = i + 1
                while s[k] != "$" or s[k - 1] == "\\":
                    k += 1
                flush()
                out.extend(self.math(s[i + 1:k], fmt))
                i = k + 1
                continue
            if c == "{":
                arg, j = self.group(s, i)
                flush()
                out.extend(self.runs(arg, fmt))
                i = j
                continue
            if c == "}":
                i += 1
                continue
            if c == "~":
                buf.append("\u00a0")
            elif s.startswith("---", i):
                buf.append("\u2014"); i += 3; continue
            elif s.startswith("--", i):
                buf.append("\u2013"); i += 2; continue
            elif s.startswith("``", i):
                buf.append("\u201c"); i += 2; continue
            elif s.startswith("''", i):
                buf.append("\u201d"); i += 2; continue
            elif c == "`":
                buf.append("\u2018")
            elif c == "'":
                buf.append("\u2019")
            elif c in "\n\t":
                buf.append(" ")
            else:
                buf.append(c)
            i += 1
        flush()
        # collapse whitespace across runs
        cleaned = []
        for r in out:
            if r[0] == "t":
                t = re.sub(r"[ ]{2,}", " ", r[1])
                t = re.sub(r" +([.,;:])", r"\1", t)   # e.g. text left before a dropped full-version aside
                cleaned.append(("t", t, r[2]))
            else:
                cleaned.append(r)
        return cleaned

    SIMPLE = re.compile(r"^(?:[A-Za-z0-9=+\-.,:;()\s/<>!|]|\\[{}]|\\(?:" + "|".join(list(GREEK) + list(SYMBOLS)) +
                        r")\b|\^\\dagger|\\,|\\mathrm\{[A-Za-z]+\})*$")

    def math(self, m, fmt):
        m = m.strip()
        if self.SIMPLE.match(m):
            runs = []
            i = 0
            while i < len(m):
                c = m[i]
                if m.startswith("^\\dagger", i):
                    runs.append(("t", "\u2020", dict(fmt, sup=True))); i += 8; continue
                if c == "\\":
                    mm = re.match(r"\\([A-Za-z]+)", m[i:])
                    if mm:
                        nm = mm.group(1)
                        if nm == "mathrm":
                            arg, j = self.group(m, i + len(mm.group(0)))
                            runs.append(("t", arg, dict(fmt))); i = j; continue
                        ch = GREEK.get(nm) or SYMBOLS.get(nm)
                        runs.append(("t", ch, dict(fmt, i=nm in GREEK))); i += len(mm.group(0)); continue
                    nxt = m[i + 1]
                    runs.append(("t", {",": "\u2009", "{": "{", "}": "}"}.get(nxt, nxt), dict(fmt))); i += 2; continue
                if c.isalpha():
                    runs.append(("t", c, dict(fmt, i=True)))
                elif c == "-":
                    runs.append(("t", "\u2212", dict(fmt)))
                elif c in "=<>":
                    runs.append(("t", f"\u2009{c}\u2009" if c == "=" else c, dict(fmt)))
                elif c == " ":
                    pass
                else:
                    runs.append(("t", c, dict(fmt)))
                i += 1
            return runs
        return [("m", m)]


# ------------------------------------------------------------------ docx writing helpers
XSLT = None


def omml(latex):
    global XSLT
    if XSLT is None:
        XSLT = etree.XSLT(etree.parse(MML2OMML))
    mml = latex_to_mathml(latex)
    res = XSLT(etree.fromstring(mml.encode()))
    return res.getroot()


def add_runs(par, runs, size=None):
    for r in runs:
        if r[0] == "m":
            el = omml(r[1])
            par._p.append(copy.deepcopy(el))
            continue
        _, text, f = r
        if not text:
            continue
        run = par.add_run(text)
        if f.get("i"):
            run.italic = True
        if f.get("b"):
            run.bold = True
        if f.get("sup"):
            run.font.superscript = True
        if f.get("mono"):
            run.font.name = "Courier New"
            rpr = run._r.get_or_add_rPr()
            rpr.rFonts.set(qn("w:hAnsi"), "Courier New")
            rpr.rFonts.set(qn("w:cs"), "Courier New")
        if size:
            run.font.size = Pt(size)


def strip_trailing_space(runs):
    while runs and runs[-1][0] == "t" and not runs[-1][1].strip():
        runs.pop()
    if runs and runs[-1][0] == "t":
        runs[-1] = ("t", runs[-1][1].rstrip(), runs[-1][2])
    while runs and runs[0][0] == "t" and not runs[0][1].strip():
        runs.pop(0)
    if runs and runs[0][0] == "t":
        runs[0] = ("t", runs[0][1].lstrip(), runs[0][2])
    return runs


# ------------------------------------------------------------------ LaTeX body
def conference_body():
    tex = open(os.path.join(PAPER, "main.tex"), encoding="utf-8").read()
    body = tex[tex.index("\\maketitle") + len("\\maketitle"):tex.index("\\bibliographystyle")]
    body = "\n".join(re.sub(r"(?<!\\)%.*$", "", ln) for ln in body.split("\n"))
    body = re.sub(r"\\iffullversion(.*?)(?:\\else(.*?))?\\fi", lambda m: m.group(2) or "", body, flags=re.S)
    body = re.sub(r"\\begin\{abstract\}.*?\\end\{abstract\}", "", body, flags=re.S)
    body = re.sub(r"\\begin\{IEEEkeywords\}.*?\\end\{IEEEkeywords\}", "", body, flags=re.S)
    body = re.sub(r"\\begingroup.*?\\endgroup", "", body, flags=re.S)
    body = re.sub(r"\\section\*\{Acknowledgment\}.*$", "", body, flags=re.S)
    # two appendix pointers in a row both become "the extended version"; say it once
    body = re.sub(r"\\fullref\{[^}]*\}\s+and\s+\\fullref\{[^}]*\}", r"\\fullref{x}", body)
    return body


BLOCK = re.compile(r"\\(section\*?|subsection)\{|\\begin\{(figure\*?|table\*?|enumerate|quote)\}")


def parse_blocks(body):
    blocks, i = [], 0
    while True:
        m = BLOCK.search(body, i)
        pre = body[i:m.start()] if m else body[i:]
        for para in re.split(r"\n\s*\n", pre):
            if para.strip():
                blocks.append(("para", para.strip()))
        if not m:
            break
        if m.group(1):
            title, j = Inline.group(body, m.end() - 1)
            kind = "h1" if m.group(1).startswith("section") else "h2"
            blocks.append((kind, title))
            i = j
        else:
            env = m.group(2)
            end = body.index("\\end{" + env + "}", m.end())
            blocks.append((env.rstrip("*"), body[m.end():end], env.endswith("*")))
            i = end + len("\\end{" + env + "}")
    return blocks


def split_top(s, sep):
    out, depth, cur, i = [], 0, [], 0
    while i < len(s):
        if s[i] == "\\" and i + 1 < len(s):
            if s.startswith(sep, i) and depth == 0 and sep == "\\\\":
                out.append("".join(cur)); cur = []; i += 2; continue
            cur.append(s[i:i + 2]); i += 2; continue
        if s[i] == "{":
            depth += 1
        elif s[i] == "}":
            depth -= 1
        if s.startswith(sep, i) and depth == 0 and sep != "\\\\":
            out.append("".join(cur)); cur = []; i += len(sep); continue
        cur.append(s[i]); i += 1
    out.append("".join(cur))
    return out


def parse_tabular(env_text):
    m = re.search(r"\\begin\{(tabularx?)\}", env_text)
    kind = m.group(1)
    j = m.end()
    if kind == "tabularx":
        _, j = Inline.group(env_text, j)
    _, j = Inline.group(env_text, j)
    end = env_text.index("\\end{" + kind + "}")
    rows_tex = env_text[j:end]
    rows, header_rows, notes, seen_mid, after_bottom = [], 0, [], False, False
    for chunk in split_top(rows_tex, "\\\\"):
        c = chunk.strip()
        if "\\bottomrule" in c:
            after_bottom = True
        c = re.sub(r"\\(toprule|midrule|bottomrule)|\\cmidrule(\([^)]*\))?\{[^}]*\}", "", c).strip()
        if "\\midrule" in chunk and not seen_mid:
            seen_mid = True
            header_rows = len(rows)
        if not c:
            continue
        cells = []
        for cell in split_top(c, "&"):
            cell = cell.strip()
            span = 1
            if cell.startswith("\\multicolumn"):
                n, k = Inline.group(cell, len("\\multicolumn"))
                _, k = Inline.group(cell, k)          # column spec, may itself hold braces
                content, _ = Inline.group(cell, k)
                span, cell = int(n), content
            cells.append((cell, span))
        if after_bottom:
            notes.append(cells[0][0])
        else:
            rows.append(cells)
    if not header_rows:
        header_rows = 1
    return rows, header_rows, notes


# ------------------------------------------------------------------ main build
def main():
    convert_template()
    aux, bbl, conf_pdf = latex_intermediates()
    figs = render_figures(conf_pdf)
    labels = read_labels(aux)
    bib = read_bbl(bbl)
    citenum = {k: n for n, (k, _) in enumerate(bib, start=1)}
    conv = Inline(labels, citenum)

    doc = Document(TEMPLATE_DOCX)
    body_el = doc.element.body
    paras = list(body_el.iterchildren())

    # --- title (template paragraph 0) -----------------------------------------
    title_p = doc.paragraphs[0]
    for r in list(title_p.runs):
        r._r.getparent().remove(r._r)
    title_p.add_run(TITLE)

    # --- authors: template paragraphs 2 (row 1) and 3 (row 2) -------------------
    def fill_authors(par, people, lead_gap=False):
        keep = par._p.find(qn("w:pPr"))
        for ch in list(par._p):
            if ch is not keep:
                par._p.remove(ch)
        for k, (name, email) in enumerate(people):
            if lead_gap:  # small blank line at the top of every block in the row, so columns stay level
                gap = par.add_run()
                gap.font.size = Pt(6)
                gap.add_break()
            lines = [(name, False)] + [(AFFIL[0], True), (AFFIL[1], True), (AFFIL[2], False), (email, False)]
            for n, (txt, ital) in enumerate(lines):
                run = par.add_run(txt)
                run.font.size = Pt(9)
                run.italic = ital
                if n < len(lines) - 1:
                    run.add_break()
            if k < len(people) - 1:
                br = par.add_run()
                br.font.size = Pt(9)
                br.add_break(WD_BREAK.COLUMN)

    fill_authors(doc.paragraphs[2], AUTHORS[:3])
    fill_authors(doc.paragraphs[3], AUTHORS[3:], lead_gap=True)
    # row-2 section: two columns for two authors (template guidance for fewer authors)
    cols = doc.paragraphs[4]._p.find(qn("w:pPr")).find(qn("w:sectPr")).find(qn("w:cols"))
    cols.set(qn("w:num"), "2")

    # --- remove every template paragraph after the author block -----------------
    final_sect = body_el.find(qn("w:sectPr"))
    start = paras.index(doc.paragraphs[5]._p) + 1
    for el in paras[start:]:
        if el is not final_sect:
            body_el.remove(el)

    # keep a template table's properties for our tables
    tpl = Document(TEMPLATE_DOCX)
    tbl_pr_template = copy.deepcopy(tpl.tables[0]._tbl.tblPr)

    def new_par(style, runs=None, text=None):
        p = doc.add_paragraph(style=style)
        if text is not None:
            p.add_run(text)
        if runs:
            add_runs(p, runs)
        return p

    # --- abstract and keywords --------------------------------------------------
    p = doc.add_paragraph(style="Abstract")
    r = p.add_run("Abstract"); r.italic = True
    p.add_run("\u2014" + ABSTRACT)
    p = doc.add_paragraph(style="Keywords")
    p.add_run("Keywords\u2014" + KEYWORDS)

    # --- body -------------------------------------------------------------------
    blocks = parse_blocks(conference_body())
    for blk in blocks:
        kind = blk[0]
        if kind == "h1":
            new_par("Heading 1", runs=conv.runs(blk[1]))
        elif kind == "h2":
            new_par("Heading 2", runs=conv.runs(blk[1]))
        elif kind == "para":
            new_par("Body Text", runs=strip_trailing_space(conv.runs(blk[1])))
        elif kind == "enumerate":
            items = [x.strip() for x in blk[1].split("\\item") if x.strip()]
            for n, it in enumerate(items, start=1):
                p = new_par("Body Text", runs=[("t", f"{n})\u00a0", {})] + strip_trailing_space(conv.runs(it)))
        elif kind == "quote":
            p = new_par("Body Text", runs=strip_trailing_space(conv.runs(blk[1])))
            pf = p.paragraph_format
            pf.left_indent = Inches(0.25); pf.right_indent = Inches(0.25); pf.first_line_indent = Inches(0)
        elif kind == "figure":
            env = blk[1]
            cap, _ = Inline.group(env, env.index("\\caption") + len("\\caption"))
            if "tikzpicture" in env:
                img = figs["pipeline"]
            else:
                name = re.search(r"\\includegraphics(?:\[[^\]]*\])?\{figs/([^}.]+)", env).group(1)
                img = figs[name]
            p = doc.add_paragraph(style="Normal")
            p.paragraph_format.keep_with_next = True
            p.add_run().add_picture(img, width=Inches(COL_WIDTH_IN))
            new_par("figure caption", runs=strip_trailing_space(conv.runs(cap)))
        elif kind == "table":
            env = blk[1]
            cap, _ = Inline.group(env, env.index("\\caption") + len("\\caption"))
            hp = new_par("table head", runs=strip_trailing_space(conv.runs(cap)))
            hp.paragraph_format.keep_with_next = True
            hp.paragraph_format.keep_together = True
            rows, nhead, notes = parse_tabular(env)
            ncols = sum(span for _, span in rows[0])
            build_table(doc, conv, rows, nhead, ncols, tbl_pr_template, has_note=bool(notes))
            for note in notes:
                note = note.replace("\\scriptsize", "")
                note = re.sub(r"\$\^\\dagger\$", "", note)
                new_par("table footnote", runs=strip_trailing_space(conv.runs(note)))
        else:
            raise ValueError("unhandled block " + kind)

    # --- acknowledgment and references -----------------------------------------
    new_par("Heading 5", text="Acknowledgment")
    new_par("Body Text", text=ACKNOWLEDGMENT)
    new_par("Heading 5", text="References")
    for key, entry in bib:
        new_par("references", runs=strip_trailing_space(conv.runs(entry)))

    # the body section (two columns) must stay last: move final sectPr to the end
    body_el.remove(final_sect)
    body_el.append(final_sect)

    # running header placeholder "Paper Title" -> our title
    for sec in doc.sections:
        for hdr in (sec.header, sec.even_page_header, sec.first_page_header):
            for hp in hdr.paragraphs:
                if hp.text.strip() == "Paper Title":
                    for r in list(hp.runs)[1:]:
                        r._r.getparent().remove(r._r)
                    hp.runs[0].text = TITLE

    doc.core_properties.title = TITLE
    doc.core_properties.author = "M. Gargi, V. Naga Adithya, T. Shaun, P. Sampath, D. Tharun"
    doc.core_properties.subject = ""
    doc.core_properties.comments = ""
    doc.save(OUT_DOCX)
    export_pdf()
    print("wrote", OUT_DOCX, "and", OUT_PDF)


def ri_is_head(cells, rows, nhead):
    return rows.index(cells) < nhead


def build_table(doc, conv, rows, nhead, ncols, tbl_pr_template, has_note=False):
    # column widths: each column gets what its longest single-span cell needs (about 95 twips
    # per character at 8 pt plus cell padding); long text columns absorb any shortfall or slack
    plain_len = lambda t: len(re.sub(r"\\cite\{[^}]*\}", "[00]", re.sub(r"\\[a-zA-Z]+|[{}$~]", "", t)))  # noqa: E731
    need = [0] * ncols
    for cells in rows:
        c = 0
        for txt, span in cells:
            if span == 1:
                per_char = 115 if ri_is_head(cells, rows, nhead) else 80   # 8 pt Times, bold caps heads
                need[c] = max(need[c], min(plain_len(txt), 34) * per_char + 140)
            c += span
    widths = list(need)
    excess = sum(widths) - COL_WIDTH_TW
    if excess > 0:  # shrink only columns wider than a short-number column, in proportion
        wide = [k for k in range(ncols) if widths[k] > 900]
        pool = sum(widths[k] for k in wide)
        for k in wide:
            widths[k] -= int(excess * widths[k] / pool)
    else:  # give the slack to the widest column
        widths[max(range(ncols), key=lambda k: widths[k])] -= excess
    widths[-1] += COL_WIDTH_TW - sum(widths)

    table = doc.add_table(rows=len(rows), cols=ncols)
    tbl = table._tbl
    tbl.remove(tbl.tblPr)
    tpr = copy.deepcopy(tbl_pr_template)
    # narrow cell padding (1 mm) so eight-column tables fit one column, as the LaTeX tables do
    mar = etree.Element(qn("w:tblCellMar"))
    look = tpr.find(qn("w:tblLook"))
    if look is not None:
        look.addprevious(mar)          # schema order: tblCellMar comes before tblLook
    else:
        tpr.append(mar)
    for side in ("left", "right"):
        e = etree.SubElement(mar, qn("w:" + side))
        e.set(qn("w:w"), "57"); e.set(qn("w:type"), "dxa")
    tbl.insert(0, tpr)
    grid = tbl.find(qn("w:tblGrid"))
    for gc, wd in zip(grid.findall(qn("w:gridCol")), widths):
        gc.set(qn("w:w"), str(wd))
    for ri, cells in enumerate(rows):
        tr = table.rows[ri]
        if ri < nhead:
            trpr = tr._tr.get_or_add_trPr()
            trpr.append(etree.SubElement(trpr, qn("w:tblHeader")))
        c = 0
        for txt, span in cells:
            cell = tr.cells[c]
            if span > 1:
                cell = cell.merge(tr.cells[c + span - 1])
            p = cell.paragraphs[0]
            p.style = doc.styles["table col head" if ri < nhead else "table copy"]
            txt = re.sub(r"\$\^\\dagger\$", "", txt) if "dagger" in txt else txt
            runs = strip_trailing_space(conv.runs(txt))
            add_runs(p, runs)
            if has_note and ri >= nhead and "FedAvgM" in txt:
                sup = p.add_run("a"); sup.font.superscript = True
            if ri >= nhead:
                # text columns left-aligned, short value cells centred
                p.alignment = 0 if (c == 0 or plain_len(txt) > 24) else 1
            if ri < len(rows) - 1:
                p.paragraph_format.keep_with_next = True   # keep the table in one piece
            p.paragraph_format.keep_together = True
            tcpr = cell._tc.get_or_add_tcPr()
            tcw = tcpr.find(qn("w:tcW"))
            if tcw is None:
                tcw = etree.SubElement(tcpr, qn("w:tcW"))
            tcw.set(qn("w:w"), str(sum(widths[c:c + span])))
            tcw.set(qn("w:type"), "dxa")
            c += span


def export_pdf():
    app = word_app()
    try:
        d = app.Documents.Open(OUT_DOCX)
        d.Fields.Update()
        d.BuiltInDocumentProperties("Title").Value = TITLE   # carried into the PDF metadata
        d.Save()
        d.ExportAsFixedFormat(OUT_PDF, 17)  # wdExportFormatPDF
        d.Close(False)
    finally:
        app.Quit()


if __name__ == "__main__":
    main()
