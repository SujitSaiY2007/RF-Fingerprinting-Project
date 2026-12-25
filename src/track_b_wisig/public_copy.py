"""Load the free public copy of WiSig ManySig (raw signals for 4 receivers).

The dataset ships as a pickle. A pickle can run code when it is opened, so this
module only allows the four NumPy names that the file needs and refuses the rest.
"""

from __future__ import annotations

import hashlib
import importlib
import pickle
import zipfile
from pathlib import Path

import numpy as np

from src.track_b_wisig.rf_features import DEFAULT_SAMPLE_RATE_HZ as SAMPLE_RATE_HZ

TX_IDS = ("14-10", "14-7", "20-15", "20-19", "6-15", "8-20")
RX_IDS = ("1-1", "1-19", "14-7", "18-2", "19-2", "2-1", "2-19", "20-1", "3-19", "7-14", "7-7", "8-8")
DAYS = ("2021_03_01", "2021_03_08", "2021_03_15", "2021_03_23")
RAW_RX = (0, 5, 10, 11)  # receivers that have raw signals in the public copy
RAW_RX_IDS = tuple(RX_IDS[i] for i in RAW_RX)
MIRROR_SHA256 = "bbf98dd1b2c5dcf18db8050a0d25adac6aceb7fdb1fea217ed2a311f7223c0b4"
MIRROR_URL = "https://huggingface.co/datasets/bobo-Josef/ManySig_ZF/resolve/main/ManySig_zf.zip"

_ALLOWED = {
    (mod, name)
    for mod in ("numpy.core.multiarray", "numpy._core.multiarray")
    for name in ("_reconstruct", "scalar")
} | {("numpy", "ndarray"), ("numpy", "dtype")}


class RestrictedUnpickler(pickle.Unpickler):
    """Unpickler that can only rebuild NumPy arrays."""

    def find_class(self, module: str, name: str):
        if (module, name) not in _ALLOWED:
            raise pickle.UnpicklingError(f"blocked {module}.{name}")
        return getattr(importlib.import_module(module.replace("numpy.core", "numpy._core")), name)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_archive(zip_path: Path) -> dict:
    with zipfile.ZipFile(zip_path) as z, z.open(z.namelist()[0]) as f:
        return RestrictedUnpickler(f).load()


def build_raw_cache(zip_path: Path, out_path: Path) -> np.ndarray:
    """Save raw packets as complex64 with shape (tx, raw_rx, day, packet, sample)."""
    archive = load_archive(zip_path)
    if tuple(archive["tx_list"]) != TX_IDS or tuple(archive["rx_list"]) != RX_IDS:
        raise ValueError("unexpected transmitter or receiver list")
    if tuple(archive["capture_date_list"]) != DAYS:
        raise ValueError("unexpected capture dates")
    raw = archive["equalized_list"].index(0)
    out = np.empty((len(TX_IDS), len(RAW_RX), len(DAYS), 1000, 256), np.complex64)
    for t in range(len(TX_IDS)):
        for i, r in enumerate(RAW_RX):
            for d in range(len(DAYS)):
                iq = archive["data"][t][r][d][raw]
                if iq.shape != (1000, 256, 2):
                    raise ValueError(f"unexpected shape {iq.shape}")
                out[t, i, d] = iq[..., 0] + 1j * iq[..., 1]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    np.save(out_path, out)
    return out


def load_raw_cache(path: Path) -> np.ndarray:
    return np.load(path, mmap_mode="r")
