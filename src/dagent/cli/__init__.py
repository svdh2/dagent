"""Dagent CLI entry point."""

import click

from dagent import __version__


@click.group(invoke_without_command=True)
@click.version_option(version=__version__, prog_name="dagent")
@click.pass_context
def main(ctx: click.Context) -> None:
    """Dagent: deterministic AI agent framework."""
    if ctx.invoked_subcommand is None:
        click.echo(ctx.get_help())
