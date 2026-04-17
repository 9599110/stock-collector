"""Stock Collector CLI (Typer).

This module exists to satisfy the console-script entrypoint configured in
`pyproject.toml`:

    stock-collector = "stock_collector.cli:app"
"""

from __future__ import annotations

from typing import Any, Optional

try:
    import typer
except ModuleNotFoundError as e:  # pragma: no cover
    raise ModuleNotFoundError(
        "Missing optional runtime dependency 'typer'. "
        "Install project dependencies first, e.g. `pip install -e .`."
    ) from e

from stock_collector.providers import get_provider, list_providers
from stock_collector.services.kline_collection_service import run_kline_collection

app = typer.Typer(add_completion=False, help="Stock Collector command line interface.")


@app.command("providers")
def providers() -> None:
    """List available providers."""
    for name in list_providers():
        typer.echo(name)


@app.command("run-provider")
def run_provider(
    provider: str = typer.Option(..., "--provider", "-p", help="Provider name."),
) -> None:
    """Run a provider's built-in tasks (debug/diagnostic)."""
    p = get_provider(provider)
    results = p.collect_all()
    success = sum(1 for r in results if r.get("success"))
    failed = len(results) - success
    typer.echo(f"provider={provider} total={len(results)} success={success} failed={failed}")


@app.command(
    "kline-collect",
    context_settings={"allow_extra_args": True, "ignore_unknown_options": True},
)
def kline_collect(ctx: typer.Context) -> None:
    """Collect daily kline data (passes args through to service)."""
    run_kline_collection(argv=list(ctx.args))


def main(argv: Optional[list[str]] = None) -> Any:
    """CLI entrypoint for `python -m stock_collector.cli`."""
    return app(standalone_mode=True, prog_name="stock-collector", args=argv)

