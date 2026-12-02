"""Check Vina PDBQT model ranks and reconcile native batch outputs."""

import argparse
import math
from pathlib import Path


def read_models(path):
    header, models = [], {}
    model = None
    for line in path.read_text(encoding="utf-8").splitlines(keepends=True):
        fields = line.split()
        if not fields:
            continue
        if fields[0] == "MODEL":
            if model is not None or len(fields) != 2 or not fields[1].isdigit():
                raise ValueError(f"{path}: malformed or nested MODEL.")
            model = int(fields[1])
            if model < 1 or model in models:
                raise ValueError(f"{path}: invalid or repeated MODEL {model}.")
            block, scores, has_atoms = [line], [], False
        elif model is not None:
            block.append(line)
            if fields[0] == "ENDMDL":
                if not has_atoms or len(scores) != 1 or not math.isfinite(scores[0]):
                    raise ValueError(f"{path}: MODEL {model} needs atoms and one finite Vina score.")
                models[model] = (scores[0], block)
                model = None
            elif fields[:3] == ["REMARK", "VINA", "RESULT:"]:
                if len(fields) < 4:
                    raise ValueError(f"{path}: MODEL {model} has no Vina score.")
                scores.append(float(fields[3]))
            elif line.startswith(("ATOM  ", "HETATM")):
                has_atoms = True
        elif fields[0] == "REMARK":
            if not models:
                header.append(line)
        else:
            raise ValueError(f"{path}: unexpected {fields[0]} outside MODEL.")
    if model is not None or not models:
        raise ValueError(f"{path}: missing or unfinished MODEL block.")
    return header, models


def check_pose(path, destination=None, chosen=None):
    header, models = read_models(path)
    first = next(iter(models))
    best = min(models, key=lambda rank: models[rank][0])
    if chosen is None:
        if first != 1 or models[first][0] != models[best][0]:
            raise ValueError(f"{path}: first MODEL {first} is not top-ranked MODEL 1; lowest score is MODEL {best}.")
        chosen = first
    if chosen not in models:
        raise ValueError(f"{path}: missing selected MODEL {chosen}.")
    score, block = models[chosen]
    if destination is not None:
        with destination.open("x", encoding="utf-8") as output:
            output.writelines(header + block)
    print(f"MODEL {chosen}: {score:g} kcal/mol (lowest reported score: MODEL {best}, {models[best][0]:g} kcal/mol).")


def check_batch(inputs, outputs):
    names = sorted(path.name.removesuffix(".pdbqt") for path in inputs.glob("*.pdbqt") if path.is_file())
    if not names:
        raise ValueError(f"{inputs}: no input PDBQT files.")
    expected = {f"{name}_out.pdbqt" for name in names}
    found = {path.name for path in outputs.glob("*.pdbqt") if path.is_file()}
    if expected != found:
        raise ValueError(
            f"Expected {len(expected)} outputs, found {len(found)}. "
            f"Missing: {', '.join(sorted(expected - found)) or 'none'}. "
            f"Unexpected: {', '.join(sorted(found - expected)) or 'none'}."
        )
    for name in sorted(expected):
        read_models(outputs / name)
    print(f"Verified {len(expected)} Vina batch outputs.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    pose = commands.add_parser("pose", help="Verify the leading pose or explicitly select a MODEL")
    pose.add_argument("pdbqt", type=Path)
    pose.add_argument("--output", type=Path)
    pose.add_argument("--model", type=int)
    batch = commands.add_parser("batch", help="Check one complete pose output per input basename")
    batch.add_argument("inputs", type=Path)
    batch.add_argument("outputs", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "pose":
            check_pose(args.pdbqt, args.output, args.model)
        else:
            check_batch(args.inputs, args.outputs)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
