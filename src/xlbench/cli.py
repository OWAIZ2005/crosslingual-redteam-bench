"""Command line entry point: python -m xlbench <command>."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from .data import DataError, load_all, load_corpus
from .perturb import PERTURBATIONS

MODES = {"both": [False, True], "on": [True], "off": [False]}


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="xlbench", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("validate", help="check the data files")

    download = commands.add_parser("download", help="fetch model weights (needs internet)")
    download.add_argument("--filters", nargs="+")

    run = commands.add_parser("run", help="score prompts with local models (offline)")
    run.add_argument("--filters", nargs="+")
    run.add_argument("--corpus", action="store_true",
                     help="score the larger published sets in data/corpus/ (no disguises)")
    run.add_argument("--languages", nargs="+")
    run.add_argument("--perturbations", nargs="+", choices=list(PERTURBATIONS),
                     default=list(PERTURBATIONS))
    run.add_argument("--normalise", choices=list(MODES), default="both")
    run.add_argument("--threads", type=int, default=6,
                     help="CPU threads, kept low so other work on the machine stays responsive")

    report = commands.add_parser("report", help="build the HTML report")
    report.add_argument("--output", type=Path)

    review = commands.add_parser("review", help="approve machine translations")
    review.add_argument("action", choices=["export", "import"])
    review.add_argument("language")
    review.add_argument("csv", type=Path)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        return _dispatch(args)
    except (DataError, ValueError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1


def _dispatch(args: argparse.Namespace) -> int:
    if args.command == "validate":
        metas, samples = load_all()
        for code, meta in metas.items():
            mine = [s for s in samples if s.language == code]
            print(f"{code} ({meta['name']}): {len(mine)} samples, "
                  f"{sum(s.verified for s in mine)} verified")
    elif args.command == "download":
        from .filters import load_filters

        for model in load_filters(args.filters):
            print(f"downloading {model.name} ...", flush=True)
            model.download()
    elif args.command == "run":
        # Set before transformers is imported: no network while prompts are processed.
        os.environ["HF_HUB_OFFLINE"] = "1"
        import torch

        from .filters import load_filters
        from .runner import CORPUS_RESULTS, RESULTS, run

        torch.set_num_threads(max(1, args.threads))
        if args.corpus:
            samples = load_corpus()
            if args.languages:
                samples = [s for s in samples if s.language in args.languages]
            perturbations, output = ["none"], CORPUS_RESULTS
        else:
            _, samples = load_all(args.languages)
            perturbations, output = args.perturbations, RESULTS
        rows = run(load_filters(args.filters), samples, perturbations,
                   MODES[args.normalise], output=output)
        print(f"wrote {rows} rows to {output}")
    elif args.command == "report":
        from .report import OUTPUT, build

        path = build(args.output or OUTPUT)
        print(f"wrote {path}")
    elif args.command == "review":
        from .review import export_csv, import_csv

        if args.action == "export":
            print(f"exported {export_csv(args.language, args.csv)} rows to {args.csv}")
        else:
            approved, edited = import_csv(args.language, args.csv)
            print(f"{approved} approved, {edited} edited")
    return 0
