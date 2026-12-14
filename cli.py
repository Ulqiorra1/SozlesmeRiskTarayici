# cli.py
"""Sözleşme Risk Tarayıcı — komut satırı arayüzü.

Örnekler:
    python cli.py scan data/contracts/kira_sozlesmesi_1.docx --mode regex_rag_llm --html out.html --json out.json
    python cli.py scan data/contracts/kira_sozlesmesi_1.docx --taraf guclu   # kiraya veren gözüyle
    python cli.py scan-dir data/contracts --mode regex
    python cli.py compare a.pdf b.docx
    python cli.py evaluate --modes regex regex_rag regex_rag_llm
    python cli.py build-index
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import config
from src.agents.orchestrator import Orchestrator
from src.compare import compare_results, format_comparison
from src.models import ScanResult
from src.report.html_report import save_html
from src.report.json_report import save_json
from src.workflow.reader import DocumentReadError
from src.workflow.cleaner import tr_upper
from src.workflow.scorer import level_hint

try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.table import Table

    console: Console | None = Console()
except ImportError:  # rich yoksa düz metin
    console = None

RICH_LEVEL_STYLE = {"düşük": "bold green", "orta": "bold yellow", "yüksek": "bold dark_orange", "kritik": "bold red"}


def print_result(result: ScanResult, verbose: bool = True) -> None:
    """Tarama sonucunu konsola renkli (rich) veya düz metin olarak yazar."""
    risky = result.risky_findings
    head = (f"{result.file_name} · tür: {result.contract_type} · mod: {config.MODE_LABELS[result.mode]} · "
            f"taraf: {config.PERSPECTIVES.get(result.perspective, result.perspective)}\n"
            f"Skor: {result.total_score:.1f} / 100 → {tr_upper(result.level)} ({level_hint(result.level)}) · "
            f"riskli madde: {len({f.clause.id for f in risky})}/{len(result.clauses)} · süre: {result.elapsed_seconds:.2f} sn")
    if console is None:
        print("=" * 80)
        print(head)
        for k in config.CATEGORIES:
            print(f"  {config.CATEGORY_LABELS[k]:32s} {result.category_scores.get(k, 0):6.1f}")
        if verbose:
            for f in risky:
                print(f"  [{f.severity:6s}] {f.clause_score:5.1f}  {f.clause.label} – {config.CATEGORY_LABELS[f.category]}")
        for w in result.warnings:
            print("  ! " + w)
        print(config.DISCLAIMER)
        return
    style = RICH_LEVEL_STYLE[result.level]
    console.print(Panel(head, title="Sözleşme Risk Tarayıcı", border_style=style.split()[-1]))
    cat_table = Table(title="Kategori puanları")
    cat_table.add_column("Kategori")
    cat_table.add_column("Ağırlık", justify="right")
    cat_table.add_column("Puan", justify="right")
    from src.workflow.scorer import level_for

    for k in config.CATEGORIES:
        v = result.category_scores.get(k, 0.0)
        cat_table.add_row(config.CATEGORY_LABELS[k], f"{result.category_weights.get(k, 0):g}",
                          f"[{RICH_LEVEL_STYLE[level_for(v)]}]{v:.1f}[/]")
    console.print(cat_table)
    if verbose and risky:
        table = Table(title="Riskli maddeler (≥ 25 puan)")
        for col in ("Seviye", "Puan", "Madde", "Kategori", "Değerler"):
            table.add_column(col)
        for f in risky:
            values = "; ".join(v.display() for v in f.extracted[:3])
            table.add_row(f"[{RICH_LEVEL_STYLE[f.severity]}]{f.severity}[/]", f"{f.clause_score:.1f}",
                          f.clause.label, config.CATEGORY_LABELS[f.category], values)
        console.print(table)
    for w in result.warnings:
        console.print(f"[yellow]• {w}[/]")
    console.print(f"[italic]{config.DISCLAIMER}[/]")


def cmd_scan(args: argparse.Namespace) -> int:
    orch = Orchestrator(args.mode, perspective=args.taraf)
    try:
        result = orch.scan(Path(args.file))
    except DocumentReadError as exc:
        print(f"Hata: {exc}", file=sys.stderr)
        return 2
    print_result(result)
    if args.html:
        print(f"HTML rapor: {save_html(result, args.html)}")
    if args.json:
        print(f"JSON çıktı: {save_json(result, args.json)}")
    elif args.save:
        print(f"JSON çıktı: {save_json(result)}")
    return 0


def cmd_scan_dir(args: argparse.Namespace) -> int:
    orch = Orchestrator(args.mode, perspective=args.taraf)
    files = sorted(p for p in Path(args.directory).iterdir() if p.suffix.lower() in config.SUPPORTED_EXTENSIONS)
    if not files:
        print("Klasörde desteklenen dosya bulunamadı.", file=sys.stderr)
        return 1
    rows = []
    for path in files:
        try:
            result = orch.scan(path)
        except DocumentReadError as exc:
            print(f"{path.name}: okunamadı ({exc})", file=sys.stderr)
            continue
        print_result(result, verbose=args.verbose)
        if args.save:
            save_json(result)
        rows.append((path.name, result.contract_type, result.total_score, result.level, len(result.risky_findings)))
    if console is not None:
        table = Table(title="Özet")
        for col in ("Dosya", "Tür", "Skor", "Seviye", "Riskli bulgu"):
            table.add_column(col)
        for name, ctype, score, level, n in rows:
            table.add_row(name, ctype, f"{score:.1f}", f"[{RICH_LEVEL_STYLE[level]}]{level}[/]", str(n))
        console.print(table)
    else:
        for row in rows:
            print(" | ".join(str(x) for x in row))
    return 0


def cmd_compare(args: argparse.Namespace) -> int:
    orch = Orchestrator(args.mode, perspective=args.taraf)
    try:
        a, b = orch.scan(Path(args.file_a)), orch.scan(Path(args.file_b))
    except DocumentReadError as exc:
        print(f"Hata: {exc}", file=sys.stderr)
        return 2
    print(format_comparison(compare_results(a, b)))
    print(config.DISCLAIMER)
    return 0


def cmd_evaluate(args: argparse.Namespace) -> int:
    from src.evaluation.evaluate import (
        OCR_COLUMNS,
        SUMMARY_COLUMNS,
        load_ocr_rows,
        run_evaluation,
        summary_rows,
        to_markdown,
    )

    results, paths = run_evaluation(args.modes, include_ocr=args.include_ocr)
    print(to_markdown(summary_rows(results), SUMMARY_COLUMNS + ["LLM çağrısı", "Not"]))
    if args.include_ocr:
        if "ocr" in paths:
            print("\nOCR etkisi (dijital ve taranmış sürüm):")
            print(to_markdown(load_ocr_rows(paths["ocr"]), OCR_COLUMNS))
        else:
            print("\nOCR karşılaştırması yapılamadı (Tesseract kurulu değil veya taranmış örnek yok).")
    for key, p in paths.items():
        print(f"{key}: {p}")
    return 0


def cmd_build_index(_args: argparse.Namespace) -> int:
    from src.tools.rag import KnowledgeBase

    kb = KnowledgeBase(force_rebuild=True)
    print(f"RAG indeksi kuruldu: {len(kb.notes)} not → {config.RAG_INDEX_PATH}")
    return 0


def _add_party_option(p: argparse.ArgumentParser) -> None:
    p.add_argument(
        "--taraf", default=config.DEFAULT_PERSPECTIVE, choices=list(config.PERSPECTIVES),
        help="Ben hangi tarafım? " + "; ".join(f"{k} = {v}" for k, v in config.PERSPECTIVES.items())
        + f" (varsayılan: {config.DEFAULT_PERSPECTIVE})",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="cli.py", description=f"Sözleşme Risk Tarayıcı — {config.DISCLAIMER}")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("scan", help="Tek bir sözleşmeyi tara")
    p.add_argument("file")
    p.add_argument("--mode", default="regex_rag_llm", choices=config.MODES)
    p.add_argument("--html", help="HTML rapor yolu")
    p.add_argument("--json", help="JSON çıktı yolu")
    p.add_argument("--save", action="store_true", help="JSON'u data/results altına kaydet")
    _add_party_option(p)
    p.set_defaults(func=cmd_scan)

    p = sub.add_parser("scan-dir", help="Klasördeki tüm sözleşmeleri tara")
    p.add_argument("directory")
    p.add_argument("--mode", default="regex", choices=config.MODES)
    p.add_argument("--save", action="store_true")
    p.add_argument("--verbose", action="store_true", help="Her dosya için riskli maddeleri de yaz")
    _add_party_option(p)
    p.set_defaults(func=cmd_scan_dir)

    p = sub.add_parser("compare", help="İki sözleşmeyi karşılaştır")
    p.add_argument("file_a")
    p.add_argument("file_b")
    p.add_argument("--mode", default="regex_rag", choices=config.MODES)
    _add_party_option(p)
    p.set_defaults(func=cmd_compare)

    p = sub.add_parser("evaluate", help="3 yapıyı P/R/F1 ile karşılaştır")
    p.add_argument("--modes", nargs="+", default=config.MODES, choices=config.MODES)
    p.add_argument("--include-ocr", action="store_true", help="Dijital / taranmış (OCR) sürüm karşılaştırması")
    p.set_defaults(func=cmd_evaluate)

    p = sub.add_parser("build-index", help="RAG indeksini yeniden kur")
    p.set_defaults(func=cmd_build_index)
    return parser


def main(argv: list[str] | None = None) -> int:
    config.setup_logging()
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
