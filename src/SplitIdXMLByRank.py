#!/usr/bin/env python3
"""Match DIA candidates to the cohort report before EasyPQP drops rank from peaks."""

import argparse
import csv
import re
import shutil
from collections import defaultdict
from pathlib import Path, PureWindowsPath

import pyopenms as oms


def as_text(value):
    """Decode OpenMS string values consistently across pyOpenMS versions."""
    return value.decode() if isinstance(value, bytes) else str(value)


def approved_psms(path, run, ranked):
    """Index only this acquisition's approved (scan, rank) pairs."""
    approved = {}
    filename = re.compile(re.escape(run) + r"_rank([1-9][0-9]*)\.idXML")
    if ranked and re.search(r"_rank[0-9]+", run):
        raise ValueError(f"EasyPQP reserves _rankN for candidate ranks in mzML basename {run}")
    with open(path, encoding="utf-8-sig", newline="") as report:
        for row in csv.DictReader(report, delimiter="\t"):
            spectrum = row["Spectrum"]
            if not spectrum.startswith(run + "."):
                continue
            name = PureWindowsPath(row["Spectrum File"]).name
            if not ranked:
                if re.search(r"_rank[0-9]+", name):
                    raise ValueError(f"Ranked Spectrum File {name} but no msfragger_rank in {run}")
                continue
            match = filename.fullmatch(name)
            if not match:
                raise ValueError(
                    f"Expected Spectrum File {run}_rankN.idXML for ranked DIA, got {name}. "
                    "Re-export the PSM report with rank-aware validate-ProteomicPSM (#51)."
                )
            _, first, scan, charge = spectrum.rsplit(".", 3)
            if first != scan or not scan.isdigit():
                raise ValueError(f"Expected a single scan in Spectrum {spectrum}")
            key = int(scan), int(match[1])
            identity = row["Peptide"], int(charge)
            if approved.setdefault(key, identity) != identity:
                raise ValueError(f"Conflicting approved PSMs for {name} scan {scan}")
    if ranked and not approved:
        raise ValueError(f"No ranked PSMs for {run} in {path}. Check the mzML and report names.")
    return approved


def candidate_key(pid, run):
    """Use the native scan and original MSFragger rank, never OpenMS hit order."""
    if not pid.metaValueExists("spectrum_reference"):
        raise ValueError(f"Missing spectrum_reference in ranked idXML for {run}")
    reference = as_text(pid.getMetaValue("spectrum_reference"))
    # EasyPQP 0.1.59 silently substitutes the row index for unsupported native IDs.
    scan = re.fullmatch(
        r"(?:(?:controllerType=0 controllerNumber=1 |function=\d+ process=\d+ )?scan|frame)=(\d+)",
        reference,
    )
    if not scan:
        raise ValueError(f"Unsupported ranked spectrum_reference in {run}: {reference}")
    if not pid.metaValueExists("msfragger_rank"):
        raise ValueError(f"Missing msfragger_rank in {run} at {reference}")
    rank = as_text(pid.getMetaValue("msfragger_rank"))
    if not re.fullmatch(r"[1-9][0-9]*", rank):
        raise ValueError(f"Invalid msfragger_rank in {run} at {reference}: {rank!r}")
    if pid.metaValueExists("msfragger_pepxml"):
        source = as_text(pid.getMetaValue("msfragger_pepxml"))
        suffix = re.search(r"_rank(\d+)\.pepXML$", source, re.IGNORECASE)
        if int(rank) != (int(suffix[1]) if suffix else 1):
            raise ValueError(f"msfragger_rank {rank} disagrees with {source} at {reference}")
    return int(scan[1]), int(rank)


def group_by_rank(peptides, report, run):
    """Keep unranked input intact or return approved first hits by original DIA rank."""
    ranked = any(
        pid.metaValueExists("msfragger_rank") or pid.metaValueExists("msfragger_pepxml")
        for pid in peptides
    )
    approved = approved_psms(report, run, ranked)
    if not ranked:
        return {None: peptides}

    selected = {}
    for pid in peptides:
        hits = pid.getHits()
        if not hits:
            continue
        key = candidate_key(pid, run)
        if key not in approved:
            continue
        hit = hits[0]
        sequence = hit.getSequence()
        if (as_text(sequence.toUnmodifiedString()), hit.getCharge()) != approved[key]:
            raise ValueError(f"Peptide or charge mismatch for {run} scan {key[0]} rank {key[1]}")
        if key in selected:
            previous = selected[key].getHits()[0]
            if previous.getSequence() != sequence:
                raise ValueError(f"Conflicting modifications for {run} scan {key[0]} rank {key[1]}")
            if previous.getScore() <= hit.getScore():
                continue
        selected[key] = pid

    if approved.keys() != selected.keys():
        scan, rank = min(approved.keys() - selected.keys())
        raise ValueError(f"Approved PSM missing from {run} idXML at scan {scan} rank {rank}")

    groups = defaultdict(list)
    for (_, rank), pid in selected.items():
        groups[rank].append(pid)
    return groups


def main():
    """Write each approved rank separately or copy the scored unranked idXML unchanged."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--run", required=True)
    parser.add_argument("--psm-tsv", required=True)
    args = parser.parse_args()

    proteins, peptides = [], []
    oms.IdXMLFile().load(str(args.input), proteins, peptides)
    groups = group_by_rank(peptides, args.psm_tsv, args.run)
    args.output_dir.mkdir(exist_ok=True)
    if None in groups:
        shutil.copyfile(args.input, args.output_dir / args.input.name)
        return

    for rank, records in groups.items():
        output = args.output_dir / f"{args.run}_rank{rank}.idXML"
        oms.IdXMLFile().store(str(output), proteins, records)
        print(f"Wrote {len(records)} approved identifications to {output.name}")


if __name__ == "__main__":
    main()
