"""Générateur de rapports PDF : Markdown (rapports/src) -> Typst -> PDF daté (rapports/).

Choix (ADR 002) : le paquet Python `typst` embarque le compilateur, donc aucun outil système
(LaTeX, GTK...) n'est requis. Un petit convertisseur Markdown suffit car nous écrivons nous-mêmes
les sources : titres, listes, tableaux, code, images, gras, italique, liens, citations.

Usage : python tools/make_report.py rapports/src/sprint-00_fondations.md   ou   --all
Le fichier source commence par un en-tête : `title`, `subtitle`, `date`, `output`.
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import typst
import yaml

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "rapports" / "src"

TEMPLATE = r"""
#set document(title: "@TITLE@", author: ("Ouassim Derja", "Badreddine Benhila"))
#set page(paper: "a4", margin: (x: 2cm, top: 2.2cm, bottom: 2cm),
  header: context if counter(page).get().first() > 1 [
    #set text(8pt, fill: rgb("#64748b")); RoboHive #h(1fr) @TITLE@ ],
  footer: context [ #set text(8pt, fill: rgb("#64748b")); @DATE@ #h(1fr) #counter(page).display("1 / 1", both: true) ])
#set text(font: ("Segoe UI", "Arial", "Libertinus Serif"), size: 10pt, lang: "fr")
#set par(justify: true, leading: 0.62em)
#show heading.where(level: 1): it => block(above: 1.5em, below: .7em)[#set text(15pt, fill: rgb("#0f4c81")); #it.body
  #v(-.5em) #line(length: 100%, stroke: .6pt + rgb("#f59e0b"))]
#show heading.where(level: 2): it => block(above: 1.2em, below: .6em)[#set text(12pt, fill: rgb("#1e293b")); #it.body]
#show heading.where(level: 3): it => block(above: 1em, below: .5em)[#set text(10.5pt, fill: rgb("#334155")); #it.body]
#show raw.where(block: true): it => block(fill: rgb("#f1f5f9"), inset: 8pt, radius: 4pt, width: 100%, text(8pt, it))
#show raw.where(block: false): it => box(fill: rgb("#f1f5f9"), inset: (x: 2pt), outset: (y: 2pt), radius: 2pt,
  text(8.6pt, it))
#show link: set text(fill: rgb("#0f4c81"))
#set table(stroke: .4pt + rgb("#cbd5e1"), inset: 5pt,
  fill: (_, y) => if y == 0 { rgb("#0f4c81") } else if calc.even(y) { rgb("#f8fafc") })
