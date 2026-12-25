"""Write docs/report_experiments/README.md from the stored result files. No number is typed by hand."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RE = ROOT / "results/report_experiments"
a = json.loads((RE / "wp1_wp3.json").read_text())
R = a["receivers"]
mean = lambda v: sum(v) / len(v)
p = lambda x: f"{100 * x:.1f}%"
av = lambda f: mean([f(r) for r in R])
c2 = lambda k, m: av(lambda r: r["C2"][k][m])
r45 = lambda k, f: p(av(lambda r: r["R2_R5"][k][f]))
f4 = {k: 100 * mean([r["F4"][k] - r["F4"]["none"] for r in R]) for k in R[0]["F4"] if k != "none"}
low, high = min(f4, key=f4.get), max(f4, key=f4.get)
F5 = a["F5"]

ROWS = [
    ("F2", "Same packets, same features?", f"Yes, also after saving and reloading. The scalar and the batch code differ by at most {a['F2']['scalar_vs_batch_max_abs_difference']:.0e}."),
    ("F3", "Missing values and outliers", f"{a['F3']['rms_amplitude']['count']:,} raw packets, {sum(v['missing'] for v in a['F3'].values())} missing values. Largest share of far outliers in one feature: {p(max(v['far_outliers'] for v in a['F3'].values()))}."),
    ("F4", "Do the features repeat each other?", f"{len(a['F4_corr']['pairs_above_0_95'])} pairs correlate above 0.95, all of them signal level features. Removing one feature or group changed accuracy by {f4[low]:+.1f} points ({low}) to {f4[high]:+.1f} points ({high})."),
    ("F5", "Are they stable?", f"Mean shift, in units of the spread within a session: another day {F5['same_device_other_day']:.2f}, another receiver {F5['same_device_other_receiver']:.2f}, another device {F5['other_device_same_receiver_and_day']:.2f}. Changing the receiver moves the features as much as changing the device."),
    ("C1", "Classifiers, days 1 to 3 to day 4", f"Random forest {p(av(lambda r: r['C1']['accuracy']))}, macro F1 {av(lambda r: r['C1']['macro_f1']):.3f}. Logistic regression {p(av(lambda r: r['C1']['logistic']))}. Majority guess {p(av(lambda r: r['C1']['majority']))}."),
    ("C2", "Calibration of probabilities", f"Calibration error: none {c2('none', 'ece'):.3f}, sigmoid {c2('sigmoid', 'ece'):.3f}, isotonic {c2('isotonic', 'ece'):.3f}."),
    ("C3", "Unknown device, one receiver", f"AUROC {av(lambda r: mean([x['auroc'] for x in r['C3']])):.3f}, unknown packets accepted {p(av(lambda r: mean([x['far'] for x in r['C3']])))}, known packets rejected {p(av(lambda r: mean([x['frr'] for x in r['C3']])))}. The limit was set on day 3."),
    ("R1", "Same receiver", f"Same day {p(av(lambda r: r['R1']['same_day']))}, other day {p(av(lambda r: r['R1']['other_day']))}. Lowest receiver on the other day: {p(min(r['R1']['other_day'] for r in R))}."),
    ("R2", "Receiver left out of training", f"{r45('raw', 'unseen_receiver')}, against {r45('raw', 'same_receiver')} at the same receiver (raw signals)."),
    ("R3", "More training days, tested on day 4", f"Day 1 only {p(av(lambda r: r['R3']['days1-1_to_day4']))}, days 1 and 2 {p(av(lambda r: r['R3']['days1-2_to_day4']))}, days 1 to 3 {p(av(lambda r: r['R3']['days1-3_to_day4']))}."),
    ("R4", "Equalised signals", f"Same receiver {r45('equalized', 'same_receiver')}, receiver left out {r45('equalized', 'unseen_receiver')}."),
    ("R5", "Scaling with the new receiver's own day 1 data", f"Receiver left out: raw {r45('raw_normalised', 'unseen_receiver')}, equalised {r45('equalized_normalised', 'unseen_receiver')}."),
]
md = ["# Report experiments: features, classification and receivers", "",
      "Work packages 1 to 3 of the project report, on the official WiSig ManySig file with all 12 receivers.",
      "Values are means over the 12 receivers unless stated. Training and test packets always come from different days,",
      "receivers or devices, except for \"same day\", which trains on the first half of a session and tests on the second.", "",
      "| ID | Question | Result |", "| :-- | :-- | :-- |"] + [f"| {' | '.join(r)} |" for r in ROWS]
files = {k: RE / f"reproduce_{k}.json" for k in "ACD"}
if all(f.exists() for f in files.values()):
    rep = {k: json.loads(f.read_text()) for k, f in files.items()}
    A = [v[0] for k, v in rep["A"].items() if k.endswith("raw")]
    md += ["", "## Beside published numbers", "", "A small neural network built from the description in the WiSig paper. Settings that the papers do not give were",
           "chosen once and not tuned towards the published numbers. This checks our data handling. It is not a ranking.", "",
           "| Setting | Published | Ours |", "| :-- | :-- | :-- |",
           f"| One receiver, same day, raw | above 99% (Hanna et al., 2022) | {p(mean(A))}, lowest receiver {p(min(A))} |",
           f"| All 12 receivers, days 1 to 3 to day 4, raw | 88.4% (Singh et al., arXiv 2605.30364) | {p(rep['C']['all_receivers_raw'][0])} |"]
    md += [f"| Receiver {k.replace('_to_', ' to ')}, equalised | {v['published']:.1f}% (Yang et al., arXiv 2512.16648) | {mean(v['ours']):.1f}% ({min(v['ours']):.1f} to {max(v['ours']):.1f} over {len(v['ours'])} seeds) |" for k, v in rep["D"].items()]
md += ["", "## Run it again", "", "```bash", "pip install -r requirements.txt        # and tensorflow-cpu for the last step only",
       "python scripts/report_experiments/wp1_wp3.py --pickle ManySig.pkl --cache features_all12.npz",
       "for part in A C; do python scripts/report_experiments/reproduce_wisig.py --pickle ManySig.pkl --part $part; done",
       "python scripts/report_experiments/reproduce_wisig.py --pickle ManySig.pkl --part D --seeds 3",
       "python scripts/report_experiments/write_summary.py", "```", "",
       "The SHA-256 of the file is in [`official_file_check.json`](/results/track_b_wisig/official_file_check.json).",
       "Results: [`results/report_experiments/`](/results/report_experiments/).", ""]
(ROOT / "docs/report_experiments/README.md").write_text("\n".join(md))
