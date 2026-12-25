"""Work packages 1 to 3 of the project report on the official ManySig file (all 12 receivers).

F1-F5 feature checks, C1-C4 classification, calibration and unknown devices, R1-R5 receivers,
days, equalisation and normalisation. Random forest: 100 trees. Splits: whole days, whole
receivers or whole devices, so no packet is ever in both training and test data. Each packet
is a separate transmission, so there are no overlapping windows to leak.
"""
import argparse, hashlib, io, json, sys, time
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations
from pathlib import Path

import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.frozen import FrozenEstimator
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (average_precision_score, balanced_accuracy_score, confusion_matrix, f1_score, log_loss,
                             precision_recall_fscore_support, roc_auc_score)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.track_b_wisig.public_copy import RX_IDS, TX_IDS, RestrictedUnpickler  # noqa: E402
from src.track_b_wisig.rf_features import FEATURE_NAMES, extract_burst_features_batch, extract_burst_features_scalar  # noqa: E402

NAMES = [n for n in FEATURE_NAMES if n != "mean_power"]           # mean_power = rms_amplitude squared
COLS = [FEATURE_NAMES.index(n) for n in NAMES]
LEVEL = ("i_std", "q_std", "amplitude_mean", "amplitude_std", "rms_amplitude")  # follow received power
Y = np.repeat(np.arange(6), 1000)


def extract(iq):
    f = extract_burst_features_batch(iq)
    return np.stack([f[n] for n in FEATURE_NAMES], 1)


def prepare(path, cache):
    if cache.exists():
        return
    with open(path, "rb") as f:
        d = RestrictedUnpickler(f).load()
    out, cost = {}, {}
    for name, flag in (("raw", 0), ("equalized", 1)):
        e = d["equalized_list"].index(flag); t0 = time.perf_counter()
        F = np.stack([[[extract(np.asarray(d["data"][t][r][k][e])) for k in range(4)] for r in range(12)] for t in range(6)])
        out[name], cost[name] = F, (time.perf_counter() - t0) / F[..., 0].size
    one = np.asarray(d["data"][0][0][0][d["equalized_list"].index(0)])
    s = np.array([[extract_burst_features_scalar(b)[n] for n in FEATURE_NAMES] for b in one[:200].astype(float)])
    buffer = io.BytesIO(); np.save(buffer, one); buffer.seek(0)
    again = extract(np.load(buffer))                              # after save and reload
    out["check"] = np.array([np.abs(s - extract(one)[:200]).max(), float(np.array_equal(again, extract(one)))])
    out["seconds_per_packet"] = np.array([cost["raw"], cost["equalized"]])
    np.savez(cache, **out)


def rf(seed=0):
    return RandomForestClassifier(100, random_state=seed, n_jobs=1)


def xy(F, r, days, cols=COLS, t=range(6)):
    x = np.concatenate([F[k][r][d][:, cols] for k in t for d in days])
    return x, np.repeat(np.arange(len(list(t))), 1000 * len(days))


def ece(p, y, bins=15):
    c, hit = p.max(1), p.argmax(1) == y
    b = np.minimum((c * bins).astype(int), bins - 1)
    return float(sum(abs(c[b == k].mean() - hit[b == k].mean()) * (b == k).mean() for k in range(bins) if (b == k).any()))


def brier(p, y):
    return float(((p - np.eye(p.shape[1])[y]) ** 2).sum(1).mean())


