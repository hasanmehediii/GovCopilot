"""Spreadsheet-safe CSV cells and reversible machine identity fields."""


def csv_cell(value: str) -> str:
    # CSV quoting alone does not prevent spreadsheet formula execution.
    if value.startswith(("=", "+", "-", "@", "\t", "\r", "\n")) or value.lstrip().startswith(
        ("=", "+", "-", "@")
    ):
        return "'" + value
    return value


def decode_identity(row: dict) -> dict:
    row = dict(row)
    # A hyphen is legal in a source ID or PDF filename. Decode only identity
    # fields; other columns retain their safe spreadsheet representation.
    for key in ("source_id", "local_filename"):
        value = row.get(key) or ""
        if value.startswith("'") and csv_cell(value[1:]) == value:
            row[key] = value[1:]
    return row
