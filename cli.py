# cli.py
"""Sözleşme Risk Tarayıcı — komut satırı arayüzü.

Örnekler:
    python cli.py scan data/contracts/kira_sozlesmesi_1.docx --mode regex_rag_llm --html out.html --json out.json
    python cli.py scan data/contracts/kira_sozlesmesi_1.docx --taraf guclu   # kiraya veren gözüyle
    python cli.py scan-dir data/contracts --mode regex
    python cli.py compare a.pdf b.docx
    python cli.py evaluate --set dev --tune     # dev'de eşik seç + dondur (src.evaluation.evaluate ile aynı seçenekler)
    python cli.py evaluate --set test           # bağımsız test kümesi (eşik ayarı yok)

Beklenen hatalar (dosya yok, belge okunamadı, OCR yok, sözlük geçersiz, LLM hatası) Türkçe bir
mesajla ve 2 çıkış koduyla bildirilir; `scan-dir` bir dosyada hata alınca diğerlerine devam eder
ve sonda özet verir (hatalı dosya varsa çıkış kodu 1).
"""
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

import config
from src.agents.orchestrator import Orchestrator
from src.compare import compare_results, format_comparison
from src.models import ScanResult
from src.report.html_report import save_html
from src.report.json_report import save_json
from src.tools.llm_client import LLMError
from src.workflow.cleaner import tr_upper
from src.workflow.ocr import OcrUnavailableError
from src.workflow.reader import DocumentReadError
from src.workflow.scanner import LexiconError
from src.workflow.scorer import level_for, level_hint

try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.table import Table
    from rich.text import Text

    console: Console | None = Console()
except ImportError:  # rich yoksa düz metin
    console = None

logger = logging.getLogger("cli")

RICH_LEVEL_STYLE = {"düşük": "bold green", "orta": "bold yellow", "yüksek": "bold dark_orange", "kritik": "bold red"}

EXIT_OK, EXIT_PARTIAL, EXIT_ERROR, EXIT_UNEXPECTED = 0, 1, 2, 3


def friendly_error(exc: BaseException) -> str:
    """Beklenen hata türlerini kullanıcıya gösterilecek Türkçe mesaja çevirir."""
    if isinstance(exc, LexiconError):
        return f"Risk sözlüğü geçersiz: {exc}"
    if isinstance(exc, DocumentReadError):
        return f"Belge okunamadı: {exc}"
    if isinstance(exc, OcrUnavailableError):
        return f"OCR kullanılamıyor: {exc}"
    if isinstance(exc, LLMError):
        return f"Yapay zekâ (LLM) hatası: {exc}"
    if isinstance(exc, FileNotFoundError):
        return f"Dosya bulunamadı: {exc.filename or exc}"
    if isinstance(exc, PermissionError):
        return f"Dosyaya erişim izni yok: {exc.filename or exc}"
    if isinstance(exc, OSError):
        return f"Dosya işlemi başarısız: {exc}"
    if isinstance(exc, ValueError):
        return f"Geçersiz değer: {exc}"
    return f"Beklenmeyen hata ({exc.__class__.__name__}): {exc}"


EXPECTED_ERRORS: tuple[type[BaseException], ...] = (
    LexiconError, DocumentReadError, OcrUnavailableError, LLMError, OSError, ValueError,
)


