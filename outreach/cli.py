"""Command-line entrypoint.

    python -m outreach run acme.com
    python -m outreach run acme.com --mock        # offline end-to-end demo
    python -m outreach run acme.com --dry-run      # gather + preview, never send
    python -m outreach run acme.com --sandbox      # real APIs, Brevo drops mail

One domain in; four stages fire; a human confirms once before any email sends.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from .config import Settings
from .http_client import HttpClient
from . import email_copy
from .mock_data import MockHttpClient
from .pipeline import GatherResult, OutreachPipeline

# Rich makes the live demo readable; degrade gracefully if it isn't installed.
try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.prompt import Confirm
    from rich.table import Table

    console = Console()
    RICH = True
except ImportError:  # pragma: no cover
    console = None
    RICH = False


def _say(message: str) -> None:
    if RICH:
        console.print(message)
    else:
        print(message)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="outreach", description="Automated cold-outreach pipeline."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="run the full pipeline for one seed domain")
    run.add_argument("domain", help="seed company domain, e.g. acme.com")
    run.add_argument("--max-companies", type=int, default=10,
                     help="max lookalike companies to source (default 10)")
    run.add_argument("--per-company", type=int, default=3,
                     help="max decision-makers per company (default 3)")
    run.add_argument("--mock", action="store_true",
                     help="run offline with canned data (no keys, no credits)")
    run.add_argument("--dry-run", action="store_true",
                     help="gather + preview only; never send")
    run.add_argument("--sandbox", action="store_true",
                     help="hit real APIs but have Brevo drop the email")
    run.add_argument("--yes", action="store_true",
                     help="skip the confirmation prompt (use with care)")
    run.add_argument("--out", default="runs",
                     help="directory to write the run artifact (default ./runs)")
    return parser


def _print_plan(result: GatherResult) -> None:
    skipped = len(result.prospects) - len(result.emailable)
    if RICH:
        table = Table(title="Outreach plan — review before sending")
        table.add_column("#", justify="right", style="dim")
        table.add_column("Name")
        table.add_column("Title")
        table.add_column("Company")
        table.add_column("Email", style="cyan")
        for i, p in enumerate(result.emailable, 1):
            table.add_row(str(i), p.full_name, p.job_title,
                          p.company_name or p.company_domain, p.email)
        console.print(table)
    else:
        print("\nOutreach plan:")
        for i, p in enumerate(result.emailable, 1):
            print(f"  {i}. {p.full_name} — {p.job_title} @ "
                  f"{p.company_name or p.company_domain} <{p.email}>")
    if skipped:
        _say(f"[dim]({skipped} contact(s) skipped — no resolvable email)[/dim]"
             if RICH else f"  ({skipped} skipped — no resolvable email)")


def _preview_email(result: GatherResult, seed: str, sender: str) -> None:
    sample = result.emailable[0]
    subject, _html, text = email_copy.render(sample, seed, sender)
    body = f"To: {sample.email}\nSubject: {subject}\n\n{text}"
    if RICH:
        console.print(Panel(body, title="Sample email", border_style="green"))
    else:
        print("\n--- Sample email ---\n" + body)


def _save_artifact(out_dir: str, seed: str, result: GatherResult) -> Path:
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    path = Path(out_dir) / f"{seed}-{stamp}.json"
    payload = {
        "seed_domain": seed,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "companies": [c.to_dict() for c in result.companies],
        "prospects": [p.to_dict() for p in result.prospects],
        "errors": result.errors,
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


def run(args: argparse.Namespace) -> int:
    settings = Settings.from_env()

    missing = settings.missing_keys(args.mock)
    if missing:
        _say(f"[red]Missing required settings:[/red] {', '.join(missing)}"
             if RICH else f"Missing required settings: {', '.join(missing)}")
        _say("Copy .env.example to .env and fill it in (or use --mock).")
        return 2

    seed = args.domain.strip().lower()
    http = MockHttpClient() if args.mock else HttpClient(
        settings.timeout, settings.max_retries
    )
    pipeline = OutreachPipeline(settings, http, reporter=_say)

    if args.mock:
        _say("[yellow]MOCK MODE — no real API calls.[/yellow]" if RICH
             else "MOCK MODE — no real API calls.")

    # Phase 1: gather (read-only)
    result = pipeline.gather(seed, args.max_companies, args.per_company)
    artifact = _save_artifact(args.out, seed, result)

    if not result.emailable:
        _say("\nNo emailable contacts found — nothing to send.")
        _say(f"Run artifact saved to {artifact}")
        return 1

    # --- Safety checkpoint: always show the plan before anything fires ---
    _print_plan(result)
    _preview_email(result, seed, settings.sender_name)

    if args.dry_run:
        _say("\n[bold]Dry run[/bold] — no emails sent." if RICH
             else "\nDry run — no emails sent.")
        _say(f"Run artifact saved to {artifact}")
        return 0

    count = len(result.emailable)
    if not args.yes:
        proceed = (Confirm.ask(f"\nSend {count} emails now?", default=False)
                   if RICH else
                   input(f"\nSend {count} emails now? [y/N] ").strip().lower() == "y")
        if not proceed:
            _say("Aborted — no emails sent.")
            return 0

    # Phase 2: send
    pipeline.send(result.emailable, seed, sandbox=args.sandbox)
    _save_artifact(args.out, seed, result)  # re-save with send outcomes

    sent = sum(1 for p in result.emailable if p.sent)
    _say(f"\n[green]Done.[/green] Sent {sent}/{count}. Artifact: {artifact}"
         if RICH else f"\nDone. Sent {sent}/{count}. Artifact: {artifact}")
    return 0


def main(argv: list[str] | None = None) -> int:
    # Ensure UTF-8 output so em-dashes / arrows render on Windows consoles too.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):  # pragma: no cover
            pass

    args = _build_parser().parse_args(argv)
    if args.command == "run":
        try:
            return run(args)
        except KeyboardInterrupt:
            _say("\nInterrupted.")
            return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
