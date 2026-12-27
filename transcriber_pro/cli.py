"""Command line. Fast (small.en) is the default. Quality is --mode quality.

The browser page is still the plan for v0.1. This command is the prototype
that proves one local file can become a text file. Transcription is English.
"""

from __future__ import annotations

import argparse
import sys
import traceback
from pathlib import Path

from transcriber_pro import __version__
from transcriber_pro.capability import format_machine_report, read_machine_facts
from transcriber_pro.errors import TranscriberError, public_error
from transcriber_pro.hardware import DEVICE_CHOICES, PRECISION_CHOICES
from transcriber_pro.pipeline import transcribe_file
from transcriber_pro.settings import DEFAULT_MODE, MODES
from transcriber_pro.terms import (
    add_correction,
    ensure_terms_file,
    format_terms_list,
    remove_term,
    resolve_terms_path,
)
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
        help="fast (default, small.en, English) or quality (optional, large-v3-turbo).",
    )
    transcribe.add_argument(
        "--out",
        help=(
            "Where to write the text. A folder uses the recording name inside it. "
            "Omit this to write the .txt next to the recording."
        ),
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
    transcribe.add_argument(
        "--device",
        choices=DEVICE_CHOICES,
        default=None,
        help=(
            "auto (default), gpu, or cpu. auto uses an NVIDIA GPU when "
            "CTranslate2 can see CUDA. A config.txt line device = cpu is used "
            "when this flag is omitted. The flag wins over the file."
        ),
    )
    transcribe.add_argument(
        "--precision",
        choices=PRECISION_CHOICES,
        default=None,
        help=(
            "auto (default), float16, int8, or float32. auto is float32 on the "
            "GPU and int8 on the CPU. float16 on the GPU is faster and can be "
            "asked for explicitly. float32 is full precision on the CPU. "
            "A config.txt line precision = float16 is used when this flag is "
            "omitted. The flag wins over the file."
        ),
    )
    _terms_file_argument(transcribe)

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

    terms = commands.add_parser(
        "terms",
        parents=[common],
        help="Keep find-and-replace corrections for names the transcriber usually gets wrong.",
        description=(
            "The list is a text file in your user folder. Each line is a correction: "
            "the wrong spelling, then the right one. You can edit it in Notepad. "
            "Updating the app does not change that file."
        ),
    )
    term_commands = terms.add_subparsers(dest="terms_command", required=True)

    path_command = term_commands.add_parser(
        "path",
        parents=[common],
        help="Show the terms file path. Creates the file if it is missing.",
    )
    _terms_file_argument(path_command)

    list_command = term_commands.add_parser(
        "list",
        parents=[common],
        help="Show the corrections that will be applied after a run.",
    )
    _terms_file_argument(list_command)

    add = term_commands.add_parser(
        "add",
        parents=[common],
        help="Add a wrong spelling and the right one.",
    )
    add.add_argument(
        "words",
        nargs="+",
        metavar="WORD",
        help=(
            "Two words fix a mishearing: the wrong spelling, then the right one. "
            "Put a phrase in quotes."
        ),
    )
    _terms_file_argument(add)

    remove = term_commands.add_parser(
        "remove",
        parents=[common],
        help="Remove a correction by the misheard spelling.",
    )
    remove.add_argument(
        "words",
        nargs="+",
        metavar="WORD",
        help="The misheard spelling. A phrase can be several words.",
    )
    _terms_file_argument(remove)
    return parser


def _terms_file_argument(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--terms-file",
        help=(
            "Use this terms file instead of the one in your user folder. "
            "A trial can set this so the real list is left alone."
        ),
    )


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
                speakers=choice,
                offline=args.offline,
                force=args.force,
                terms_file=args.terms_file,
                device=args.device,
                precision=args.precision,
            )
            return 0
        if args.command == "terms":
            _run_terms(args)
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


def _run_terms(args: argparse.Namespace) -> None:
    path = resolve_terms_path(args.terms_file)
    if args.terms_command == "path":
        created = ensure_terms_file(path)
        print(path)
        if created:
            print("Created a new terms file. Updating the app will not change this file.")
        return
    if args.terms_command == "list":
        print(format_terms_list(path), end="")
        return
    if args.terms_command == "add":
        words = args.words
        if len(words) == 2:
            print(add_correction(path, words[0], words[1]))
            return
        raise TranscriberError(
            "Pass two words to fix a mishearing: the wrong spelling, then the right one. "
            "Put a phrase in quotes.\n"
            "transcriber-pro terms add Max ACMEX\n"
            'transcriber-pro terms add "cue are ess tee gee" QRSTG'
        )
    if args.terms_command == "remove":
        print(remove_term(path, " ".join(args.words)))
        return
    raise TranscriberError(f"Unknown terms command: {args.terms_command}")
