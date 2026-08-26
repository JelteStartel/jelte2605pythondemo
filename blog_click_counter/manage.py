"""Command-line beheer voor de click counter (alternatief voor het webformulier).

Voorbeelden:
    python -m blog_click_counter.manage add mijn-post "Mijn post" https://mijnblog.nl/mijn-post
    python -m blog_click_counter.manage list
    python -m blog_click_counter.manage remove mijn-post
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from blog_click_counter.store import ClickStore, DEFAULT_DB_PATH


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Beheer blogposts en bekijk clicks voor de click counter."
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=DEFAULT_DB_PATH,
        help=f"Pad naar de SQLite database (standaard: {DEFAULT_DB_PATH}).",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    add_parser = subparsers.add_parser("add", help="Registreer een nieuwe blogpost.")
    add_parser.add_argument("slug", help="Korte unieke code voor de tracking-link, bv. 'mijn-post'.")
    add_parser.add_argument("title", help="Titel van de blogpost.")
    add_parser.add_argument("url", help="De echte URL van de blogpost.")

    remove_parser = subparsers.add_parser("remove", help="Verwijder een blogpost.")
    remove_parser.add_argument("slug")

    subparsers.add_parser("list", help="Toon alle blogposts met hun huidige clicks.")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    store = ClickStore(args.db)

    if args.command == "add":
        store.add_post(args.slug, args.title, args.url)
        print(f"Geregistreerd: /go/{args.slug} -> {args.url}")
    elif args.command == "remove":
        removed = store.remove_post(args.slug)
        print("Verwijderd." if removed else f"Geen post gevonden met slug '{args.slug}'.")
    elif args.command == "list":
        posts = store.list_posts()
        if not posts:
            print("Nog geen blogposts geregistreerd.")
        else:
            for post in posts:
                print(f"{post.slug:24s} {post.clicks:6d} clicks  {post.title}  ({post.url})")

    return 0


if __name__ == "__main__":
    sys.exit(main())
