"""Check the free public copy of ManySig and measure two known weaknesses of the data.

Usage:
  python scripts/track_b_wisig/audit_public_copy.py --archive /path/ManySig_zf.zip --cache /path/raw_iq.npy

The archive is described in datasets/README.md. Nothing is written into the archive.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from sklearn.ensemble import RandomForestClassifier

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from src.track_b_wisig.public_copy import (  # noqa: E402
    DAYS, MIRROR_SHA256, MIRROR_URL, RAW_RX_IDS, TX_IDS, build_raw_cache, load_raw_cache, sha256_file,
)

SEED = 20260902


def preamble_autocorrelation(iq: np.ndarray, lag: int) -> float:
    """Normalised autocorrelation of the first 160 samples (the Wi-Fi short preamble)."""
    head = iq[..., :160]
    a, b = head[..., lag:], head[..., :-lag]
    num = np.abs(np.sum(a * b.conj(), axis=-1))
    return float(np.mean(num / np.sqrt(np.sum(np.abs(a) ** 2, -1) * np.sum(np.abs(b) ** 2, -1))))


def power_only_accuracy(power_db: np.ndarray) -> dict[str, float]:
    """Train on days 1-3 and test on day 4 with received power as the only feature."""
    n_tx, n_rx, _, n_pkt = power_db.shape
    out = {}
    for r, name in enumerate(RAW_RX_IDS):
        x_train, x_test = power_db[:, r, :3].reshape(-1, 1), power_db[:, r, 3].reshape(-1, 1)
        model = RandomForestClassifier(100, random_state=SEED, n_jobs=-1)
        model.fit(x_train, np.repeat(np.arange(n_tx), 3 * n_pkt))
        out[name] = float(np.mean(model.predict(x_test) == np.repeat(np.arange(n_tx), n_pkt)))
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=REPO_ROOT / "results/track_b_wisig/public_copy_audit.json")
    args = parser.parse_args()

    digest = sha256_file(args.archive)
    if digest != MIRROR_SHA256:
        raise SystemExit(f"archive checksum {digest} is not the audited file")
    iq = load_raw_cache(args.cache) if args.cache.exists() else build_raw_cache(args.archive, args.cache)
    flat = iq.reshape(-1, iq.shape[-1])
    unique = len({row.tobytes() for row in flat})
    power_db = 10 * np.log10(np.mean(np.abs(iq) ** 2, axis=-1))
    accuracy = power_only_accuracy(power_db)
    result = {
        "source": MIRROR_URL,
        "sha256": digest,
        "transmitters": list(TX_IDS),
        "receivers_with_raw_signals": list(RAW_RX_IDS),
        "capture_days": list(DAYS),
        "raw_packets": int(len(flat)),
        "duplicate_packets": int(len(flat) - unique),
        "packets_with_non_finite_samples": int(np.sum(~np.isfinite(flat).all(axis=1))),
        "preamble_autocorrelation": {
            "lag_20_samples_expected_at_25_msps": preamble_autocorrelation(iq, 20),
            "lag_16_samples_expected_at_20_msps": preamble_autocorrelation(iq, 16),
        },
        "received_power_only_same_receiver_accuracy": {
            "train": "days 1-3", "test": "day 4", "chance": 1 / 6, "seed": SEED,
            "per_receiver": accuracy, "mean": float(np.mean(list(accuracy.values()))),
        },
    }
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
