"""Command-line interface for smart-fdir."""
from __future__ import annotations

import json
from pathlib import Path

import click

from .core import find_duplicates, fuzzy_search, search


@click.group()
def main() -> None:
    """Search local files and find duplicates."""


@main.command("find")
@click.argument("root", type=click.Path(exists=True, file_okay=False, path_type=Path))
@click.option("--name", "name_glob", default=None, help="Glob pattern for file/dir name.")
@click.option("--query", default=None, help="Fuzzy filename query (supports Chinese).")
@click.option("--suffix", default=None, help="File suffix, for example .py.")
@click.option("--min-size", type=click.IntRange(min=0), default=None, help="Minimum bytes.")
@click.option("--max-size", type=click.IntRange(min=0), default=None, help="Maximum bytes.")
@click.option("--include-dirs", is_flag=True, help="Include directories in results.")
@click.option("--min-score", type=float, default=55.0, show_default=True, help="Fuzzy score cutoff.")
@click.option("--limit", type=click.IntRange(min=1), default=None, help="Maximum fuzzy results.")
@click.option("--json", "as_json", is_flag=True, help="Print machine-readable JSON.")
def find_command(
    root: Path,
    name_glob: str | None,
    query: str | None,
    suffix: str | None,
    min_size: int | None,
    max_size: int | None,
    include_dirs: bool,
    min_score: float,
    limit: int | None,
    as_json: bool,
) -> None:
    """Search files under ROOT by glob, suffix, size or fuzzy query."""
    if name_glob and query:
        raise click.UsageError("--name and --query are mutually exclusive")
    if query:
        hits = fuzzy_search(
            root,
            query,
            suffix=suffix,
            min_size=min_size,
            max_size=max_size,
            min_score=min_score,
            limit=limit,
            include_dirs=include_dirs,
        )
        if as_json:
            payload = [
                {"path": hit.path.relative_to(root).as_posix(), "score": hit.score}
                for hit in hits
            ]
            click.echo(json.dumps(payload, ensure_ascii=False, indent=2))
        elif hits:
            for hit in hits:
                click.echo(f"{hit.score:6.2f}\t{hit.path.relative_to(root).as_posix()}")
        else:
            click.echo("No matches.")
        return

    matches = search(
        root,
        name_glob=name_glob,
        suffix=suffix,
        min_size=min_size,
        max_size=max_size,
        include_dirs=include_dirs,
    )
    if as_json:
        click.echo(
            json.dumps([path.relative_to(root).as_posix() for path in matches], ensure_ascii=False, indent=2)
        )
    elif matches:
        for path in matches:
            click.echo(path.relative_to(root).as_posix())
    else:
        click.echo("No matches.")


@main.command("duplicates")
@click.argument("root", type=click.Path(exists=True, file_okay=False, path_type=Path))
@click.option("--min-size", type=click.IntRange(min=0), default=1, show_default=True)
@click.option("--include-empty", is_flag=True, help="Include zero-byte files.")
@click.option("--json", "as_json", is_flag=True, help="Print machine-readable JSON.")
def duplicates_command(root: Path, min_size: int, include_empty: bool, as_json: bool) -> None:
    """Find byte-identical files recursively under ROOT."""
    groups = find_duplicates(root, min_size=min_size, include_empty=include_empty)
    if as_json:
        payload = [
            {
                "size": group.size,
                "sha256": group.sha256,
                "wasted_bytes": group.wasted_bytes,
                "paths": [path.relative_to(root).as_posix() for path in group.paths],
            }
            for group in groups
        ]
        click.echo(json.dumps(payload, ensure_ascii=False, indent=2))
        return
    if not groups:
        click.echo("No duplicate files found.")
        return
    duplicate_files = sum(len(group.paths) for group in groups)
    reclaimable = sum(group.wasted_bytes for group in groups)
    click.echo(
        f"Duplicate groups: {len(groups)} | files: {duplicate_files} | "
        f"reclaimable bytes: {reclaimable}"
    )
    for index, group in enumerate(groups, start=1):
        click.echo(
            f"[{index}] {group.size} bytes | wasted={group.wasted_bytes} | "
            f"sha256={group.sha256[:12]}..."
        )
        for path in group.paths:
            click.echo(f"    {path.relative_to(root).as_posix()}")


if __name__ == "__main__":  # pragma: no cover
    main()
