# Community-Aware Secure Continual RF Fingerprinting for IoT Device Authentication

This repository holds the code, configuration, results and documentation for our
Innovative Design Project (IDP).

**In one sentence:** we identify wireless IoT devices from the tiny hardware
imperfections in their radio signals ("RF fingerprints"), and we add a security
layer that decides *whether a new observation is allowed to update a device's
stored fingerprint*, so that an attacker cannot slowly poison or hijack it.

---

## 1. The idea in plain words

Every radio transmitter has small manufacturing flaws (frequency offset, I/Q
imbalance, phase noise and so on). These flaws leave a pattern in the signal that
works like a fingerprint. A classifier can learn the pattern and say "this burst
came from device X".

Real systems must also keep each device's fingerprint up to date, because signals
drift over time. The usual approach is:

```
observe signal -> classify device -> update that device's stored profile
```

That is risky. If an attacker's signal is misclassified as device X, it silently
corrupts device X's profile. Our design separates the two decisions:

```
observe -> classify identity -> reject unknown devices -> ask other receivers to agree
        -> check replay and drift limits -> UPDATE, QUARANTINE or REJECT -> write audit log
```

**Core hypothesis:** *recognising a device is not the same as being allowed to
change its stored identity.*

## 2. How the project is organised: Track A and Track B

The work was done in two stages. Both are kept because the paper needs both.

| | Track A (finished, frozen) | Track B (current main study) |
| :-- | :-- | :-- |
| Dataset | SMoRFFI (123 WiFi devices, one receiver) | WiSig ManySig (6 transmitters, 12 receivers, 4 capture days) |
| Purpose | Build the full pipeline end to end quickly and produce a working demo | Test the idea under realistic conditions: unseen receivers, time drift, multi-receiver agreement, attacks |
| Stages | D1 to D10 (data, features, baseline, open set, profiles, poisoning, lifecycle) | EXP-B2-01 to EXP-B4-01, then Phase 5 summary |
| Code | `src/track_a_smorffi/` | `src/track_b_wisig/` and `src/authentication/` |

## 3. Key results so far

All numbers below come from the JSON files in `results/`. Track A numbers come
from `docs/status/PROJECT_STATE.md`.

**How to read them.** "Real signals" are measured on recordings. "Scripted simulation"
only shows that the software follows its rules, because the inputs were written by hand.
It is not evidence of security.

**Track B (WiSig ManySig, 16 hand-crafted RF features + Random Forest):**

| Experiment | What it tests | Result |
| :-- | :-- | :-- |
| EXP-B2-01 | Train and test on the same receiver (days 1-3 to day 4) | 99.93% accuracy (raw), 99.32% (equalised) |
| EXP-B2-02 | Train on one receiver, test on 11 unseen receivers | Accuracy falls to 25.73% (raw), 67.30% (equalised) |
| EXP-B2-03 | Leave-one-day-out over 4 capture days | 84.42% ± 14.88% (raw), 85.77% ± 8.70% (equalised) |
| EXP-B2-04 | **Scripted simulation:** IoT network (50 devices, 5 gateways) | Graph checks pass; consensus is deterministic |
| EXP-B2-05 | **Scripted simulation:** profile updates under simulated attacks | The code blocks every scripted attack. The simple threshold rule blocks the same ones, so this shows no gain from the community step |
| EXP-B3-01 | Combine 5 receivers by soft voting (packets paired by row number, not synchronised) | 100.00% accuracy; cross-receiver transfer on equalised data rises from 67.30% to 95.82% |
| EXP-B3-02 | Reject unknown transmitters (4 known, 2 unknown) | Single receiver rejects about 47% of unknowns; 5-receiver voting rejects 97.45% to 100%, **but** it also wrongly rejects 11.65% to 20.87% of known devices (open-set macro-F1 0.83 to 0.91) |
| EXP-B4-01 | **Scripted simulation:** the full 8-stage pipeline | The software makes the intended decision in all 1,000 scripted rounds. Gateway confidences were typed in, so the 0% attack acceptance is built in |
| Report experiments (Dec 2026) | Features, calibration, unknown devices and all 12 receivers, on the official file | See [`docs/report_experiments/`](docs/report_experiments/README.md) |
| Phase 5 | Collects all results and measures speed | About 147,000 consensus rounds/s and 27,000 authentications/s on the team's Windows PC |