def per_receiver(a):
    """Everything that needs one receiver's models."""
    r, cache = a
    z = np.load(cache); F, E = z["raw"], z["equalized"]; out = {"receiver": RX_IDS[r]}
    x, y = xy(F, r, (0, 1, 2)); xt, yt = xy(F, r, (3,))
    m = rf().fit(x, y); p = m.predict(xt)
    pr, rc, f1, _ = precision_recall_fscore_support(yt, p)
    out["C1"] = dict(accuracy=float((p == yt).mean()), balanced=float(balanced_accuracy_score(yt, p)), macro_f1=float(f1_score(yt, p, average="macro")),
                     precision=pr.tolist(), recall=rc.tolist(), f1=f1.tolist(), confusion=confusion_matrix(yt, p).tolist(),
                     majority=float(DummyClassifier().fit(x, y).score(xt, yt)),
                     logistic=float(make_pipeline(StandardScaler(), LogisticRegression(max_iter=500)).fit(x, y).score(xt, yt)))
    # C2: train on days 1-2, calibrate on day 3, test on day 4
    x2, y2 = xy(F, r, (0, 1)); xv, yv = xy(F, r, (2,)); b = rf().fit(x2, y2)
    out["C2"] = {}
    for k in ("none", "sigmoid", "isotonic"):
        q = (b if k == "none" else CalibratedClassifierCV(FrozenEstimator(b), method=k).fit(xv, yv)).predict_proba(xt)
        out["C2"][k] = dict(brier=brier(q, yt), log_loss=float(log_loss(yt, np.clip(q, 1e-6, 1))), ece=ece(q, yt), accuracy=float((q.argmax(1) == yt).mean()))
    # C3 and C4: each device held out in turn; limit from day 3
    out["C3"], curve = [], []
    for h in range(6):
        kn = [t for t in range(6) if t != h]
        g = rf().fit(*xy(F, r, (0, 1), t=kn)); c = lambda t, d: g.predict_proba(F[t][r][d][:, COLS]).max(1)
        cal = np.concatenate([c(t, 2) for t in kn]); k3 = np.concatenate([c(t, 3) for t in kn]); u = c(h, 3)
        lab, s = np.r_[np.ones(len(u)), np.zeros(len(k3))], -np.r_[u, k3]
        lim = np.quantile(cal, 0.05)
        out["C3"].append(dict(held_out=TX_IDS[h], auroc=float(roc_auc_score(lab, s)), auprc=float(average_precision_score(lab, s)),
                              far=float((u >= lim).mean()), frr=float((k3 < lim).mean())))
        curve.append([[float((u >= t).mean()), float((k3 < t).mean())] for t in np.arange(0.3, 1.0, 0.05)])
    out["C4"] = np.mean(curve, 0).tolist()
    # R1: same receiver, same day (first half trains, second half tests) and other day (C1)
    half = np.arange(1000) < 500
    s = []
    for d in range(4):
        xa, ya = xy(F, r, (d,)); hh = np.tile(half, 6); s.append(float(rf().fit(xa[hh], ya[hh]).score(xa[~hh], ya[~hh])))
    out["R1"] = dict(same_day=float(np.mean(s)), other_day=out["C1"]["accuracy"])
    # R3: train on earlier days only
    out["R3"] = {}
    for tr in ((0,), (0, 1), (0, 1, 2)):
        g = rf().fit(*xy(F, r, tr))
        for d in range(max(tr) + 1, 4):
            out["R3"][f"days1-{max(tr) + 1}_to_day{d + 1}"] = float(g.score(*xy(F, r, (d,))))
    # R2, R4, R5: train on the 11 other receivers (days 1-3), test on this one (day 4)
    rest = [q for q in range(12) if q != r]
    def pooled(G, norm):
        def n(q, d, base):
            v = np.stack([G[t][q][d][:, COLS] for t in range(6)])
            if not norm:
                return v.reshape(-1, len(COLS))
            ref = np.concatenate([G[t][q][base][:, COLS] for t in range(6)])     # unlabelled day-1 packets of that receiver
            return ((v - ref.mean(0)) / (ref.std(0) + 1e-12)).reshape(-1, len(COLS))
        g = rf().fit(np.concatenate([n(q, d, 0) for q in rest for d in range(3)])[::3], np.tile(Y, 33)[::3])
        p = g.predict(n(r, 3, 0)); own = float(rf().fit(np.concatenate([n(r, d, 0) for d in range(3)]), np.tile(Y, 3)).score(n(r, 3, 0), Y))
        return dict(unseen_receiver=float((p == Y).mean()), macro_f1=float(f1_score(Y, p, average="macro")), same_receiver=own)
    out["R2_R5"] = {"raw": pooled(F, False), "raw_normalised": pooled(F, True), "equalized": pooled(E, False), "equalized_normalised": pooled(E, True)}
    # F4: drop one feature or one group, same split as C1
    drop = {n: [c for c in COLS if FEATURE_NAMES[c] != n] for n in NAMES}
    drop["all level features"] = [FEATURE_NAMES.index(n) for n in NAMES if n not in LEVEL]
    drop["phase step"] = [FEATURE_NAMES.index(n) for n in NAMES if "phase" not in n]
    drop["spectral"] = [FEATURE_NAMES.index(n) for n in NAMES if "spectral" not in n]
    drop["none"] = COLS
    out["F4"] = {k: float(RandomForestClassifier(60, random_state=0).fit(*xy(F, r, (0, 1, 2), c)).score(*xy(F, r, (3,), c))) for k, c in drop.items()}
    return out


