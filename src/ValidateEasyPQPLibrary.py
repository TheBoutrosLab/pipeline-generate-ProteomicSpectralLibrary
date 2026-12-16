#!/usr/bin/env python3
"""Check EasyPQP peptide membership and protein assignments before publication."""

import argparse
import csv


def validate_library(library, peptide_tsv):
    """Reject unexpected peptides and missing protein assignments after the left join."""
    with open(peptide_tsv, encoding="utf-8-sig", newline="") as report:
        approved = {row["Peptide"] for row in csv.DictReader(report, delimiter="\t")}
    with open(library, encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source, delimiter="\t")
        for row in reader:
            peptide = row["PeptideSequence"]
            location = f"{library} line {reader.line_num}"
            if peptide not in approved:
                raise ValueError(f"Unapproved peptide {peptide} in {location}")
            if (row["ProteinId"] or "").strip().lower() in ("", "nan", "none", "<na>"):
                raise ValueError(f"Blank ProteinId for {peptide} in {location}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library", required=True)
    parser.add_argument("--peptide-tsv", required=True)
    args = parser.parse_args()
    validate_library(args.library, args.peptide_tsv)