**Track A (SMoRFFI):** Random Forest on 16 features reaches 87.39% accuracy on
33 known devices. The protected-update design (Version B) cut replay acceptance
from 100% to 1% and improved post-adaptation profile accuracy from 28.66% to
37.97%. Unknown devices that look like a target device were still accepted 100%
of the time; this remains an open problem.

**Honest limits.** EXP-B2-04, B2-05 and B4-01 use simulated network and attack
scenarios, not over-the-air attacks. Received power alone identifies 63.0% of packets on
the same receiver, so part of the accuracy comes from device position. ManySig was
captured at 25 Msps; results stored before 25 December 2026 used 20 MHz. See
[`docs/REPOSITORY_AUDIT.md`](docs/REPOSITORY_AUDIT.md) and
[`docs/datasets/DATA_LIMITATIONS.md`](docs/datasets/DATA_LIMITATIONS.md).

## 4. Repository layout

```
RF-Fingerprinting-Project/
├── README.md                  <- you are here
├── requirements.txt           <- Python packages
├── pytest.ini                 <- lets you run all tests with one command
│
├── src/                       <- reusable library code
│   ├── track_a_smorffi/       <- Track A: SMoRFFI loading, features, CNN, profiles
│   ├── track_b_wisig/         <- Track B: ManySig reader, 16 RF features, feature extraction
│   ├── common/                <- helpers used by both tracks
│   └── authentication/        <- security layer: community graph, gating, 8-stage auth engine
│
├── scripts/                   <- one script per experiment (run these)
│   ├── track_a_smorffi/       <- d4_... to d10_... stage scripts
│   ├── report_experiments/    <- experiments of the project report, all 12 receivers
│   └── track_b_wisig/         <- extract_features, validate_dataset, exp_b2_01 ... exp_b4_01, phase5
│       └── utilities/         <- helper scripts (benchmarks, table formatting, checks)
│
├── configs/                   <- JSON settings for each experiment
│   ├── track_a_smorffi/
│   └── track_b_wisig/
│
├── results/                   <- JSON/CSV/MD outputs produced by the scripts
│   ├── report_experiments/
│   ├── track_a_smorffi/
│   └── track_b_wisig/
│
├── tests/                     <- automated tests (pytest)
│   ├── track_a_smorffi/
│   └── track_b_wisig/
│
├── datasets/                  <- dataset registry and feature manifests (raw data is NOT in Git)
├── docs/                      <- project documents; start at docs/README.md
├── demo_website/              <- static web demo, deployed to GitHub Pages
└── archive/                   <- old AI-chat handoff notes, superseded docs, unused code
```

### What each source file does

| File | Purpose |
| :-- | :-- |
| `src/track_b_wisig/manysig_reader.py` | Reads the 1.4 GB ManySig pickle one block at a time, so memory stays small |
| `src/track_b_wisig/rf_features.py` | Computes the 16 RF features (amplitude, phase, frequency offset, power and so on) |
| `src/track_b_wisig/feature_extraction.py` | Runs the reader and features over the whole dataset and writes Parquet files |
| `src/authentication/community_graph.py` | Builds the simulated IoT network and the multi-gateway "witness" vote |
| `src/authentication/community_gating.py` | Decides UPDATE / QUARANTINE / REJECT for a profile change |
| `src/authentication/auth_engine.py` | The full 8-stage pipeline with replay check, drift limit and hash-chained audit log |
| `src/track_a_smorffi/dataset_loader.py` | Reads and checks the SMoRFFI CSV files |
| `src/track_a_smorffi/signal_representation.py` | Turns a preamble into a fixed 2 x 288 I/Q array and makes the train/val/test split |
| `src/track_a_smorffi/rf_features.py` | The original 16 RF features (Track B reuses the same formulas) |
| `src/track_a_smorffi/cnn_embedding.py` | Small 1-D CNN that was tested as an alternative to the Random Forest |
| `src/track_a_smorffi/embedding_identity.py` / `embedding_open_set.py` | Identity and unknown-device checks on CNN embeddings |
| `src/track_a_smorffi/profile_evolution.py` / `protected_profiles.py` | Stored device profiles and protected update rules (Version B) |

