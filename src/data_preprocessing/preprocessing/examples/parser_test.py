"""
Quick parser test utility.

Examples:
  python src/data_preprocessing/preprocessing/examples/parser_test.py --line "Jun  9 06:06:20 combo kernel: test"
  echo "2015-07-29 17:41:41,536 - INFO  [main] - hello" | python src/data_preprocessing/preprocessing/examples/parser_test.py --stdin
"""

import argparse
import json
import sys

from preprocessing.parsers import parse_log_line


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Parse a single log line into a unified format.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--line",
        help="Log line to parse (use --stdin to read from stdin).",
    )
    parser.add_argument(
        "--stdin",
        action="store_true",
        help="Read a single log line from stdin.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.stdin:
        line = sys.stdin.readline().rstrip("\n\r")
    else:
        line = (args.line or "").strip()

    if not line:
        print("Error: no log line provided. Use --line or --stdin.", file=sys.stderr)
        sys.exit(2)

    parsed = parse_log_line(line)
    print(json.dumps(parsed.to_dict(), ensure_ascii=True))


if __name__ == "__main__":
    main()