def pooled_feature_checks(F):
    """F3 distributions, F4 correlation and VIF, F5 stability."""
    G = F[..., COLS]; flat = G.reshape(-1, len(COLS)); out = {}
    q = np.quantile(flat, [0.01, 0.25, 0.5, 0.75, 0.99], 0)
    iqr = q[3] - q[1]; far = (flat < q[1] - 3 * iqr) | (flat > q[3] + 3 * iqr)
    out["F3"] = {n: dict(count=len(flat), missing=int((~np.isfinite(flat[:, i])).sum()), mean=float(flat[:, i].mean()), sd=float(flat[:, i].std()),
                         q01=float(q[0, i]), median=float(q[2, i]), q99=float(q[4, i]), far_outliers=float(far[:, i].mean())) for i, n in enumerate(NAMES)}
    z = np.concatenate([(G[:, r, d] - G[:, r, d].mean((0, 1))) / G[:, r, d].std((0, 1)) for r in range(12) for d in range(4)]).reshape(-1, len(COLS))
    C = np.corrcoef(z.T); inv = np.linalg.pinv(C)
    out["F4_corr"] = dict(names=NAMES, matrix=np.round(C, 3).tolist(), vif=dict(zip(NAMES, np.round(np.diag(inv), 1).tolist())),
                          pairs_above_0_95=[[NAMES[i], NAMES[j]] for i, j in combinations(range(len(NAMES)), 2) if abs(C[i, j]) > 0.95])
    # F5: distance between session means, in units of the pooled within-session spread
    m, s = G.mean(3), np.sqrt(G.var(3).mean((0, 1, 2)))          # tx, rx, day, feature
    d = lambda a, b: float(np.mean(np.abs(a - b) / s))
    out["F5"] = dict(
        same_device_other_day=float(np.mean([d(m[t, r, a], m[t, r, b]) for t in range(6) for r in range(12) for a, b in combinations(range(4), 2)])),
        same_device_other_receiver=float(np.mean([d(m[t, a, k], m[t, b, k]) for t in range(6) for k in range(4) for a, b in combinations(range(12), 2)])),
        other_device_same_receiver_and_day=float(np.mean([d(m[a, r, k], m[b, r, k]) for r in range(12) for k in range(4) for a, b in combinations(range(6), 2)])))
    out["F5_by_feature"] = {n: dict(
        day=float(np.mean([abs(m[t, r, a, i] - m[t, r, b, i]) / s[i] for t in range(6) for r in range(12) for a, b in combinations(range(4), 2)])),
        receiver=float(np.mean([abs(m[t, a, k, i] - m[t, b, k, i]) / s[i] for t in range(6) for k in range(4) for a, b in combinations(range(12), 2)])),
        device=float(np.mean([abs(m[a, r, k, i] - m[b, r, k, i]) / s[i] for r in range(12) for k in range(4) for a, b in combinations(range(6), 2)]))) for i, n in enumerate(NAMES)}
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("--pickle", type=Path, required=True); p.add_argument("--cache", type=Path, required=True)
    p.add_argument("--out", type=Path, default=ROOT / "results/report_experiments/wp1_wp3.json"); p.add_argument("--workers", type=int, default=4); a = p.parse_args()
    prepare(a.pickle, a.cache)
    z = np.load(a.cache)
    out = dict(F2=dict(scalar_vs_batch_max_abs_difference=float(z["check"][0]), repeat_identical=bool(z["check"][1]),
                       feature_table_sha256=hashlib.sha256(z["raw"].tobytes()).hexdigest()),
               R4_seconds_per_packet=dict(zip(("raw", "equalized"), z["seconds_per_packet"].tolist())), **pooled_feature_checks(z["raw"]))
    with ProcessPoolExecutor(a.workers) as ex:
        out["receivers"] = list(ex.map(per_receiver, [(r, a.cache) for r in range(12)]))
    a.out.parent.mkdir(parents=True, exist_ok=True); a.out.write_text(json.dumps(out, indent=1))
