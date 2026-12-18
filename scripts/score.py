#!/usr/bin/env python
"""Score SOC codes from predict_titles.py.

Against reference codes (a CSV with columns custom_id and reference_soc,
e.g. codes assigned by trained coders):

    python scripts/score.py output/sir_claude.csv --reference examples/synthetic/sir_reference_soc.csv

reports, over the records that have a reference code, how often the predicted
SOC 2018 code matches at four levels: detailed (XX-XXXX), broad (XX-XXX),
minor (XX-X) and major group (XX). Records with no predicted code count as
misses; how many there were is reported separately.

Between two runs (for example two models on the same input):

    python scripts/score.py output/sir_claude.csv --compare output/sir_gemini.csv

reports how often the two runs give the same code at each level.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nioccs_llm.pipeline import read_table  # noqa: E402

LEVELS = [("detailed (6-digit)", 7), ("broad", 6), ("minor", 4), ("major group (2-digit)", 2)]


def codes(path, column="SOCCode"):
    t = read_table(path)
    return dict(zip(t.custom_id, t[column].astype(str).str.strip()))


def report(pred, ref, label):
    ids = [i for i in ref if ref[i]]
    blank = sum(1 for i in ids if not pred.get(i))
    print(f"{label}: {len(ids)} records compared, {blank} without a predicted code")
    for name, n in LEVELS:
        hit = sum(1 for i in ids if pred.get(i) and pred[i][:n] == ref[i][:n])
        print(f"  {name:22s} {hit:5d} / {len(ids)} = {hit / len(ids):.1%}" if ids else "  (nothing to compare)")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("results", type=Path)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--reference", type=Path, help="CSV with custom_id and reference_soc")
    g.add_argument("--compare", type=Path, help="another results file to compare with")
    a = p.parse_args()
    pred = codes(a.results)
    if a.reference:
        report(pred, codes(a.reference, "reference_soc"), "agreement with reference codes")
    else:
        other = codes(a.compare)
        report(pred, {i: c for i, c in other.items() if c}, f"agreement with {a.compare.name}")


if __name__ == "__main__":
    main()