def _err(message: str) -> None:
    print(f"Hata: {message}", file=sys.stderr)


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
        if result.low_score_findings:
            print(f"  Düşük puanlı eşleşme (< {config.CLAUSE_RISK_THRESHOLD:g} puan): {len(result.low_score_findings)} — skora dahil edilmedi")
        for w in result.warnings:
            print("  ! " + w)
        print(config.DISCLAIMER)
        return
    style = RICH_LEVEL_STYLE[result.level]
    # Dosya adı ve uyarılar rich biçimlendirmesi olarak yorumlanmasın
    console.print(Panel(Text(head), title="Sözleşme Risk Tarayıcı", border_style=style.split()[-1]))
    cat_table = Table(title="Kategori puanları")
    cat_table.add_column("Kategori")
    cat_table.add_column("Ağırlık", justify="right")
    cat_table.add_column("Puan", justify="right")
    for k in config.CATEGORIES:
        v = result.category_scores.get(k, 0.0)
        cat_table.add_row(config.CATEGORY_LABELS[k], f"{result.category_weights.get(k, 0):g}",
                          f"[{RICH_LEVEL_STYLE[level_for(v)]}]{v:.1f}[/]")
    console.print(cat_table)
    if verbose and risky:
        from rich.markup import escape

        table = Table(title="Riskli maddeler (≥ 25 puan)")
        for col in ("Seviye", "Puan", "Madde", "Kategori", "Değerler"):
            table.add_column(col)
        for f in risky:
            values = "; ".join(v.display() for v in f.extracted[:3])
            table.add_row(f"[{RICH_LEVEL_STYLE[f.severity]}]{f.severity}[/]", f"{f.clause_score:.1f}",
                          escape(f.clause.label), config.CATEGORY_LABELS[f.category], escape(values))
        console.print(table)
    if result.low_score_findings:
        console.print(f"[dim]Düşük puanlı eşleşme (< {config.CLAUSE_RISK_THRESHOLD:g} puan): "
                      f"{len(result.low_score_findings)} — skora dahil edilmedi[/dim]")
    for w in result.warnings:
        console.print(f"• {w}", style="yellow", markup=False)
    console.print(config.DISCLAIMER, style="italic", markup=False)


def _orchestrator(args: argparse.Namespace) -> Orchestrator:
    orch = Orchestrator(args.mode, perspective=args.taraf, allow_external_llm=args.harici_api_onayi)
    if getattr(orch.llm, "external", False) and orch.llm.is_available():
        if args.harici_api_onayi:
            print(f"Uyarı: {config.EXTERNAL_API_WARNING}", file=sys.stderr)
        else:
            print(f"Uyarı: {config.EXTERNAL_API_WARNING} Onay verilmediği için yapay zekâ görüşü alınmayacak "
                  "(onaylamak için --harici-api-onayi).", file=sys.stderr)
    return orch


def cmd_scan(args: argparse.Namespace) -> int:
    result = _orchestrator(args).scan(Path(args.file))
    print_result(result)
    if args.html:
        print(f"HTML rapor: {save_html(result, args.html)}")
    if args.json:
        print(f"JSON çıktı: {save_json(result, args.json)}")
    elif args.save:
        print(f"JSON çıktı: {save_json(result)}")
    return EXIT_OK


def cmd_scan_dir(args: argparse.Namespace) -> int:
    directory = Path(args.directory)
    if not directory.is_dir():
        raise FileNotFoundError(2, "Klasör bulunamadı", str(directory))
    files = sorted(p for p in directory.iterdir() if p.suffix.lower() in config.SUPPORTED_EXTENSIONS)
    if not files:
        _err(f"Klasörde desteklenen dosya bulunamadı ({', '.join(config.SUPPORTED_EXTENSIONS)}).")
        return EXIT_PARTIAL
    orch = _orchestrator(args)
    rows: list[tuple[str, str, float, str, int]] = []
    failed: list[tuple[str, str]] = []
    for path in files:
        try:
            result = orch.scan(path)
            if args.save:
                save_json(result)
        except Exception as exc:  # noqa: BLE001 - bir dosyadaki hata diğerlerini durdurmaz
            if not isinstance(exc, EXPECTED_ERRORS):
                logger.exception("%s taranırken beklenmeyen hata", path.name)
            failed.append((path.name, friendly_error(exc)))
            _err(f"{path.name}: {friendly_error(exc)}")
            continue
        print_result(result, verbose=args.verbose)
        rows.append((path.name, result.contract_type, result.total_score, result.level, len(result.risky_findings)))
    if console is not None and rows:
        table = Table(title="Özet")
        for col in ("Dosya", "Tür", "Skor", "Seviye", "Riskli bulgu"):
            table.add_column(col)
        for name, ctype, score, level, n in rows:
            table.add_row(name, ctype, f"{score:.1f}", f"[{RICH_LEVEL_STYLE[level]}]{level}[/]", str(n))
        console.print(table)
    elif rows:
        for row in rows:
            print(" | ".join(str(x) for x in row))
    print(f"\nÖzet: {len(rows)} dosya tarandı, {len(failed)} dosya okunamadı.")
    for name, message in failed:
        print(f"  ✗ {name}: {message}")
    return EXIT_PARTIAL if failed else EXIT_OK


