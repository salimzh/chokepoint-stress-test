"""
Reproduce every result of the project from the raw data in data/raw/ (SPEC.md §8, Phase 6).

Run from the project folder, with the project's Python environment active:

    python run_all.py           # everything (about 35 minutes on a laptop)
    python run_all.py --quick   # without the two long sensitivity analyses (about 15 minutes)

Each step is one script of src/, run in its own Python process, in the order below. The run stops
at the first step that fails.

The download scripts read their cache in data/raw/ and download only what is not there yet:
with a complete data/raw/ nothing is downloaded. (On a fresh copy of the repository data/raw/ is
empty, because it is not in git; the download scripts then fetch the data, which needs internet.)
The World Bank Pink Sheet is read with `python -I`, as every downloaded spreadsheet should be.

What each step writes is listed in docs/data_dictionary.md.
"""

import subprocess
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent

# (phase, what it does, arguments after "python")
STEPS = [
    ("Phase 1", "IMF PortWatch: chokepoints, ports, port volumes", ["src/download_portwatch.py"]),
    ("Phase 1", "CEPII BACI trade 2024", ["src/download_baci.py"]),
    ("Phase 1", "GDP (World Bank, IMF for Taiwan)", ["src/download_gdp.py"]),
    ("Phase 2", "country -> region mapping", ["src/regions.py"]),
    ("Phase 2", "candidate sea routes and the route map", ["src/routes.py"]),
    ("Phase 3", "CEPII Gravity land borders", ["src/download_gravity.py"]),
    ("Phase 3", "region-pair demand", ["src/demand.py"]),
    ("Phase 3", "bypass pipeline routes (for inspection)", ["src/pipelines.py"]),
    ("Phase 4c", "Central Asian gateway routes (for inspection)", ["src/gateways.py"]),
    ("Phase 3", "baseline LP, calibration (s, f) and fit", ["src/model.py"]),
    ("Phase 4", "validations, closures, value curves, incidence", ["src/scenarios.py"]),
    ("Phase 4", "sensitivity analysis (long)", ["src/sensitivity.py"]),
    ("Phase 4c", "Central Asia scenarios and sensitivity", ["src/central_asia.py"]),
    ("Phase 4d", "World Bank Pink Sheet: Brent-Dubai spread 2024", ["-I", "src/download_pinksheet.py"]),
    ("Phase 4d", "supplier switching for crude oil (Model S)", ["src/switching.py"]),
    ("Phase 6", "final figures and tables", ["src/paper_assets.py"]),
    ("Tests", "the LP tests", ["-m", "pytest", "-q", "tests"]),
]


def main() -> None:
    quick = "--quick" in sys.argv
    steps = []
    for phase, what, arguments in STEPS:
        if quick and arguments == ["src/sensitivity.py"]:
            continue                                       # the SPEC §4.8 sensitivity analysis
        if quick and arguments == ["src/central_asia.py"]:
            arguments = arguments + ["--quick"]            # Central Asia without its sensitivity runs
        steps.append((phase, what, arguments))

    start = time.perf_counter()
    for number, (phase, what, arguments) in enumerate(steps, start=1):
        print(f"\n=== Step {number} of {len(steps)} ({phase}): {what}", flush=True)
        print(f"    python {' '.join(arguments)}", flush=True)
        began = time.perf_counter()
        result = subprocess.run([sys.executable, *arguments], cwd=PROJECT_ROOT)
        minutes = (time.perf_counter() - began) / 60
        if result.returncode != 0:
            print(f"\nStep {number} failed after {minutes:.1f} min (exit code {result.returncode}). Stopped.")
            sys.exit(result.returncode)
        print(f"=== Step {number} done in {minutes:.1f} min", flush=True)
    print(f"\nAll {len(steps)} steps done in {(time.perf_counter() - start) / 60:.1f} min. "
          "Tables: outputs/tables/; figures: outputs/figures/.")


if __name__ == "__main__":
    main()
