# Repository audit, 25 December 2026

What was checked, what was wrong, and what changed. Every repair has a test in `tests/`.

## Faults found and repaired

| # | Fault | Effect | Repair | Test |
| :-- | :-- | :-- | :-- | :-- |
| 1 | The replay check saved the sequence number before the final decision | One rejected packet with a very high number locked out the real device | The number is saved only after acceptance | `test_rejected_packet_does_not_lock_out_the_device` |
| 2 | The vote counted reports, not gateways | One gateway could vote twice | Only distinct gateways count; duplicates are held | `test_one_gateway_cannot_vote_twice` |
| 3 | The audit check ignored the links between entries | Deleted or edited entries passed as valid | `verify_audit_chain` checks hash, position, link and, when given, the stored head | `test_audit_check_finds_...` |
| 4 | ManySig was processed at 20 MHz | Two frequency features were 0.8 times their true value | Default is 25 MHz, the rate in the WiSig paper | `test_sample_rate.py` |
| 5 | Feature extraction only ran on Windows | Nobody else could reproduce the features | Memory is read with `psutil` | `extract_features.py --help` on Linux |
| 6 | The Phase 5 summary hid missing keys | Five of eight summaries were empty | Correct keys; a missing key now stops the run | `test_phase5_collation.py` |

## Faults still open in the older engine

`src/authentication/auth_engine.py` is kept as the software used for EXP-B4-01. It still has these limits:

- The 3-sigma drift limit is measured from the profile as it moves. An attacker who
  moves it in small steps is not stopped by this check.
- The witness confidence passed to the engine is an input. The engine does not compute
  it from signals.
- The replay check finds repeated reports and exact copies. It cannot find a signal
  that was recorded and sent again.
- The 60% agreement level and the 0.65 to 0.70 confidence levels were chosen by hand.

## What each result can support

| Result | Evidence type | Can support |
| :-- | :-- | :-- |
| EXP-B2-01, B2-02, B2-03 | Real recorded signals | Recognition accuracy on ManySig, with the limits in [DATA_LIMITATIONS.md](datasets/DATA_LIMITATIONS.md) |
| EXP-B3-01, B3-02 | Real signals, but packets from different receivers are paired by row number | An upper-level check of voting only. The rows are not synchronised between receivers, so these are not observations of one packet by several receivers |
| EXP-B2-04, B2-05, B4-01 | Scripted simulation | That the decision code follows its rules. Not security |
| Track A | Real signals; attacks are derived from them | See `status/PROJECT_STATE.md` |

Stored result files were not edited. They were made before the repairs, with 20 MHz.
Random Forest splits depend on the order of values, so scaling two features does not
change what the model can learn.
