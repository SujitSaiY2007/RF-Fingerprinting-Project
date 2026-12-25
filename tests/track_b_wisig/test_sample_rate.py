import inspect

import numpy as np

from src.track_b_wisig.feature_extraction import ManySigFeatureExtractor  # noqa: F401 (import check)
from src.track_b_wisig.rf_features import DEFAULT_SAMPLE_RATE_HZ, extract_burst_features_batch


def test_default_rate_is_the_wisig_capture_rate():
    assert DEFAULT_SAMPLE_RATE_HZ == 25e6
    assert inspect.signature(extract_burst_features_batch).parameters["sample_rate_hz"].default == 25e6


def test_rate_only_scales_the_frequency_features():
    x = np.random.default_rng(0).normal(size=(4, 256, 2)).astype(np.float32)
    a, b = extract_burst_features_batch(x, 20e6), extract_burst_features_batch(x)
    for name in a if isinstance(a, dict) else range(a.shape[1]):
        ca, cb = (a[name], b[name]) if isinstance(a, dict) else (a[:, name], b[:, name])
        assert np.allclose(ca, cb, rtol=1e-4) or np.allclose(ca * 1.25, cb, rtol=1e-4), name
