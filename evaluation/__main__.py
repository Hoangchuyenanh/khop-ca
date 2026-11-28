"""Compare exact-code, RapidFuzz and E5-assisted reconciliation."""

import argparse
import json
import os
import sys

from evaluation import METHODS, SPLITS, evaluate, render_markdown
from khopca.matching import E5Encoder, Matcher, ModelUnavailableError


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=(*SPLITS, "all"), default="evaluation")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    parser.add_argument("--methods", choices=METHODS, nargs="+", default=METHODS)
    parser.add_argument("--model-path", default=os.getenv("KHOPCA_MODEL_PATH"))
    args = parser.parse_args()
    splits = SPLITS if args.split == "all" else (args.split,)

    try:
        encoder = E5Encoder(args.model_path) if "hybrid" in args.methods and args.model_path else None
        matcher = Matcher(encoder)
        reports = [evaluate(split, matcher, args.methods) for split in splits]
    except ModelUnavailableError as error:
        parser.exit(1, f"E5: {error}\n")

    sys.stdout.reconfigure(encoding="utf-8")
    if args.format == "json":
        print(json.dumps({"reports": reports}, ensure_ascii=False, indent=2))
    else:
        print(render_markdown(reports))


if __name__ == "__main__":
    main()
