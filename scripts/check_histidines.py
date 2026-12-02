"""Audit histidine ring protonation in prepared docking and MD receptor PDBs."""

import argparse
import math
from pathlib import Path

RESIDUE_NAMES = {"HIS", "HID", "HIE", "HIP", "HSD", "HSE", "HSP", "HISA", "HISB", "HISH"}
RING_H = {"HD1": "ND1", "HE2": "NE2"}
RING_ATOMS = {"CG", "ND1", "CD2", "CE1", "NE2"}
STATES = {
    frozenset({"HD1"}): ("Nδ1-H", 0),
    frozenset({"HE2"}): ("Nε2-H", 1),
    frozenset({"HD1", "HE2"}): ("Nδ1-H and Nε2-H (+1)", 2),
}


def read_histidines(path):
    residues = {}
    atom_count = 0
    model_count = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("MODEL "):
            model_count += 1
        if not line.startswith(("ATOM  ", "HETATM")):
            continue
        atom_count += 1
        name = line[17:21].strip()
        if name not in RESIDUE_NAMES:
            continue
        key = (line[21].strip(), int(line[22:26]), line[26].strip())
        atoms = residues.setdefault(key, {})
        atom = line[12:16].strip()
        if atom not in RING_ATOMS and atom not in RING_H:
            continue
        if atom in atoms or line[16].strip():
            raise ValueError(f"{path}: resolve duplicate or alternate ring atoms at {label(key)}.")
        xyz = tuple(float(line[start:start + 8]) for start in (30, 38, 46))
        if not all(map(math.isfinite, xyz)):
            raise ValueError(f"{path}: nonfinite ring coordinate at {label(key)}.")
        atoms[atom] = xyz

    if not atom_count or model_count > 1:
        raise ValueError(f"{path}: expected one nonempty receptor structure.")
    for key, atoms in residues.items():
        protonation = frozenset(RING_H.keys() & atoms.keys())
        if not RING_ATOMS <= atoms.keys() or protonation not in STATES:
            raise ValueError(f"{path}: missing ring atoms or unresolved ring hydrogens at {label(key)}.")
        for hydrogen in protonation:
            if not 0.65 <= math.dist(atoms[hydrogen], atoms[RING_H[hydrogen]]) <= 1.35:
                raise ValueError(f"{path}: {hydrogen} is inconsistent with its ring N at {label(key)}.")
    return residues


def label(key):
    chain, number, insertion = key
    return f"{chain or '_'}:{number}{insertion}"


def state(atoms):
    return STATES[frozenset(RING_H.keys() & atoms.keys())]


def compare(docking, md):
    differences = []
    for key in sorted(docking.keys() | md.keys()):
        if key not in docking or key not in md:
            differences.append(f"{label(key)}: histidine is missing from one receptor.")
            continue
        dock_atoms, md_atoms = docking[key], md[key]
        if state(dock_atoms) != state(md_atoms):
            differences.append(f"{label(key)}: docking {state(dock_atoms)[0]}, MD {state(md_atoms)[0]}.")
        if any(math.dist(dock_atoms[atom], md_atoms[atom]) > 0.05 for atom in RING_ATOMS):
            differences.append(f"{label(key)}: ring coordinates differ by more than 0.05 Å.")
    if differences:
        raise ValueError("\n".join(differences))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receptor", type=Path, help="Prepared docking receptor PDB")
    parser.add_argument("md_receptor", type=Path, nargs="?", help="pdb2gmx output PDB before boxing")
    parser.add_argument("--pdb2gmx-choices", action="store_true",
                        help="Print only GROMACS 2026.3 -his menu numbers, in PDB atom order")
    args = parser.parse_args()
    if args.pdb2gmx_choices and args.md_receptor:
        parser.error("Use either an MD receptor or --pdb2gmx-choices.")
    try:
        docking = read_histidines(args.receptor)
        if args.md_receptor:
            compare(docking, read_histidines(args.md_receptor))
            print(f"Matched {len(docking)} histidine ring states and receptor coordinates.")
        elif args.pdb2gmx_choices:
            for atoms in docking.values():
                print(state(atoms)[1])
        else:
            for key, atoms in docking.items():
                print(f"{label(key)}\t{state(atoms)[0]}\tGROMACS 2026.3 choice {state(atoms)[1]}")
            if not docking:
                print("No standard histidines detected.")
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
