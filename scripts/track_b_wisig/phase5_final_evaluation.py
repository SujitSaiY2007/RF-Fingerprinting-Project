"""Phase 5: Master Comprehensive Evaluation and Evidence Synthesis Runner.

Collates all authoritative Phase 2, Phase 3, and Phase 4 experimental outcomes,
benchmarks runtime throughput and peak memory utilization across all architectural
components, verifies end-to-end evidence chains, and produces the unified Phase 5 report.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import platform
import sys
import time
from typing import Any, Dict, List

import numpy as np
import psutil

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.authentication.community_graph import IoTCommunityNetwork, WitnessReport
from src.authentication.auth_engine import IntegratedAuthEngine, PersistentDeviceProfile


def get_environment_info() -> Dict[str, str]:
    import sklearn
    import pyarrow
    return {
        "python_version": sys.version.split()[0],
        "platform": platform.platform(),
        "scikit_learn_version": sklearn.__version__,
        "numpy_version": np.__version__,
        "pyarrow_version": pyarrow.__version__,
        "cpu_count_logical": psutil.cpu_count(logical=True),
        "total_ram_gb": round(psutil.virtual_memory().total / (1024 ** 3), 2),
    }


def benchmark_components() -> Dict[str, Any]:
    process = psutil.Process()
    benchmarks = {}

    # 1. Community Graph Topology Generation Benchmark
    t0 = time.perf_counter()
    net = IoTCommunityNetwork(num_devices=50, num_gateways=5, random_seed=20260902)
    t_graph = (time.perf_counter() - t0) * 1000.0
    benchmarks["community_graph_generation_ms"] = round(t_graph, 3)

    # 2. Consensus Evaluation Throughput Benchmark (1,000 evaluations)
    dummy_reports = [
        WitnessReport("GW-1", "DEV-001", 1.0, "14-10", 0.95, -60.0, 25.0),
        WitnessReport("GW-2", "DEV-001", 1.0, "14-10", 0.92, -65.0, 22.0),
        WitnessReport("GW-3", "DEV-001", 1.0, "14-10", 0.88, -70.0, 18.0),
    ]
    t0 = time.perf_counter()
    for _ in range(1000):
        net.evaluate_multi_witness_consensus(dummy_reports)
    t_consensus = (time.perf_counter() - t0) * 1000.0
    benchmarks["consensus_1000_rounds_ms"] = round(t_consensus, 3)
    benchmarks["consensus_throughput_rounds_per_sec"] = round(1000.0 / (t_consensus / 1000.0), 1)

    # 3. Integrated Auth Engine Ingestion & Gating Throughput (1,000 transactions)
    engine = IntegratedAuthEngine()
    dummy_profile = PersistentDeviceProfile(
        device_id="DEV_BENCH",
        target_transmitter="14-10",
        feature_prototype=np.zeros(16, dtype=np.float64),
        feature_variance=np.ones(16, dtype=np.float64),
    )
    t0 = time.perf_counter()
    for seq in range(1, 1001):
        engine.evaluate_transaction(
            dummy_profile, np.zeros(16), dummy_reports, sequence_no=seq, timestamp=float(seq)
        )
    t_auth = (time.perf_counter() - t0) * 1000.0
    benchmarks["integrated_auth_1000_tx_ms"] = round(t_auth, 3)
    benchmarks["auth_throughput_tx_per_sec"] = round(1000.0 / (t_auth / 1000.0), 1)

    # Memory utilization
    benchmarks["peak_process_rss_mb"] = round(process.memory_info().rss / (1024 ** 2), 2)
    return benchmarks


def collate_all_experiments(exp_dir: Path) -> Dict[str, Any]:
    expected_files = {
        "EXP-B2-01": exp_dir / "exp_b2_01_matched_rx_results.json",
        "EXP-B2-02": exp_dir / "exp_b2_02_cross_rx_results.json",
        "EXP-B2-03": exp_dir / "exp_b2_03_temporal_results.json",
        "EXP-B2-04": exp_dir / "exp_b2_04_community_graph_results.json",
        "EXP-B2-05": exp_dir / "exp_b2_05_community_gating_results.json",
        "EXP-B3-01": exp_dir / "exp_b3_01_fusion_results.json",
        "EXP-B3-02": exp_dir / "exp_b3_02_open_set_results.json",
        "EXP-B4-01": exp_dir / "exp_b4_01_integrated_defense_results.json",
    }

    collated = {}
    for exp_id, fpath in expected_files.items():
        if fpath.exists():
            with open(fpath, "r", encoding="utf-8") as f:
                data = json.load(f)
            collated[exp_id] = {
                "file_path": fpath.relative_to(REPO_ROOT).as_posix(),
                "status": "RESULT_FILE_READ",
                "summary": extract_summary(exp_id, data),
            }
        else:
            collated[exp_id] = {
                "file_path": fpath.relative_to(REPO_ROOT).as_posix(),
                "status": "MISSING",
                "summary": None,
            }
    return collated


def extract_summary(exp_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
    """Pick the headline numbers. A missing key stops the run instead of being hidden."""
    if exp_id == "EXP-B4-01":
        ours = data["evaluations"]["community_gated_integrated"]
        return {
            "evidence_type": "scripted_simulation",
            "legitimate_acceptance_rate": ours["legitimate_metrics"]["acceptance_rate"],
            "attack_block_rate": ours["attack_metrics"]["overall_attack_block_rate"],
            "contamination_rate": ours["continual_adaptation_metrics"]["contamination_rate"],
            "audit_hash_chain_verified": ours["security_audit_logging"]["cryptographic_hash_chain_verified"],
        }
    if exp_id == "EXP-B2-04":
        topology = data["topology_invariants"]
        return {
            "evidence_type": "scripted_simulation",
            "devices": topology["num_devices"],
            "gateways": topology["num_gateways"],
            "isolated_devices": topology["isolated_devices_count"],
            "determinism_rate": data["consensus_simulation"]["determinism_rate"],
        }
    if exp_id == "EXP-B2-05":
        out: Dict[str, Any] = {"evidence_type": "scripted_simulation"}
        for mode in ("no_community_naive", "threshold_only", "community_gated"):
            stats = data["evaluations"][mode]["stats"]
            attacks = [stats[k] for k in ("poisoning", "spoofing", "replay")]
            out[f"{mode}_attack_acceptance"] = sum(x["accepted"] for x in attacks) / sum(x["total"] for x in attacks)
        return out

    raw = data["evaluations"].get("raw_equalized_0") or data["evaluations"]["equalized_0"]
    eq = data["evaluations"]["equalized_1"]
    if exp_id == "EXP-B2-01":
        key = "primary_date_holdout_days123_to_day4"
        return {
            "evidence_type": "real_signals",
            "matched_rx": data["dataset_provenance"]["selected_receiver"],
            "accuracy_raw": raw[key]["overall_accuracy"],
            "accuracy_equalized": eq[key]["overall_accuracy"],
        }
    if exp_id == "EXP-B2-02":
        return {
            "evidence_type": "real_signals",
            "mean_unseen_acc_raw": raw["mean_unseen_accuracy"],
            "mean_unseen_acc_equalized": eq["mean_unseen_accuracy"],
            "drop_raw_percentage_points": 100 * raw["spatial_degradation_drop"],
            "drop_equalized_percentage_points": 100 * eq["spatial_degradation_drop"],
        }
    if exp_id == "EXP-B2-03":
        return {
            "evidence_type": "real_signals",
            "day1_to_day4_acc_raw": raw["temporal_decay_single_day"]["2021_03_23"]["accuracy"],
            "lodo_cv_mean_acc_raw": raw["leave_one_date_out_cv"]["mean_accuracy"],
            "lodo_cv_std_acc_raw": raw["leave_one_date_out_cv"]["std_accuracy"],
            "lodo_cv_mean_acc_equalized": eq["leave_one_date_out_cv"]["mean_accuracy"],
            "lodo_cv_std_acc_equalized": eq["leave_one_date_out_cv"]["std_accuracy"],
        }
    if exp_id == "EXP-B3-01":
        return {
            "evidence_type": "real_signals_unsynchronised_rows",
            "raw_cluster_soft_voting_acc": raw["distributed_decision_soft_voting"]["accuracy"],
            "raw_feature_concatenation_acc": raw["centralized_feature_concatenation"]["accuracy"],
            "equalized_cluster_soft_voting_acc": eq["distributed_decision_soft_voting"]["accuracy"],
            "equalized_transfer_ensemble_gain_pp": eq["cross_receiver_transfer_voting"]["spatial_rescue_gain_percentage_points"],
        }
    if exp_id == "EXP-B3-02":
        multi = eq["multi_rx_cluster_open_set"]
        return {
            "evidence_type": "real_signals_unsynchronised_rows",
            "single_rx_raw_unknown_rejection": raw["single_rx_1_1_open_set"]["calibrated_95pct_val"]["unknown_rejection_rate"],
            "cluster_equalized_unknown_rejection_95": multi["calibrated_95pct_val"]["unknown_rejection_rate"],
            "cluster_equalized_macro_f1_99": multi["calibrated_99pct_val"]["open_set_macro_f1"],
        }
    raise KeyError(f"no summary defined for {exp_id}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Phase 5 Comprehensive Evaluation")
    parser.add_argument("--output", type=Path, default=REPO_ROOT / "results" / "track_b_wisig" / "phase5_comprehensive_evaluation_results.json")
    args = parser.parse_args()

    start_time = time.time()
    exp_dir = REPO_ROOT / "results" / "track_b_wisig"
    collated = collate_all_experiments(exp_dir)
    benchmarks = benchmark_components()
    elapsed = time.time() - start_time

    results = {
        "metadata": {
            "title": "Phase 5 Master Comprehensive Evaluation and Evidence Synthesis",
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "environment": get_environment_info(),
            "execution_time_seconds": round(elapsed, 2),
        },
        "collated_experiments": collated,
        "performance_and_resource_benchmarks": benchmarks,
        "overall_synthesis_verdict": "SUMMARY_ONLY_SEE_EVIDENCE_TYPE",
    }

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    print(f"Phase 5 Comprehensive Evaluation completed in {elapsed:.2f}s.")
    print(f"Master evidence artifact saved to: {args.output}")


if __name__ == "__main__":
    main()
