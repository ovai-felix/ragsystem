import logging
from pathlib import Path

import click
from rich.console import Console
from rich.table import Table

from rag.models import DocType
from rag.pipeline import run_ingestion

console = Console()


@click.command()
@click.option("--dir", "input_dir", required=True, type=click.Path(exists=True, path_type=Path), help="Directory containing documents to ingest")
@click.option("--doc-type", type=click.Choice(["manual", "ticket", "paper"]), default=None, help="Force document type for all files")
@click.option("--verbose", is_flag=True, help="Enable debug logging")
def main(input_dir: Path, doc_type: str | None, verbose: bool) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    doc_type_override = DocType(doc_type) if doc_type else None

    console.print(f"\n[bold]Ingesting documents from:[/bold] {input_dir}\n")

    with console.status("[bold green]Processing documents..."):
        result = run_ingestion(input_dir, doc_type_override=doc_type_override)

    table = Table(title="Ingestion Summary")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="green")
    table.add_row("Files processed", str(result.files_processed))
    table.add_row("Files failed", str(result.files_failed))
    table.add_row("Chunks created", str(result.chunks_created))
    table.add_row("Elapsed time", f"{result.elapsed_seconds:.1f}s")

    console.print(table)

    if result.errors:
        console.print("\n[bold red]Errors:[/bold red]")
        for err in result.errors:
            console.print(f"  - {err}")


if __name__ == "__main__":
    main()
