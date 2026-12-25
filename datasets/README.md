# Datasets

Raw RF data and extracted feature files are **not stored in Git** because they are
large (the ManySig archive alone is 1.4 GB). `.gitignore` blocks `*.parquet`,
`*.pkl`, `*.npy` and similar files. This folder only keeps small metadata files.

| File | Purpose |
| :-- | :-- |
| `dataset_registry.csv` | Every dataset we considered, with its properties and our keep/secondary decision |
| `features/manysig/manifest.json` | SHA-256 checksums of every ManySig feature partition, so a re-extraction can be verified |
| `features/manysig/extraction_summary.json` | Row counts and coverage of the full extraction (576,000 bursts) |

Why each dataset was chosen is documented in [`docs/datasets/`](../docs/datasets/).

## WiSig ManySig (Track B)

1. Download `ManySig.pkl.zip` from the WiSig page:
   https://cores.ee.ucla.edu/downloads/datasets/wisig/
2. Keep the zip file unmodified, anywhere outside the repository.
3. Extract features (Windows, Linux or macOS):
   `python scripts/track_b_wisig/extract_features.py --help`
4. The Parquet files are written to `datasets/features/manysig/rx_id=<receiver>/is_equalized=<0|1>/data.parquet`.
   All Track B experiment scripts read from this folder.

If Google Drive refuses the download, a free public copy is described in
[`docs/datasets/DATASET_AUDIT.md`](../docs/datasets/DATASET_AUDIT.md). It has raw signals
for only four of the 12 receivers.

## SMoRFFI (Track A)

Download the SMoRFFI CSV release (see `dataset_registry.csv` for the DOI) and
pass its local folder to the scripts in `scripts/track_a_smorffi/`.
`scripts/track_a_smorffi/make_dataset_manifest.py` records checksums of your
local copy.
