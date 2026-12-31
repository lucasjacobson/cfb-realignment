"""Extract total research spending from NSF's HERD tables -> data/raw/research_spending.csv, data/raw/fcs_research_spending.csv

Usage: python import_research.py <Table 13 .xlsx, or the zip of all tables>
Get it from https://ncses.nsf.gov/surveys/higher-education-research-development (Data Tables, Excel).
"""
import io
import re
import sys
import zipfile

import openpyxl

from common import DATA, RAW, read_csv, write_csv

if len(sys.argv) != 2:
    sys.exit(__doc__)
source = sys.argv[1]
if source.endswith(".zip"):
    with zipfile.ZipFile(source) as z:
        source = io.BytesIO(z.read(next(n for n in z.namelist() if n.endswith("tab013.xlsx"))))
sheet = openpyxl.load_workbook(source, read_only=True, data_only=True).worksheets[0]

years, spending = None, {}
for row in sheet.iter_rows(values_only=True):
    if years is None:
        if row[0] == "Institution":
            years = [(i, int(v)) for i, v in enumerate(row) if isinstance(v, (int, float)) and 2000 < v < 2100]
    elif row[0] and isinstance(row[1], (int, float)):
        spending[str(row[0]).strip()] = {y: row[i] for i, y in years if isinstance(row[i], (int, float))}

for prefix in ("", "fcs_"):
    rows = []
    for s in read_csv(DATA / f"{prefix}schools.csv"):
        name = s["nsf_institution"]
        # NSF appends footnote letters to some names ("U. Marylandb")
        match = next((n for n in spending if name and re.fullmatch(re.escape(name) + "[a-z]?", n)), None)
        if not match:
            print(f"No research data for {s['school']}")
            continue
        rows += [[s["school"], y, int(v)] for y, v in spending[match].items()]
    write_csv(RAW / f"{prefix}research_spending.csv", ["school", "fiscal_year", "spending_thousands"], rows)