#show table.cell.where(y: 0): set text(fill: white, weight: "bold")
#show table: set text(8.5pt)
#show table: set par(justify: false)
#block(fill: rgb("#0f4c81"), inset: 16pt, radius: 6pt, width: 100%)[
  #set text(fill: white)
  #text(9pt, fill: rgb("#fbbf24"), weight: "bold")[PROJET IAD · ROBOHIVE · MASTER SDA] \
  #v(2pt) #text(20pt, weight: "bold")[@TITLE@] \
  #text(11pt)[@SUBTITLE@] #v(4pt)
  #text(9pt)[Ouassim Derja et Badreddine Benhila #h(1fr) @DATE@]
]
"""


def escape(text: str) -> str:
    """Neutralise les caractères que Typst interpréterait comme de la syntaxe."""
    return re.sub(r"([\\#$*_`<>@\[\]~])", r"\\\1", text)


def inline(text: str) -> str:
    """Convertit le style en ligne : `code`, **gras**, *italique*, [lien](url)."""
    out: list[str] = []
    pattern = re.compile(r"(`[^`]+`|\*\*.+?\*\*|\*[^*\s][^*]*\*|\[[^\]]+\]\([^)]+\))")
    for part in pattern.split(text):
        if part.startswith("`") and part.endswith("`") and len(part) > 2:
            out.append('#raw("' + part[1:-1].replace("\\", "\\\\").replace('"', '\\"') + '")')
        elif part.startswith("**") and len(part) > 4:
            out.append("#strong[" + inline(part[2:-2]) + "]")
        elif part.startswith("*") and part.endswith("*") and len(part) > 2:
            out.append("#emph[" + inline(part[1:-1]) + "]")
        elif match := re.fullmatch(r"\[([^\]]+)\]\(([^)]+)\)", part):
            label, url = match.groups()
            out.append(f'#link("{url}")[{escape(label)}]' if url.startswith("http") else escape(label))
        else:
            out.append(escape(part))
    return "".join(out)


def table(rows: list[str]) -> str:
    """Convertit un tableau Markdown en tableau Typst (largeurs proportionnelles au contenu)."""
    cells = [[c.strip().replace("\x00", "|") for c in r.strip().replace("\\|", "\x00").strip("|").split("|")]
             for r in rows]
    header, body = cells[0], cells[2:]
    width = len(header)
    body = [(r + [""] * width)[:width] for r in body]
    weights = [max(6, min(45, max(len(r[i]) for r in [header, *body]))) for i in range(width)]
    content = ",\n".join(f"[{inline(c)}]" for r in [header, *body] for c in r)
    return f"#table(columns: ({', '.join(f'{w}fr' for w in weights)},),\n{content})\n"


def convert(markdown: str) -> str:
    """Convertit un document Markdown ligne par ligne en source Typst."""
    out: list[str] = []
    lines = markdown.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("```"):
            end = next((j for j in range(i + 1, len(lines)) if lines[j].startswith("```")), len(lines))
            out.append("\n".join(["`````" + (line[3:].strip() or "text"), *lines[i + 1:end], "`````"]))
            i = end
        elif heading := re.match(r"(#{1,4}) (.*)", line):
            out.append("=" * len(heading[1]) + " " + inline(heading[2]))
        elif image := re.fullmatch(r"!\[([^\]]*)\]\(([^)]+)\)", line.strip()):
            caption, path = image.groups()
            full = "/" + (SRC / path).resolve().relative_to(ROOT).as_posix()
            out.append(f'#figure(image("{full}", width: 100%), caption: [{inline(caption)}])')
        elif line.lstrip().startswith("|") and i + 1 < len(lines) and re.match(r"\s*\|[\s:|-]+$", lines[i + 1]):
            end = i
            while end < len(lines) and lines[end].lstrip().startswith("|"):
                end += 1
            out.append(table(lines[i:end]))
            i = end - 1
        elif line.startswith("> "):
            out.append('#block(fill: rgb("#fffbeb"), stroke: (left: 2pt + rgb("#f59e0b")), inset: 8pt, '
                       f"width: 100%)[{inline(line[2:])}]")
        elif item := re.match(r"(\s*)[-*] (.*)", line):
            out.append(item[1] + "- " + inline(item[2]))
        elif item := re.match(r"(\s*)(\d+)\. (.*)", line):
            out.append(f"{item[1]}{item[2]}. {inline(item[3])}")
        elif re.fullmatch(r"-{3,}", line.strip()):
            out.append("#line(length: 100%, stroke: .4pt + rgb(\"#cbd5e1\"))")
        else:
            out.append(inline(line))
        i += 1
    return "\n".join(out)


def build(source: Path) -> Path:
    """Compile une source Markdown et renvoie le chemin du PDF produit."""
    _, front, body = source.read_text(encoding="utf-8").split("---\n", 2)
    meta = yaml.safe_load(front)
    header = TEMPLATE
    for key in ("title", "subtitle", "date"):
        header = header.replace(f"@{key.upper()}@", str(meta.get(key, "")))
    temporary = source.with_suffix(".typ")
    temporary.write_text(header + convert(body), encoding="utf-8")
    target = ROOT / "rapports" / f"{meta['date']}_{meta['output']}.pdf"
    try:
        typst.compile(str(temporary), output=str(target), root=str(ROOT))
    finally:
        temporary.unlink(missing_ok=True)
    print("PDF :", target.relative_to(ROOT), f"({target.stat().st_size // 1024} Ko)")
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", nargs="*", type=Path)
    parser.add_argument("--all", action="store_true")
    args = parser.parse_args()
    for path in sorted(SRC.glob("*.md")) if args.all else args.sources:
        build(path.resolve())
