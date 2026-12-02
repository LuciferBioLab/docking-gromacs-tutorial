import importlib.util
import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_docs
from check_histidines import compare, read_histidines
from example_io import formal_charge
from example_mdp import create
from vina_checks import check_batch, check_pose


def histidine(name, hydrogens, chain="A", insertion=""):
    atoms = {
        "CG": (-1, 0, 0), "ND1": (0, 0, 0), "CD2": (0, -1, 0),
        "CE1": (1, 0, 0), "NE2": (1, 1, 0),
        "HD1": (0, 0, 1), "HE2": (1, 1, 1),
    }
    return "".join(
        f"ATOM  {i:5} {atom:>4s} {name:<4}{chain}{100:4d}{insertion:1}   "
        f"{x:8.3f}{y:8.3f}{z:8.3f}\n"
        for i, (atom, (x, y, z)) in enumerate(atoms.items(), 1)
        if atom not in {"HD1", "HE2"} or atom in hydrogens
    )


def model(rank, score):
    return f"MODEL {rank}\nREMARK VINA RESULT: {score} 0 0\nATOM      1  C   LIG A   1\nENDMDL\n"


class HandoffTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name)

    def test_histidine_matches_ring_hydrogens_across_force_field_names(self):
        docking, md = self.work / "dock.pdb", self.work / "md.pdb"
        docking.write_text(histidine("HIS", {"HD1"}, insertion="B"))
        for name in ("HID", "HSD", "HISA"):
            with self.subTest(name=name):
                md.write_text(histidine(name, {"HD1"}, insertion="B"))
                compare(read_histidines(docking), read_histidines(md))
        md.write_text(histidine("HSE", {"HE2"}, insertion="B"))
        with self.assertRaisesRegex(ValueError, "A:100B: docking.*MD"):
            compare(read_histidines(docking), read_histidines(md))

    def test_histidine_requires_complete_ring_and_same_residue_ids(self):
        docking, md = self.work / "dock.pdb", self.work / "md.pdb"
        docking.write_text(histidine("HIS", {"HD1", "HE2"}))
        md.write_text(histidine("HIP", {"HD1", "HE2"}, chain="B"))
        with self.assertRaisesRegex(ValueError, "missing from one receptor"):
            compare(read_histidines(docking), read_histidines(md))
        md.write_text(histidine("HIS", set()))
        with self.assertRaisesRegex(ValueError, "unresolved ring hydrogens"):
            read_histidines(md)

    def test_vina_checks_entire_ranking_before_extracting_a_model(self):
        source, output = self.work / "input.pdbqt", self.work / "selected.pdbqt"
        header = "REMARK SMILES C\n"
        source.write_text(header + model(1, "-7") + model(2, "-8"))
        with self.assertRaisesRegex(ValueError, "lowest score is MODEL 2"):
            check_pose(source, output)
        self.assertFalse(output.exists())
        with redirect_stdout(io.StringIO()):
            check_pose(source, output, chosen=2)
        self.assertEqual(output.read_text(), header + model(2, "-8"))

    def test_batch_rejects_missing_wrong_and_truncated_outputs(self):
        docked = self.work / "docked"
        docked.mkdir()
        for name in ("a", "b"):
            (self.work / f"{name}.pdbqt").touch()
        (docked / "a_out.pdbqt").write_text(model(1, "-4.5"))
        wrong = docked / "c_out.pdbqt"
        wrong.write_text(model(1, "-5"))
        with self.assertRaisesRegex(ValueError, "Expected 2 outputs, found 2.*Missing: b_out"):
            check_batch(self.work, docked)
        wrong.unlink()
        with self.assertRaisesRegex(ValueError, "Expected 2 outputs, found 1"):
            check_batch(self.work, docked)
        last = docked / "b_out.pdbqt"
        last.write_text(model(1, "-5").replace("ENDMDL\n", ""))
        with self.assertRaisesRegex(ValueError, "unfinished MODEL"):
            check_batch(self.work, docked)
        last.write_text(model(1, "-5"))
        with redirect_stdout(io.StringIO()) as summary:
            check_batch(self.work, docked)
        self.assertIn("Verified 2", summary.getvalue())

    @unittest.skipUnless(importlib.util.find_spec("rdkit"), "requires the docking environment")
    def test_formal_charge_rejects_ambiguous_ligand_files(self):
        from rdkit import Chem

        sdf = self.work / "ligand.sdf"
        with Chem.SDWriter(str(sdf)) as writer:
            writer.write(Chem.MolFromSmiles("CC(=O)[O-]"))
        self.assertEqual(formal_charge(sdf), -1)
        self.assertEqual(formal_charge(ROOT / "examples/1iep/1iep_ligand.sdf"), 1)
        for structures in (("C", "C"), ("[Na+].[Cl-]",)):
            with Chem.SDWriter(str(sdf)) as writer:
                for structure in structures:
                    writer.write(Chem.MolFromSmiles(structure))
            with self.assertRaisesRegex(ValueError, "one connected ligand in a single SDF record"):
                formal_charge(sdf)

    def test_profiles_set_full_trajectory_output_and_ion_preprocessing(self):
        for profile in ("smoke", "quickstart"):
            out = self.work / profile
            create(out, profile, 202601)
            for name, required in (("ions", "coulombtype = Cut-off"), ("md", "compressed-x-grps = System")):
                text = (out / f"{name}.mdp").read_text()
                self.assertIn(required, "\n".join(" ".join(line.split()) for line in text.splitlines()))

    def test_docs_refresh_one_date_and_check_on_a_later_day(self):
        source = self.work / "source"
        source.mkdir()
        metadata = self.work / "metadata.json"
        metadata.write_text(json.dumps({
            "synchronized_on": "2026-11-29", "setup_verified_at": "https://example.com/commit/abc",
        }))
        for name in ("readme", "docking"):
            (source / f"{name}.json").write_text(json.dumps({
                "output": {"en": f"{name}.md", "zh": f"{name}.zh-CN.md"},
                "blocks": [{"shared": "# Title\n\nLanguages\n\nText"}],
            }))
        with patch.multiple(build_docs, ROOT=self.work, SOURCES=source, METADATA=metadata):
            with patch.object(build_docs, "datetime") as clock:
                clock.now.return_value = datetime(2026, 12, 2, tzinfo=timezone.utc)
                build_docs.build()
                self.assertEqual(json.loads(metadata.read_text())["synchronized_on"], "2026-12-02")
                pages = list(self.work.glob("*.md"))
                self.assertEqual(len(pages), 4)
                self.assertTrue(all("2026-12-02" in page.read_text() for page in pages))
                clock.reset_mock()
                clock.now.return_value = datetime(2026, 12, 3, tzinfo=timezone.utc)
                build_docs.build(check=True)
                build_docs.build()
                clock.now.assert_not_called()