## 5. How to run

### Setup

```bash
git clone https://github.com/SujitSaiY2007/RF-Fingerprinting-Project.git
cd RF-Fingerprinting-Project
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

`torch` is only needed for the Track A CNN scripts. Install it separately if you
need them: `pip install torch`.

### Run the tests (no dataset needed)

```bash
python -m pytest
```

Tests that need the ManySig feature files are skipped automatically when those
files are missing. Tests that need `torch` are skipped when it is not installed.

### Re-run Track B experiments

1. Get the data and extract features. See [`datasets/README.md`](datasets/README.md).
   Feature extraction runs on Windows, Linux and macOS.
2. Run the experiments in order from the repository root:

```bash
python scripts/track_b_wisig/validate_dataset.py
python scripts/track_b_wisig/exp_b2_01_matched_receiver.py
python scripts/track_b_wisig/exp_b2_02_cross_receiver.py
python scripts/track_b_wisig/exp_b2_03_temporal_drift.py
python scripts/track_b_wisig/exp_b2_04_community_graph.py      # no dataset needed
python scripts/track_b_wisig/exp_b2_05_community_gating.py     # no dataset needed
python scripts/track_b_wisig/exp_b3_01_multi_receiver_fusion.py
python scripts/track_b_wisig/exp_b3_02_open_set.py
python scripts/track_b_wisig/exp_b4_01_integrated_defense.py
python scripts/track_b_wisig/phase5_final_evaluation.py
```

Each script reads its settings from `configs/track_b_wisig/` and writes its
output to `results/track_b_wisig/`. Running a script overwrites the stored result
file, so commit or copy results you want to keep.

### Track A scripts

Track A is frozen. Its scripts live in `scripts/track_a_smorffi/` and take the
local SMoRFFI CSV folder as an argument; run any of them with `--help` to see
the options.

## 6. Where to read more

| If you want... | Read |
| :-- | :-- |
| A map of all documents | [`docs/README.md`](docs/README.md) |
| What was checked and repaired | [`docs/REPOSITORY_AUDIT.md`](docs/REPOSITORY_AUDIT.md) |
| The current status of every stage | [`docs/status/PROJECT_STATE.md`](docs/status/PROJECT_STATE.md) |
| Why each design decision was made | [`docs/status/DECISIONS.md`](docs/status/DECISIONS.md) |
| The full Track B evaluation report | [`docs/track_b_wisig/FINAL_EVALUATION_REPORT.md`](docs/track_b_wisig/FINAL_EVALUATION_REPORT.md) |
| The remaining-work roadmap | [`docs/status/ROADMAP_F0_F9.md`](docs/status/ROADMAP_F0_F9.md) |
| Related work and novelty analysis | [`docs/literature/`](docs/literature/) |
| Where an old file went after the restructure | [`docs/FILE_MOVES.md`](docs/FILE_MOVES.md) |

## 7. Remaining work

1. Fix the open-set trade-off: multi-receiver voting rejects unknown devices well
   but also rejects too many known ones.
2. Validate on a second dataset (for example Oregon State WiFi) to show the results
   are not specific to ManySig.
3. Test attacks with real recorded or SDR-generated signals instead of simulation.
4. Write up the research paper; a patent is a secondary goal.
