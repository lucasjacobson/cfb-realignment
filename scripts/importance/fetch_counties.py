"""Download 2020 county populations and centres from the Census Bureau -> data/raw/counties.csv"""
import csv

from common import RAW, fetch, write_csv

text = fetch("https://www2.census.gov/geo/docs/reference/cenpop2020/county/CenPop2020_Mean_CO.txt").lstrip("\ufeff")
rows = [r for r in csv.DictReader(text.splitlines()) if r["STNAME"] != "Puerto Rico"]
write_csv(
    RAW / "counties.csv", ["state", "county", "population", "lat", "lon"],
    [[r["STNAME"], r["COUNAME"], int(r["POPULATION"]), float(r["LATITUDE"]), float(r["LONGITUDE"])] for r in rows],
)
