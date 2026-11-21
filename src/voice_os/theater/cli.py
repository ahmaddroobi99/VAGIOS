"""``voice-os theater``: generate an episode from a Studio design version, keep it as a memory, export the player.

    voice-os theater (--design SNAPSHOT.json | --project-slug SLUG [--version COMMIT])
                     [--persona coding|general|staff] [--seed N] [--quarter Q] [--state DIR] [--out DIR]
    voice-os theater --list | --delete ID

The episode is kept in ``<state>/theater/memories/`` and the self-contained player is written to
``<state>/theater/exports/<id>.html`` (or ``--out DIR``). With ``--design``, an ``index.json`` beside the snapshot
gives the history for the lifecycle; without one the lifecycle starts from that version alone. Only the Theater's own
files are written; nothing is opened, started or sent.
"""

from __future__ import annotations

import argparse
from pathlib import Path

HELP = "Watch about an hour at a fictional company's desk, generated from a Studio design version."


def configure(parser: argparse.ArgumentParser) -> None:
    """Add the theater options to ``parser`` (the ``theater`` sub-command of voice-os, or this module's own)."""
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--design", type=Path, metavar="SNAPSHOT.json", help="A DesignSnapshot file (aios.design/1).")
    source.add_argument("--project-slug", metavar="SLUG", help="A Studio project in <state>/studio/<SLUG>/.")
    source.add_argument("--list", action="store_true", help="List the kept episodes (memories).")
    source.add_argument("--delete", metavar="ID", help="Delete one kept episode by its id (ep-…).")
    parser.add_argument("--version", default="", metavar="COMMIT", help="The version (commit or prefix); the newest "
                        "when left out. With --project-slug only.")
    parser.add_argument("--persona", choices=("coding", "general", "staff"), default="coding",
                        help="Who sits at the desk (default: coding).")
    parser.add_argument("--seed", type=int, default=1, help="The same seed gives the same episode (default 1).")
    parser.add_argument("--quarter", type=int, default=None, help="Set the episode in quarter 1..20 of the five-year "
                        "projection (default: the version's own quarter).")
    parser.add_argument("--state", type=Path, default=None, help="The state folder (default: Voice OS's state/).")
    parser.add_argument("--out", type=Path, default=None, help="Write the HTML player here instead of "
                        "<state>/theater/exports/.")


def run(args: argparse.Namespace) -> int:
    from voice_os.paths import STATE
    from voice_os.theater.design import DesignError, design_path, history, load_design, point_of
    from voice_os.theater.episode import EpisodeError, generate
    from voice_os.theater.export import write_export
    from voice_os.theater.store import Memories, StoreError

    state = args.state or STATE
    memories = Memories(state)
    try:
        if args.list:
            for entry in memories.list():
                print(f"{entry['id']}  {entry['created']}  {entry['persona']:<7}  {entry['project']} "
                      f"{entry['version']}  {entry['title']}")
            return 0
        if args.delete:
            removed = memories.delete(args.delete)
            print(f"Deleted {args.delete}." if removed else f"No memory {args.delete}.")
            return 0 if removed else 1
        if args.design is not None:
            design = load_design(args.design)
            points = history(args.design.parent, upto=design.version.commit)
            if not points:
                found = point_of(design)
                points = [found] if found else []
        elif args.project_slug:
            path = design_path(state, args.project_slug, args.version)
            design = load_design(path)
            points = history(path.parent, upto=design.version.commit)
        else:
            print("Give --design SNAPSHOT.json or --project-slug SLUG (or --list, --delete ID).")
            return 2
        episode = generate(design, points, persona=args.persona, seed=args.seed, quarter=args.quarter)
        memories.keep(episode)
        exported = write_export(episode, args.out or state / "theater" / "exports")
    except (DesignError, EpisodeError, StoreError, OSError) as error:
        print(f"theater: {error}")
        return 1
    print(f"Kept {episode['id']}: {episode['title']}")
    print(f"  {episode['persona']['title']} {episode['persona']['name']} at {episode['company']['name']}, "
          f"{episode['company']['office']['city']}; {len(episode['events'])} events over "
          f"{episode['duration'] // 60} minutes; files from {episode['source']}.")
    print(f"  Player: {exported}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="voice-os theater", description=HELP)
    configure(parser)
    return run(parser.parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