def cmd_compare(args: argparse.Namespace) -> int:
    orch = _orchestrator(args)
    a, b = orch.scan(Path(args.file_a)), orch.scan(Path(args.file_b))
    print(format_comparison(compare_results(a, b)))
    print(config.DISCLAIMER)
    return EXIT_OK


def cmd_evaluate(args: argparse.Namespace) -> int:
    """Değerlendirmeyi `src.evaluation.evaluate.main`'e devreder (seçenekler ve çıktı tek yerde)."""
    from src.evaluation import evaluate

    return evaluate.main(list(args.eval_args))


def _add_common_options(p: argparse.ArgumentParser) -> None:
    p.add_argument(
        "--taraf", default=config.DEFAULT_PERSPECTIVE, choices=list(config.PERSPECTIVES),
        help="Ben hangi tarafım? " + "; ".join(f"{k} = {v}" for k, v in config.PERSPECTIVES.items())
        + f" (varsayılan: {config.DEFAULT_PERSPECTIVE})",
    )
    p.add_argument(
        "--harici-api-onayi", action="store_true",
        help="LLM sağlayıcısı harici bir API ise (OpenAI-uyumlu) sözleşme metninin gönderilmesine açıkça izin ver. "
             "Verilmezse yalnızca kural tabanlı açıklamalar kullanılır.",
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
    _add_common_options(p)
    p.set_defaults(func=cmd_scan)

    p = sub.add_parser("scan-dir", help="Klasördeki tüm sözleşmeleri tara (hatalı dosyaları atlayıp devam eder)")
    p.add_argument("directory")
    p.add_argument("--mode", default="regex", choices=config.MODES)
    p.add_argument("--save", action="store_true")
    p.add_argument("--verbose", action="store_true", help="Her dosya için riskli maddeleri de yaz")
    _add_common_options(p)
    p.set_defaults(func=cmd_scan_dir)

    p = sub.add_parser("compare", help="İki sözleşmeyi karşılaştır")
    p.add_argument("file_a")
    p.add_argument("file_b")
    p.add_argument("--mode", default="regex_rag", choices=config.MODES)
    _add_common_options(p)
    p.set_defaults(func=cmd_compare)

    # Seçenekler src.evaluation.evaluate.main tarafından ayrıştırılır (cli.py evaluate --help)
    p = sub.add_parser("evaluate", help="3 yapıyı P/R/F1 ile karşılaştır (cli.py evaluate --help)", add_help=False)
    p.set_defaults(func=cmd_evaluate)
    return parser


def main(argv: list[str] | None = None) -> int:
    config.setup_logging()
    parser = build_parser()
    args, extra = parser.parse_known_args(argv)
    if args.command == "evaluate":
        args.eval_args = extra
    elif extra:
        parser.error(f"tanınmayan argümanlar: {' '.join(extra)}")
    try:
        return args.func(args)
    except EXPECTED_ERRORS as exc:
        _err(friendly_error(exc))
        return EXIT_ERROR
    except KeyboardInterrupt:
        _err("İşlem kullanıcı tarafından durduruldu.")
        return 130
    except Exception as exc:  # noqa: BLE001
        logger.exception("Beklenmeyen hata")
        _err(friendly_error(exc))
        return EXIT_UNEXPECTED


if __name__ == "__main__":
    raise SystemExit(main())
