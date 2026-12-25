from pathlib import Path

from scripts.track_b_wisig.phase5_final_evaluation import collate_all_experiments

RESULTS = Path(__file__).resolve().parents[2] / "results" / "track_b_wisig"


def test_every_stored_experiment_has_a_real_summary():
    collated = collate_all_experiments(RESULTS)
    assert len(collated) == 8
    for exp_id, item in collated.items():
        assert item["summary"] and "error" not in item["summary"], exp_id
        assert item["summary"]["evidence_type"]
    assert round(collated["EXP-B2-01"]["summary"]["accuracy_raw"], 4) == 0.9993
    assert round(collated["EXP-B2-05"]["summary"]["no_community_naive_attack_acceptance"], 2) == 0.30
