"""Typer CLI for the Bellforth content pipeline.

Commands
--------
pipeline init-db
pipeline ingest-decks [--path DIR_OR_FILE]
pipeline scan-competitors
pipeline generate [--platform all|linkedin|twitter|facebook] [--count N]
pipeline run-all [--deck-path DIR_OR_FILE] [--platform ...] [--count N]
pipeline review
pipeline approve POST_ID
pipeline reject POST_ID [--note "..."]

Nothing here ever auto-publishes -- ``approve``/``reject`` only change a
generated post's status; actually publishing to a platform is out of scope.
"""

from __future__ import annotations

import logging
import uuid
from typing import Optional

import structlog
import typer
from rich.console import Console
from rich.table import Table

from pipeline.agents.base import AgentResult
from pipeline.config import settings
from pipeline.db.models import GeneratedPost, PostStatus
from pipeline.db.session import get_session
from pipeline.db.session import init_db as _init_db
from pipeline.llm.client import LLMClient
from pipeline.orchestrator import Pipeline

app = typer.Typer(help="Bellforth competitive marketing content pipeline.", no_args_is_help=True)
console = Console()


def _configure_logging() -> None:
    level = getattr(logging, settings.log_level.upper(), logging.INFO)
    structlog.configure(
        wrapper_class=structlog.make_filtering_bound_logger(level),
        processors=[
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.add_log_level,
            structlog.dev.ConsoleRenderer(),
        ],
    )


def _pipeline() -> Pipeline:
    return Pipeline(session_factory=get_session, llm_client=LLMClient())


def _print_result(result: AgentResult) -> None:
    console.print(
        f"[bold]{result.agent_name}[/bold]: "
        f"processed={result.processed_count} skipped={result.skipped_count} "
        f"errors={len(result.errors)}"
    )
    for err in result.errors:
        console.print(f"  [red]- {err}[/red]")


@app.callback()
def main() -> None:
    _configure_logging()


@app.command("init-db")
def init_db_command() -> None:
    """Create tables from the ORM models. Local/dev convenience -- prefer
    ``alembic upgrade head`` in shared/production environments."""
    _init_db()
    console.print("[green]Database initialized.[/green]")


@app.command("ingest-decks")
def ingest_decks_command(
    path: Optional[str] = typer.Option(
        None, "--path", help="Directory or file of decks (.pptx/.pdf) to register and ingest."
    ),
) -> None:
    """Run Agent 1: extract marketing intelligence from pitch decks."""
    result = _pipeline().ingest_decks(path=path)
    _print_result(result)


@app.command("scan-competitors")
def scan_competitors_command() -> None:
    """Run Agent 2: fetch and analyze competitor marketing content."""
    result = _pipeline().scan_competitors()
    _print_result(result)


@app.command("generate")
def generate_command(
    platform: str = typer.Option("all", "--platform", help="all|linkedin|twitter|facebook"),
    count: Optional[int] = typer.Option(
        None, "--count", help="Posts to generate per platform (default: POSTS_PER_PLATFORM)."
    ),
) -> None:
    """Run Agent 3: generate on-brand, differentiated social posts."""
    result = _pipeline().generate_content(platform=platform, count=count)
    _print_result(result)


@app.command("run-all")
def run_all_command(
    deck_path: Optional[str] = typer.Option(
        None, "--deck-path", help="Directory/file of decks to ingest before scanning/generating."
    ),
    platform: str = typer.Option("all", "--platform", help="all|linkedin|twitter|facebook"),
    count: Optional[int] = typer.Option(None, "--count", help="Posts to generate per platform."),
) -> None:
    """Run the full pipeline: Intake -> Scan -> Generate, in order."""
    result = _pipeline().run_all(deck_path=deck_path, platform=platform, count=count)
    for stage_result in result.stage_results:
        _print_result(stage_result)


@app.command("review")
def review_command() -> None:
    """List draft posts awaiting human review, in a readable table."""
    with get_session() as session:
        posts = (
            session.query(GeneratedPost)
            .filter(GeneratedPost.status == PostStatus.DRAFT)
            .order_by(GeneratedPost.created_at.desc())
            .all()
        )

        table = Table(title="Draft posts awaiting review")
        table.add_column("ID", overflow="fold")
        table.add_column("Platform")
        table.add_column("Post copy", overflow="fold")
        table.add_column("Hashtags")

        for p in posts:
            copy_preview = p.post_copy if len(p.post_copy) <= 120 else p.post_copy[:117] + "..."
            table.add_row(str(p.id), p.platform.value, copy_preview, ", ".join(p.hashtags))

        console.print(table)
        if not posts:
            console.print("[dim]No draft posts.[/dim]")


@app.command("approve")
def approve_command(post_id: str = typer.Argument(..., help="Generated post ID.")) -> None:
    """Approve a draft post (status -> approved). Does not publish it."""
    _set_status(post_id, PostStatus.APPROVED)


@app.command("reject")
def reject_command(
    post_id: str = typer.Argument(..., help="Generated post ID."),
    note: Optional[str] = typer.Option(None, "--note", help="Reason for rejection."),
) -> None:
    """Reject a draft post (status -> rejected), optionally with a note."""
    _set_status(post_id, PostStatus.REJECTED, note=note)


def _set_status(post_id: str, status: PostStatus, note: Optional[str] = None) -> None:
    try:
        pk = uuid.UUID(post_id)
    except ValueError:
        console.print(f"[red]Invalid post id: {post_id}[/red]")
        raise typer.Exit(code=1) from None

    with get_session() as session:
        post = session.get(GeneratedPost, pk)
        if post is None:
            console.print(f"[red]No post found with id {post_id}[/red]")
            raise typer.Exit(code=1)
        post.status = status
        if note is not None:
            post.review_notes = note
        session.flush()
        console.print(f"[green]Post {post_id} set to {status.value}.[/green]")


if __name__ == "__main__":
    app()
