# ManySig audit

The official WiSig files are on Google Drive, which refused downloads on 25 December 2026
because of its quota. We audited a free public copy instead:
`huggingface.co/datasets/bobo-Josef/ManySig_ZF`. A third party made this copy. It has
equalised signals for all 12 receivers and raw signals for only four (1-1, 2-1, 7-7, 8-8).

Later the same day the team supplied the official `ManySig.pkl`, with raw and equalised signals for
all 12 receivers. Its packets are not the same ones as in the public copy. Its SHA-256 is in
[`official_file_check.json`](/results/track_b_wisig/official_file_check.json). It has 288,000 raw packets
and no missing values. The experiments in [`docs/report_experiments/`](/docs/report_experiments/README.md) use it.

Run it again with `scripts/track_b_wisig/audit_public_copy.py`. Output:
[`public_copy_audit.json`](/results/track_b_wisig/public_copy_audit.json).

| Check on the raw signals | Result |
| :-- | :-- |
| Packets | 96,000 (6 transmitters, 4 receivers, 4 days, 1,000 each) |
| Exact duplicates | 0 |
| Packets with missing or infinite values | 0 |
| Preamble repeats every 20 samples (25 Msps) | correlation 0.96 |
| Preamble repeats every 16 samples (20 Msps) | correlation 0.21 |
| Accuracy from received power alone, same receiver, day 4 | 63.0% (chance 16.7%) |

The preamble check confirms the 25 Msps rate given in the WiSig paper
(Hanna et al., 2022).

The file is a Python pickle, which can run code when opened. `public_copy.py` only
allows NumPy arrays and refuses everything else.
