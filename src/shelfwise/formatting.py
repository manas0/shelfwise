from __future__ import annotations


def cents_to_dollars(cents: int) -> str:
    return f"${cents / 100:,.2f}"


def print_table(rows: list[dict], columns: list[str]) -> None:
    if not rows:
        print("No rows.")
        return
    widths = {col: max(len(col), *(len(str(row.get(col, ""))) for row in rows)) for col in columns}
    header = " | ".join(col.ljust(widths[col]) for col in columns)
    print(header)
    print("-+-".join("-" * widths[col] for col in columns))
    for row in rows:
        print(" | ".join(str(row.get(col, "")).ljust(widths[col]) for col in columns))
