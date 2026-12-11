"""Regression coverage for the signoff gate, particularly masked corner failures."""
import unittest
from check_physical import CORNERS, ZERO_METRICS, check


def passing_metrics():
    metrics = {k: 0 for k in ZERO_METRICS}
    metrics.update({f"{key}__corner:{corner}": 0
                    for key in ZERO_METRICS[:5] for corner in CORNERS})
    metrics.update({"timing__setup__ws": 4.4, "timing__hold__ws": 0.37,
                    "design__die__area": 55712})
    return metrics


class PhysicalGateTest(unittest.TestCase):
    def test_clean_metrics(self):
        self.assertEqual(check(passing_metrics()), [])

    def test_corner_failure_despite_clean_aggregate(self):
        metrics = passing_metrics()
        metrics["design__max_slew_violation__count__corner:max_ss_125C_3v00"] = 1
        self.assertTrue(check(metrics))

    def test_missing_corner_is_not_a_pass(self):
        metrics = passing_metrics()
        del metrics["design__max_fanout_violation__count__corner:nom_ff_n40C_3v60"]
        self.assertTrue(check(metrics))

    def test_failure_categories(self):
        for name, value in [(key, 1) for key in ZERO_METRICS] + [
            ("timing__setup__ws", -0.1), ("timing__hold__ws", -0.1),
            ("timing__setup__ws", float("nan")),
            ("design__die__area", 111424),
        ]:
            with self.subTest(name=name):
                metrics = passing_metrics()
                metrics[name] = value
                self.assertTrue(check(metrics))


if __name__ == "__main__":
    unittest.main()
