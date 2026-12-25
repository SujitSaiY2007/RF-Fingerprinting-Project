# Report experiments: features, classification and receivers

Work packages 1 to 3 of the project report, on the official WiSig ManySig file with all 12 receivers.
Values are means over the 12 receivers unless stated. Training and test packets always come from different days,
receivers or devices, except for "same day", which trains on the first half of a session and tests on the second.

| ID | Question | Result |
| :-- | :-- | :-- |
| F2 | Same packets, same features? | Yes, also after saving and reloading. The scalar and the batch code differ by at most 6e-17. |
| F3 | Missing values and outliers | 288,000 raw packets, 0 missing values. Largest share of far outliers in one feature: 6.3%. |
| F4 | Do the features repeat each other? | 9 pairs correlate above 0.95, all of them signal level features. Removing one feature or group changed accuracy by -2.6 points (all level features) to +3.3 points (rms_amplitude). |
| F5 | Are they stable? | Mean shift, in units of the spread within a session: another day 0.74, another receiver 3.79, another device 3.42. Changing the receiver moves the features as much as changing the device. |
| C1 | Classifiers, days 1 to 3 to day 4 | Random forest 92.6%, macro F1 0.909. Logistic regression 95.7%. Majority guess 16.7%. |
| C2 | Calibration of probabilities | Calibration error: none 0.154, sigmoid 0.094, isotonic 0.131. |
| C3 | Unknown device, one receiver | AUROC 0.800, unknown packets accepted 42.5%, known packets rejected 17.8%. The limit was set on day 3. |
| R1 | Same receiver | Same day 99.6%, other day 92.6%. Lowest receiver on the other day: 77.5%. |
| R2 | Receiver left out of training | 37.0%, against 92.4% at the same receiver (raw signals). |
| R3 | More training days, tested on day 4 | Day 1 only 78.7%, days 1 and 2 87.1%, days 1 to 3 92.6%. |
| R4 | Equalised signals | Same receiver 93.3%, receiver left out 75.7%. |
| R5 | Scaling with the new receiver's own day 1 data | Receiver left out: raw 37.4%, equalised 79.6%. |

## Beside published numbers

A small neural network built from the description in the WiSig paper. Settings that the papers do not give were
chosen once and not tuned towards the published numbers. This checks our data handling. It is not a ranking.

| Setting | Published | Ours |
| :-- | :-- | :-- |
| One receiver, same day, raw | above 99% (Hanna et al., 2022) | 99.2%, lowest receiver 97.7% |
| All 12 receivers, days 1 to 3 to day 4, raw | 88.4% (Singh et al., arXiv 2605.30364) | 90.1% |
| Receiver 14-7 to 3-19, equalised | 33.3% (Yang et al., arXiv 2512.16648) | 23.9% (23.6 to 24.2 over 2 seeds) |
| Receiver 1-1 to 1-19, equalised | 59.9% (Yang et al., arXiv 2512.16648) | 74.2% (72.5 to 75.9 over 2 seeds) |
| Receiver 2-1 to 18-2, equalised | 21.8% (Yang et al., arXiv 2512.16648) | 35.6% (30.5 to 40.7 over 2 seeds) |
| Receiver 7-7 to 8-8, equalised | 53.5% (Yang et al., arXiv 2512.16648) | 56.8% (54.6 to 59.1 over 2 seeds) |
| Receiver 2-19 to 19-2, equalised | 62.9% (Yang et al., arXiv 2512.16648) | 57.2% (52.0 to 62.4 over 2 seeds) |
| Receiver 20-1 to 7-14, equalised | 72.5% (Yang et al., arXiv 2512.16648) | 70.2% (68.7 to 71.7 over 2 seeds) |

## Run it again

```bash
pip install -r requirements.txt        # and tensorflow-cpu for the last step only
python scripts/report_experiments/wp1_wp3.py --pickle ManySig.pkl --cache features_all12.npz
for part in A C; do python scripts/report_experiments/reproduce_wisig.py --pickle ManySig.pkl --part $part; done
python scripts/report_experiments/reproduce_wisig.py --pickle ManySig.pkl --part D --seeds 3
python scripts/report_experiments/write_summary.py
```

The SHA-256 of the file is in [`official_file_check.json`](/results/track_b_wisig/official_file_check.json).
Results: [`results/report_experiments/`](/results/report_experiments/).
