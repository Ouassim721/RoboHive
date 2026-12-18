# ADR 002 — Rapports PDF avec Typst
**Options.** LaTeX (lourd), WeasyPrint (bibliothèques GTK sous Windows), Typst (paquet Python autonome).
**Décision.** Markdown converti par `tools/make_report.py`, puis compilé par le paquet `typst`.
**Conséquences.** Les sources restent lisibles dans `rapports/src/` et les PDF sont régénérables sans outil externe.
