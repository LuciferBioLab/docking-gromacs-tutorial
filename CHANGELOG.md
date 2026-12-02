# Changelog

**English** · [简体中文](CHANGELOG.zh-CN.md)

## Unreleased

- Added histidine handoff checks and documented the archived 1IEP protonation discrepancy.
- Checked Vina model scores and batch outputs, read ACPYPE charge from the pose SDF, and made the full-system trajectory setting explicit.
- Guarded checkpoint restarts and checked final steps in the public CPU example's validation scripts.
- Added the Vina-GPU 2.1 OpenCL example and documented the Uni-Dock 1.2.0 grid limit.
- Corrected 100 ns XTC frame counts and added a storage and time budget based on the short CPU reference.
- Specified the evidence needed for a paired AMBER–CHARMM comparison.

## 0.1.0 — 2026-11-28

- Split the bilingual tutorial into chapters with stable section identifiers and shared command blocks.
- Standardized hydrogen-bond commands for GROMACS 2026.3 and specified the CHARMM36m cutoff route independently of LJ-PME.
- Added checksummed public fixtures, a locked environment, executable checks and a CPU reference run.
- Added repository citation, licensing, contribution guidance, and troubleshooting indexed by error.
