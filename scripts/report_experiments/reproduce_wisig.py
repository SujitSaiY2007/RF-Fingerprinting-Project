"""Compare with published ManySig numbers, using the small CNN described in the WiSig paper.

A  same receiver, same day (Hanna et al. 2022 report above 99%)
B  same receiver, first three days to last day (Hanna et al. show this only in a figure)
C  all 12 receivers, first three days to last day, raw (Singh et al. 2026 report 88.41% for a CNN)
D  six receiver pairs, equalised, no adaptation (Yang et al., arXiv 2512.16648, report 21.8% to 72.5%)

Network: 5 convolution layers (8, 16, 32, 16, 16 filters) with pooling, dense 100 and 80. Signals
are scaled to unit power. Stops when validation loss has not improved for 5 epochs. The papers
do not give every setting (optimiser rate, batch size, seeds), so small differences are expected.
"""
import argparse, json, os, sys
from pathlib import Path

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
import keras
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.track_b_wisig.public_copy import RX_IDS, RestrictedUnpickler  # noqa: E402

PAIRS = (("14-7", "3-19", 33.26), ("1-1", "1-19", 59.86), ("2-1", "18-2", 21.78), ("7-7", "8-8", 53.53), ("2-19", "19-2", 62.91), ("20-1", "7-14", 72.47))


def network():
    L = keras.layers; m = [keras.Input((256, 2, 1))]
    for n, k in ((8, (3, 2)), (16, (3, 2)), (32, (3, 2)), (16, (3, 1)), (16, (3, 1))):
        m += [L.Conv2D(n, k, padding="same", activation="relu"), L.MaxPool2D((2, 1))]
    m = keras.Sequential(m + [L.Flatten(), L.Dense(100, "relu"), L.Dense(80, "relu"), L.Dense(6, "softmax")])
    m.compile(keras.optimizers.Adam(5e-4), loss="sparse_categorical_crossentropy", metrics=["accuracy"]); return m


def get(d, eq, rx, days):
    e = d["equalized_list"].index(int(eq)); x, y = [], []
    for t in range(6):
        for r in rx:
            for k in days:
                v = np.asarray(d["data"][t][RX_IDS.index(r)][k][e], np.float32)
                x.append(v / np.sqrt((v ** 2).sum(-1).mean(-1))[:, None, None]); y.append(np.full(len(v), t))
    return np.concatenate(x)[..., None], np.concatenate(y)


def train(x, y, seed, batch):
    """Returns the model and the rows that it never saw (10%)."""
    keras.utils.set_random_seed(seed); p = np.random.default_rng(seed).permutation(len(y)); a, b = int(0.8 * len(p)), int(0.9 * len(p))
    m = network()
    m.fit(x[p[:a]], y[p[:a]], batch_size=batch, epochs=100, verbose=0, validation_data=(x[p[a:b]], y[p[a:b]]),
          callbacks=[keras.callbacks.EarlyStopping(patience=5, restore_best_weights=True)])
    return m, p[b:]


acc = lambda m, x, y: float((m.predict(x, batch_size=2048, verbose=0).argmax(1) == y).mean())

if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("--pickle", type=Path, required=True); p.add_argument("--part", required=True, choices="ABCD"); p.add_argument("--seeds", type=int, default=1)
    a = p.parse_args(); out = {}
    with open(a.pickle, "rb") as f:
        d = RestrictedUnpickler(f).load()
    for s in range(a.seeds):
        if a.part in "AB":
            for r in RX_IDS:
                for eq in (0, 1):
                    x, y = get(d, eq, [r], [0] if a.part == "A" else [0, 1, 2]); m, held = train(x, y, s, 64)
                    v = acc(m, x[held], y[held]) if a.part == "A" else acc(m, *get(d, eq, [r], [3]))
                    out.setdefault(f"{r}_{'equalized' if eq else 'raw'}", []).append(v)
        elif a.part == "C":
            x, y = get(d, 0, RX_IDS, [0, 1, 2]); m, _ = train(x, y, s, 256); out.setdefault("all_receivers_raw", []).append(acc(m, *get(d, 0, RX_IDS, [3])))
        else:
            for src, dst, published in PAIRS:
                x, y = get(d, 1, [src], range(4)); m, _ = train(x, y, s, 128); out.setdefault(f"{src}_to_{dst}", dict(published=published, ours=[]))["ours"].append(100 * acc(m, *get(d, 1, [dst], range(4))))
        (ROOT / f"results/report_experiments/reproduce_{a.part}.json").write_text(json.dumps(out, indent=1))
    print(a.part, out)
