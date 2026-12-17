"""Command line. Quality is the default. Fast is --mode fast.

The browser page is still the plan for v0.1. This command is the prototype
that proves one local file can become a text file.
"""

from __future__ import annotations

import argparse
import sys
import traceback
from pathlib import Path

from transcriber_pro import __version__
from transcriber_pro.capability import format_machine_report, read_machine_facts
from transcriber_pro.errors import TranscriberError, public_error
from transcriber_pro.pipeline import transcribe_file
from transcriber_pro.settings import DEFAULT_MODE, MODES
from transcriber_pro.transcript import rename_mapping, rename_transcript_file


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="transcriber-pro",
        description=(
            "Turn one local recording into a text transcript on this computer. "
            "Nothing is uploaded."
        ),
    )
    parser.add_argument("--version", action="version", version=f"transcriber-pro {__version__}")
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Show the full error detail if something goes wrong.",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--verbose",
        action="store_true",
        help="Show the full error detail if something goes wrong.",
    )

    transcribe = commands.add_parser(
        "transcribe",
        parents=[common],
        help="Transcribe one audio or video file to a .txt file.",
    )
    transcribe.add_argument("file", help="Path to a local audio or video file.")
    transcribe.add_argument(
        "--mode",
        choices=tuple(MODES),
        default=DEFAULT_MODE,
        help="quality (default, large-v3-turbo) or fast (small.en, English).",
    )
    transcribe.add_argument(
        "--out",
        help=(
            "Where to write the text. A folder uses the recording name inside it. "
            "Omit this to write the .txt next to the recording."
        ),
    )
    transcribe.add_argument(
        "--language",
        default="en",
        help="Language code. Default: en. Fast is English only.",
    )
    speakers = transcribe.add_mutually_exclusive_group()
    speakers.add_argument(
        "--speakers",
        action="store_true",
        help="Require speaker labels. Stops if no Hugging Face token is set.",
    )
    speakers.add_argument(
        "--no-speakers",
        action="store_true",
        help="Transcribe words only, even if a token is set.",
    )
    transcribe.add_argument(
        "--offline",
        action="store_true",
        help="Do not use the network. Models must already be on this computer.",
    )
    transcribe.add_argument(
        "--force",
        action="store_true",
        help="Run even if the capability check says this mode will not fit.",
    )

    rename = commands.add_parser(
        "rename",
        parents=[common],
        help="Rename Speaker 1, Speaker 2, and so on in a saved transcript.",
    )
    rename.add_argument("transcript", help="Path to a transcript .txt file.")
    rename.add_argument(
        "--name",
        action="append",
        required=True,
        metavar="OLD=NEW",
        help=(
            'Replace one label. Example: --name "Speaker 1=Alex". '
            "Repeat this for each speaker. Read the text file first so you know who is who."
        ),
    )
    rename.add_argument(
        "--out",
        help=(
            "Where to write the renamed text. A folder uses the same file name inside it. "
            "Omit this to update the transcript in place."
        ),
    )

    commands.add_parser(
        "capability",
        parents=[common],
        help="Show what this computer can run, with a rough time for a 5-minute recording.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "capability":
            print(format_machine_report(read_machine_facts()), end="")
            return 0
        if args.command == "transcribe":
            choice: bool | None = None
            if args.speakers:
                choice = True
            elif args.no_speakers:
                choice = False
            transcribe_file(
                args.file,
                mode=args.mode,
                output=args.out,
                language=args.language,
                speakers=choice,
                offline=args.offline,
                force=args.force,
            )
            return 0
        if args.command == "rename":
            mapping = rename_mapping(args.name)
            destination = rename_transcript_file(
                args.transcript,
                mapping,
                None if args.out is None else Path(args.out),
            )
            changed = False
            for old, new in mapping.items():
                if old != new:
                    print(f"Renamed {old} to {new}.")
                    changed = True
            if not changed:
                print("No labels changed.")
            print(f"Saved {destination}")
            return 0
    except TranscriberError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("Stopped.", file=sys.stderr)
        return 130
    except Exception as exc:
        if args.verbose:
            traceback.print_exc()
        else:
            print(f"Something went wrong: {public_error(exc)}", file=sys.stderr)
            print("Run again with --verbose to see the full detail.", file=sys.stderr)
        return 1
    print(f"Unknown command: {args.command}", file=sys.stderr)
    return 2
