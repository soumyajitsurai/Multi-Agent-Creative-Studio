import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

from director.loop import run


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="director",
        description="Read a JSON brief and run the director loop until it has an outcome.",
    )
    parser.add_argument(
        "--skip-images",
        action="store_true",
        help="Skip the designer.",
    )
    parser.add_argument(
        "brief",
        nargs="?",
        help="Path to a JSON brief. Reads stdin when omitted.",
    )
    args = parser.parse_args(argv)
    raw = sys.stdin.read() if args.brief is None else Path(args.brief).read_text()
    brief = json.loads(raw)
    started = time.perf_counter()
    state = asyncio.run(
        run(
            {
                "run_id": brief.get("run_id", "run-1"),
                "brief": brief,
                "skip_images": args.skip_images,
            }
        )
    )
    total = time.perf_counter() - started
    for item in state["steps"]:
        print(f"{item['round']} {item['agent']} {item['verdict']} {item['seconds']:.3f}")
    print(f"{state['outcome']} {state['round']} {total:.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
