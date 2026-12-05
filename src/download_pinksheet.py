"""
Download the World Bank "Pink Sheet" and compute the Brent-Dubai price spread (SPEC.md Phase 4d).

Why we need it
--------------
In Phase 4d an importer may switch to a crude supplier it did not buy from at
baseline. Switching is not free: a refinery is set up for certain crude
grades, and a new supplier means a different grade. We price that with a
switching premium delta per tonne: the 2024 average gap between the price of
Brent (a light, sweet crude) and Dubai (a medium, sour crude), the two main
benchmarks. Human decision at the Checkpoint 4c review.

    delta [USD/t] = average over the 12 months of 2024 of |Brent - Dubai| [USD/bbl]
                    x barrels per tonne (config pipelines.barrels_per_tonne)

What this script does
---------------------
1. Downloads CMO-Historical-Data-Monthly.xlsx into data/raw/worldbank/
   (skipped if the file is already there: SPEC rule 6).
2. Reads the sheet "Monthly Prices" with Python's standard library (an .xlsx
   file is a zip of XML files; we did not add a new package for this).
3. Writes data/processed/crude_spread_2024.csv (one row per month) and prints
   delta. The value is copied into config.yaml (switching.delta_usd_per_t) with
   this file as the source; tests/test_model.py checks that the two agree.

If the server refuses the download (for example HTTP 403), the script stops.
We do NOT try to get around a refusal (human rule); the value would then be
recorded as "search summary only".

Run from the project folder:   python -I src/download_pinksheet.py
"""

import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import pandas as pd
import requests
import yaml

PROJECT_ROOT = Path(__file__).resolve().parent.parent

# XML namespaces used inside an .xlsx file
MAIN = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
RELS = "{http://schemas.openxmlformats.org/package/2006/relationships}"
DOC_RELS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"


