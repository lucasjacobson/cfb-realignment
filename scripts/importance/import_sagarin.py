"""Extract season ratings from a Sagarin workbook -> data/raw/sagarin.csv

Usage: python import_sagarin.py <workbook.xlsx>
Expects a sheet named AllData with Year, Rank, Logo, Team, Div, Conf, Rating as its first columns.
Starts in 1998, the first BCS season.
"""
import sys

import openpyxl

from common import RAW, write_csv

if len(sys.argv) != 2:
    sys.exit(__doc__)
sheet = openpyxl.load_workbook(sys.argv[1], read_only=True, data_only=True)["AllData"]
rows = [
    [int(r[0]), r[3], r[6]]
    for r in sheet.iter_rows(min_row=2, max_col=7, values_only=True)
    if isinstance(r[0], (int, float)) and r[0] >= 1998 and r[3] and isinstance(r[6], (int, float))
]
write_csv(RAW / "sagarin.csv", ["season", "team", "rating"], sorted(rows, key=lambda r: (r[0], -r[2])))
