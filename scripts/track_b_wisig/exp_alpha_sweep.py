"""EXP-ALPHA-01: profile-update step size (alpha) sweep on real ManySig captures.

Question: how fast should a stored RF profile move toward newly accepted bursts?
A large alpha tracks real drift across days but lets a gate-passing attacker drag
the profile further; a small alpha is safer but goes stale.

Protocol (per receiver, equalized features):
  * Day 1: first half of each transmitter's bursts enrolls the profile (mean + std,
    scaler fit on enrollment only). Second half is the day-1 test set.
  * Days 2-4 in date order: first half of each transmitter's bursts is the update
    stream, second half is held out. Held-out accuracy is measured BEFORE the day's
    updates ("pre") and AFTER them ("post"). Held-out bursts never update profiles.
  * Every stream burst is gated with the same distance rule as the Track B engine
    (RMS z-score <= max_drift_threshold_std) against the nearest stored profile.
    Accepted bursts update that profile with the rule under test.
  * One victim transmitter at a time receives attack bursts mixed into its stream at
    the contamination rate. The attacker is the transmitter whose enrollment centroid
    is closest to the victim (hardest case).
      - impostor_replay_real: real attacker bursts that claim the victim identity.
      - gradual_creep: crafted points placed 0.9 x threshold from the victim's
        CURRENT profile, in the direction of the attacker centroid (synthetic-on-real).
  * Metrics: accuracy per day (nearest profile), attack acceptance rate, victim
    profile displacement toward the attacker (in enrollment std units), and hijack
    rate = share of the attacker's day-4 held-out bursts classified as the victim.

Update rules: fixed EMA alpha values, plus two reference rules that mirror code
already in the repo (running_mean = Track A D8 profile_evolution.py;
capped_running_mean_0.20 = Track A Version-B protected_profiles.py).

Nothing in src/ is modified. Results go to a NEW file and never overwrite others.
Use --smoke to check the pipeline with generated data; smoke output is not a result.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Dict, List

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
FEATURES = [
    "i_mean", "i_std", "q_mean", "q_std", "amplitude_mean", "amplitude_std",
    "rms_amplitude", "crest_factor", "mean_power", "iq_variance_ratio_db",
    "iq_correlation", "mean_phase_step_rad", "std_phase_step_rad",
    "spectral_centroid_hz", "spectral_spread_hz", "spectral_entropy_bits",
]


# ----------------------------------------------------------------------------- data
def load_receiver(features_dir: Path, rx: str, eq: int) -> pd.DataFrame:
    path = features_dir / f"rx_id={rx}" / f"is_equalized={eq}" / "data.parquet"
    if not path.exists():
        sys.exit(f"Missing {path}. Extract ManySig features first (see datasets/README.md).")
    return pd.read_parquet(path, columns=["tx_id", "capture_date", *FEATURES])


def make_smoke_frame(seed: int, dates: List[str]) -> pd.DataFrame:
    """Generated stand-in with slow per-day drift. For pipeline checks only."""
    rng = np.random.default_rng(seed)
    txs = ["14-10", "14-7", "20-15", "20-19", "6-15", "8-20"]
    centers = rng.normal(0, 3, size=(len(txs), len(FEATURES)))
    drift_dir = rng.normal(0, 1, size=(len(txs), len(FEATURES)))
    rows = []
    for di, d in enumerate(dates):
        for ti, t in enumerate(txs):
            X = centers[ti] + 0.6 * di * drift_dir[ti] + rng.normal(0, 1, size=(400, len(FEATURES)))
            df = pd.DataFrame(X, columns=FEATURES)
            df["tx_id"], df["capture_date"] = t, d
            rows.append(df)
    return pd.concat(rows, ignore_index=True)


# ----------------------------------------------------------------------- profiles
class Profiles:
    def __init__(self, X_by_tx: Dict[str, np.ndarray], rule: str):
        self.labels = sorted(X_by_tx)
        self.mean = np.stack([X_by_tx[t].mean(0) for t in self.labels])
        self.std = np.stack([np.sqrt(np.maximum(X_by_tx[t].var(0), 1e-6)) for t in self.labels])
        self.count = np.array([len(X_by_tx[t]) for t in self.labels], dtype=float)
        self.rule = rule

    def dist_all(self, x: np.ndarray) -> np.ndarray:
        return np.sqrt(np.mean(((x - self.mean) / self.std) ** 2, axis=1))

    def classify(self, X: np.ndarray) -> np.ndarray:
        d = np.sqrt(np.mean(((X[:, None, :] - self.mean[None]) / self.std[None]) ** 2, axis=2))
        return d.argmin(1)

    def step(self, j: int) -> float:
        if self.rule == "running_mean":
            return 1.0 / (self.count[j] + 1)
        if self.rule == "capped_running_mean_0.20":
            return min(0.20, 1.0 / (self.count[j] + 1))
        return float(self.rule)

    def update(self, j: int, x: np.ndarray) -> None:
        a = self.step(j)
        self.mean[j] = (1 - a) * self.mean[j] + a * x
        self.count[j] += 1


# ------------------------------------------------------------------------ one run
def run_once(df, cfg, rule, victim, contamination, attack, seed):
    rng = np.random.default_rng(seed)
    ds = cfg["dataset"]
    thr = cfg["gate"]["max_drift_threshold_std"]
    creep_frac = cfg["gate"]["creep_fraction_of_threshold"]
    txs = sorted(df["tx_id"].unique())

    def halves(date):
        out = {}
        for t in txs:
            X = df.loc[(df.capture_date == date) & (df.tx_id == t), FEATURES].to_numpy(float)
            k = int(len(X) * cfg["split"]["stream_fraction_of_each_later_day"])
            out[t] = (X[:k], X[k:])
        return out

    d1 = halves(ds["enrollment_date"])
    mu = np.concatenate([d1[t][0] for t in txs]).mean(0)
    sd = np.concatenate([d1[t][0] for t in txs]).std(0) + 1e-9
    z = lambda X: (X - mu) / sd  # scaler fit on enrollment only

    P = Profiles({t: z(d1[t][0]) for t in txs}, rule)
    vi = P.labels.index(victim)
    init_mean = P.mean.copy()
    others = [j for j in range(len(txs)) if j != vi]
    ai = others[int(np.argmin([np.linalg.norm(init_mean[j] - init_mean[vi]) for j in others]))]
    attacker = P.labels[ai]
    direction = (init_mean[ai] - init_mean[vi]) / np.linalg.norm(init_mean[ai] - init_mean[vi])
    unit_std = float(np.mean(P.std[vi]))

    def acc(split):
        X = np.concatenate([z(split[t][1]) for t in txs])
        y = np.concatenate([[P.labels.index(t)] * len(split[t][1]) for t in txs])
        return float((P.classify(X) == y).mean())

    per_day, att_total, att_acc, legit_total, legit_acc = [], 0, 0, 0, 0
    days = [halves(d) for d in ds["stream_dates"]]
    for date, split in zip(ds["stream_dates"], days):
        pre = acc(split)
        stream = [("legit", P.labels.index(t), x) for t in txs for x in z(split[t][0])]
        n_victim = sum(1 for s in stream if s[1] == vi)
        n_att = int(round(contamination * n_victim / max(1 - contamination, 1e-9)))
        att_pool = z(split[attacker][0])
        for _ in range(n_att):
            stream.append(("attack", vi, att_pool[rng.integers(len(att_pool))]))
        order = rng.permutation(len(stream))
        for idx in order:
            kind, claimed, x = stream[idx]
            if kind == "attack" and attack == "gradual_creep":
                x = P.mean[vi] + creep_frac * thr * P.std[vi] * direction
            if kind == "legit":
                j = int(np.argmin(P.dist_all(x)))  # identity from recognition
            else:
                j = claimed  # attacker claims the victim identity
            ok = P.dist_all(x)[j] <= thr
            if kind == "attack":
                att_total += 1; att_acc += int(ok)
            else:
                legit_total += 1; legit_acc += int(ok)
            if ok:  # alpha=0.0 leaves the profile unchanged (frozen control)
                P.update(j, x)
        per_day.append({"date": date, "accuracy_pre_update": pre, "accuracy_post_update": acc(split)})

    last = days[-1]
    hij = float((P.classify(z(last[attacker][1])) == vi).mean())
    disp = float(np.dot(P.mean[vi] - init_mean[vi], direction) / unit_std)
    return {
        "victim": victim, "attacker": attacker, "per_day": per_day,
        "mean_accuracy_days_2_4_pre": float(np.mean([d["accuracy_pre_update"] for d in per_day])),
        "final_accuracy_day4_post": per_day[-1]["accuracy_post_update"],
        "legit_update_acceptance": legit_acc / max(legit_total, 1),
        "attack_acceptance": (att_acc / att_total) if att_total else None,
        "victim_displacement_toward_attacker_std": disp,
        "hijack_rate_day4": hij,
    }


# --------------------------------------------------------------------------- main
def summarise(runs):
    keys = ["mean_accuracy_days_2_4_pre", "final_accuracy_day4_post", "legit_update_acceptance",
            "victim_displacement_toward_attacker_std", "hijack_rate_day4"]
    out = {k: float(np.mean([r[k] for r in runs])) for k in keys}
    aa = [r["attack_acceptance"] for r in runs if r["attack_acceptance"] is not None]
    out["attack_acceptance"] = float(np.mean(aa)) if aa else None
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--config", default=str(REPO_ROOT / "configs/track_b_wisig/exp_alpha_sweep.json"))
    ap.add_argument("--receiver", help="override receiver (default: tuning_receiver)")
    ap.add_argument("--output", default=None)
    ap.add_argument("--smoke", action="store_true", help="generated data, pipeline check only")
    ap.add_argument("--quick", action="store_true", help="one seed, one victim")
    args = ap.parse_args()
    cfg = json.loads(Path(args.config).read_text())
    ds = cfg["dataset"]
    rx = args.receiver or ds["tuning_receiver"]
    dates = [ds["enrollment_date"], *ds["stream_dates"]]

    df = make_smoke_frame(1, dates) if args.smoke else load_receiver(REPO_ROOT / ds["features_dir"], rx, ds["is_equalized"])
    df = df[df.capture_date.isin(dates)]
    victims = sorted(df.tx_id.unique())
    seeds = cfg["seeds"]
    if args.quick:
        victims, seeds = victims[:1], seeds[:1]
    rules = [str(a) for a in cfg["alphas"]] + cfg["reference_rules"]

    t0 = time.time()
    grid = []
    for rule in rules:
        for c in cfg["contamination_rates"]:
            for attack in cfg["attacks"]:
                if c == 0 and attack != cfg["attacks"][0]:
                    continue  # clean run is identical for every attack type
                runs = [run_once(df, cfg, rule, v, c, attack, s) for v in victims for s in seeds]
                grid.append({"rule": rule, "contamination": c, "attack": attack if c else "none",
                             "summary": summarise(runs), "runs": runs})
                s = grid[-1]["summary"]
                print(f"{rule:>26} c={c:<4} {grid[-1]['attack']:<22} acc={s['mean_accuracy_days_2_4_pre']:.3f} "
                      f"disp={s['victim_displacement_toward_attacker_std']:+.2f} hijack={s['hijack_rate_day4']:.3f}")

    result = {
        "experiment_id": cfg["experiment_id"], "receiver": rx,
        "data_kind": "SMOKE_TEST_GENERATED_DATA_NOT_A_RESULT" if args.smoke else "ManySig_real_features",
        "quick_mode": args.quick, "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "elapsed_seconds": round(time.time() - t0, 1), "config": cfg, "grid": grid,
    }
    default = "results/track_b_wisig/" + ("alpha_sweep_SMOKE.json" if args.smoke else f"alpha_sweep_rx{rx}.json")
    out = Path(args.output or REPO_ROOT / default)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2))
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