def load_config() -> dict:
    """Read all project parameters from config.yaml."""
    with open(PROJECT_ROOT / "config.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


# ---------------------------------------------------------------------------
# Downloading (cached)
# ---------------------------------------------------------------------------
def get_file(url: str, target: Path, http: dict) -> Path:
    """Download url to target unless target already exists. Stop on any refusal."""
    if target.exists():
        print(f"Using cached {target.relative_to(PROJECT_ROOT)}")
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    response = requests.get(url, headers={"User-Agent": http["user_agent"]},
                            timeout=http["timeout_seconds"])
    if response.status_code != 200:
        raise RuntimeError(f"Download refused: HTTP {response.status_code} for {url}. "
                           "Do not work around it; record delta as 'search summary only'.")
    if not response.content.startswith(b"PK"):
        raise RuntimeError(f"{url} did not return an .xlsx (zip) file")
    target.write_bytes(response.content)
    print(f"Downloaded {target.relative_to(PROJECT_ROOT)} ({len(response.content):,} bytes)")
    return target


# ---------------------------------------------------------------------------
# Reading one sheet of an .xlsx file with the standard library
# ---------------------------------------------------------------------------
def column_letters(cell_ref: str) -> str:
    """'AB12' -> 'AB'."""
    return re.match(r"[A-Z]+", cell_ref).group(0)


def row_number(cell_ref: str) -> int:
    """'AB12' -> 12."""
    return int(re.search(r"\d+", cell_ref).group(0))


def shared_strings(z: zipfile.ZipFile) -> list:
    """All texts of the workbook. A cell with t="s" stores an index into this list."""
    if "xl/sharedStrings.xml" not in z.namelist():
        return []
    root = ET.fromstring(z.read("xl/sharedStrings.xml"))
    return ["".join(t.text or "" for t in item.iter(MAIN + "t")) for item in root.findall(MAIN + "si")]


def sheet_path(z: zipfile.ZipFile, sheet_name: str) -> str:
    """Where the XML of the sheet called sheet_name is stored inside the zip."""
    workbook = ET.fromstring(z.read("xl/workbook.xml"))
    links = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    targets = {link.get("Id"): link.get("Target") for link in links.findall(RELS + "Relationship")}
    for sheet in workbook.iter(MAIN + "sheet"):
        if sheet.get("name") == sheet_name:
            target = targets[sheet.get(DOC_RELS + "id")]
            return target.lstrip("/") if target.startswith("/xl/") else "xl/" + target
    raise KeyError(f"No sheet called {sheet_name!r}")


def read_sheet(path: Path, sheet_name: str) -> dict:
    """Return {row number: {column letters: text}} for every non-empty cell of the sheet."""
    with zipfile.ZipFile(path) as z:
        texts = shared_strings(z)
        root = ET.fromstring(z.read(sheet_path(z, sheet_name)))
    rows = {}
    for cell in root.iter(MAIN + "c"):
        kind = cell.get("t")
        if kind == "inlineStr":
            value = "".join(t.text or "" for t in cell.iter(MAIN + "t"))
        else:
            v = cell.find(MAIN + "v")
            if v is None or v.text is None:
                continue
            value = texts[int(v.text)] if kind == "s" else v.text
        ref = cell.get("r")
        rows.setdefault(row_number(ref), {})[column_letters(ref)] = value.strip()
    return rows


# ---------------------------------------------------------------------------
# The spread
# ---------------------------------------------------------------------------
def column_of(rows: dict, name: str) -> str:
    """The column whose header says `name` (e.g. "Crude oil, Brent"); its unit (next row) must be $/bbl."""
    for number, cells in rows.items():
        for column, value in cells.items():
            if value == name:
                unit = rows.get(number + 1, {}).get(column, "")
                if unit != "($/bbl)":
                    raise RuntimeError(f"{name!r}: expected unit ($/bbl), found {unit!r}")
                return column
    raise KeyError(f"Series {name!r} not found in the sheet")


def monthly_spread(rows: dict, brent: str, dubai: str, year: int) -> pd.DataFrame:
    """One row per month of `year`: Brent, Dubai (USD/bbl), Brent - Dubai and |Brent - Dubai|."""
    b, d = column_of(rows, brent), column_of(rows, dubai)
    out = []
    for cells in rows.values():
        month = cells.get("A", "")
        if re.fullmatch(rf"{year}M\d\d", month):
            out.append({"month": month, "brent_usd_bbl": float(cells[b]), "dubai_usd_bbl": float(cells[d])})
    table = pd.DataFrame(out).sort_values("month").reset_index(drop=True)
    if len(table) != 12:
        raise RuntimeError(f"Expected 12 months of {year}, found {len(table)}")
    table["brent_minus_dubai"] = table["brent_usd_bbl"] - table["dubai_usd_bbl"]
    table["abs_spread"] = table["brent_minus_dubai"].abs()
    return table


def main() -> None:
    config = load_config()
    switching = config["switching"]
    raw = PROJECT_ROOT / config["paths"]["raw_dir"] / "worldbank" / switching["pink_sheet_file"]
    path = get_file(switching["pink_sheet_url"], raw, config["http"])
    rows = read_sheet(path, switching["pink_sheet_sheet"])
    table = monthly_spread(rows, switching["brent_series"], switching["dubai_series"], switching["spread_year"])

    barrels = config["pipelines"]["barrels_per_tonne"]
    mean_abs = table["abs_spread"].mean()
    abs_mean = abs(table["brent_minus_dubai"].mean())
    table["delta_usd_per_t"] = table["abs_spread"] * barrels
    out = PROJECT_ROOT / config["paths"]["processed_dir"] / f"crude_spread_{switching['spread_year']}.csv"
    table.round(4).to_csv(out, index=False)

    print(table.round(2).to_string(index=False))
    print(f"\nAverage of monthly |Brent - Dubai| in {switching['spread_year']}: {mean_abs:.3f} USD/bbl"
          f"  -> delta = {mean_abs * barrels:.2f} USD/t  (x {barrels} bbl/t)")
    print(f"|Average Brent - average Dubai| (for comparison): {abs_mean:.3f} USD/bbl"
          f"  -> {abs_mean * barrels:.2f} USD/t")
    print(f"Wrote {out.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()
