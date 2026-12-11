# Profile-update alpha: what is used, and the planned sweep

## What the code uses today (no tuning was done)
| Where | Rule | Value |
| :-- | :-- | :-- |
| `src/authentication/auth_engine.py:84`, `community_gating.py:40` (Track B) | EMA, `(1-a)*proto + a*x` | `learning_rate = 0.05` |
| `configs/track_b_wisig/exp_b2_05_community_gating.json:24`, `exp_b4_01_integrated_defense.json:27` | same, simulations | `0.05` |
| `src/track_a_smorffi/protected_profiles.py:74` (Version B) | `min(max_update_step, 1/(n+1))` | cap `0.20` (`configs/.../d8_profile_policies.json`) |
| `src/track_a_smorffi/profile_evolution.py:55-65` (D8) | plain running mean, step `1/(n+1)` | no alpha |

The only written mention is `PHASE_4_AUDIT.md:29` ("EMA, alpha=0.05"), which states the value without a reason.
No sweep, sensitivity run or citation exists. Track B 0.05 and Track A 0.20 are also inconsistent with each other.
The Track B 0.05 results come from synthetic simulations, so they say nothing about real drift.

## Planned sweep (EXP-ALPHA-01)
Run `python scripts/track_b_wisig/exp_alpha_sweep.py` (config: `configs/track_b_wisig/exp_alpha_sweep.json`).
Needs the ManySig feature parquet files (`datasets/features/manysig/rx_id=1-1/is_equalized=1/data.parquet`, plus `2-1` to confirm). SMoRFFI is not needed.
Alphas 0, 0.01, 0.02, 0.05, 0.1, 0.2 plus the two Track A rules, contamination 0/5/10/20 %, two attacks (real impostor bursts; gradual creep at 0.9 x gate), 3 seeds, every transmitter as victim.
Outputs: accuracy on days 2-4, attack acceptance, victim profile displacement, hijack rate. Alpha is picked on receiver 1-1 and confirmed unchanged on 2-1.
`--smoke` runs the pipeline on generated data (not a result); `--quick` runs one victim and one seed.
