"""Compare selected live metadata with an existing local SQL backup; never restore it.

Run: python -m validation.backup_comparison --backup /path/to/existing.sql
"""

import argparse
import json
import re
from .http_client import write_report
from .supabase_validation import FIELDS, read_table


def unescape_copy(value):
    if value == r"\N":
        return None
    replacements = {
        "b": "\b",
        "f": "\f",
        "n": "\n",
        "r": "\r",
        "t": "\t",
        "v": "\v",
        "\\": "\\",
    }

    def replace(match):
        text = match.group(1)
        if text[0] in "01234567":
            return chr(int(text, 8))
        if text.startswith("x") and len(text) > 1:
            return chr(int(text[1:], 16))
        return replacements.get(text, text)

    return re.sub(r"\\([0-7]{1,3}|x[0-9a-fA-F]{1,2}|.)", replace, value)


def read_backup(stream):
    result = {name: [] for name in FIELDS}
    current = None
    for line in stream:
        match = re.match(r'COPY public\."([^"]+)" \((.+)\) FROM stdin;', line)
        if match:
            current = match[1]
            columns = [column.strip().strip('"') for column in match[2].split(",")]
        elif line.rstrip("\r\n") == r"\.":
            current = None
        elif current in result:
            result[current].append(
                dict(zip(columns, map(unescape_copy, line.rstrip("\r\n").split("\t"))))
            )
    return result


def canonical(rows, columns):
    return sorted(
        json.dumps(
            {column: row[column] for column in columns},
            sort_keys=True,
            ensure_ascii=False,
        )
        for row in rows
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--backup", required=True, help="Existing local backup; opened read-only"
    )
    parser.add_argument(
        "--output", default="artifacts/validation/backup-comparison.json"
    )
    args = parser.parse_args()
    with open(args.backup, encoding="utf-8") as stream:
        tables = read_backup(stream)
    report = {}
    # Compare stable identifiers/associations, not timestamps or boolean encodings.
    for name, fields in FIELDS.items():
        columns = [
            column for column in fields.split(",") if column not in ("precomputed",)
        ]
        live = read_table(name, ",".join(columns))
        report[name] = {
            "live_rows": len(live),
            "matches_backup": canonical(live, columns)
            == canonical(tables[name], columns),
        }
    write_report(report, args.output)
    if not all(item["matches_backup"] for item in report.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
