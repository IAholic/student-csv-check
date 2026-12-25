"""命令行入口：python3 -m rowcheck data/scores.csv rules/scores.rules"""

import argparse
import sys
from pathlib import Path

from .check import check_csv, format_report, load_rules


def main(argv=None):
    parser = argparse.ArgumentParser(description="按规则文件逐行检查 CSV，列出每一行哪里不合格")
    parser.add_argument("csv", help="要检查的 CSV 文件")
    parser.add_argument("rules", help="规则文件")
    parser.add_argument("--out", default=None, help="同时把报告写到这个文本文件")
    args = parser.parse_args(argv)
    try:
        rules = load_rules(args.rules)
        results, notes = check_csv(args.csv, rules)
    except (OSError, ValueError) as err:
        print(f"出错: {err}", file=sys.stderr)
        return 2
    text = format_report(args.csv, args.rules, rules, results, notes)
    print(text)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    return 1 if any(r.errors for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
