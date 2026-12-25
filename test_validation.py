import unittest
import pandas as pd
import numpy as np
from validation import validate_trial, bootstrap, backtest


class Validation(unittest.TestCase):
    def setUp(self):
        self.a = pd.DataFrame(dict(customer_id=[1, 2, 3], assigned_at="2026-09-28",
                                   experiment_group=["control", "free_delivery", "control"]))
        self.x = pd.DataFrame(dict(order_id=[1, 2], customer_id=[1, 2], hour=1,
                                   delivery_fee=[25, 0], arm=["control", "free_delivery"],
                                   cm=[-10, -35], fixed=50))

    def test_denominator(self):
        u = validate_trial(self.x, self.a)
        self.assertEqual(u.orders.tolist(), [1, 1, 0])
        self.assertEqual(u.variable.tolist(), [40, 15, 0])

    def test_reject_bad_inputs(self):
        for bad in [pd.concat([self.a, self.a]), self.a.assign(assigned_at="2026-10-01")]:
            with self.assertRaises(ValueError):
                validate_trial(self.x, bad)
        for bad in [self.x.assign(delivery_fee=0), self.x.assign(arm="control")]:
            with self.assertRaises(ValueError):
                validate_trial(bad, self.a)

    def test_constant_groups(self):
        u = validate_trial(self.x, self.a).iloc[:2]
        lift, margin = bootstrap(u, draws=20)
        np.testing.assert_equal(lift, [0, 0])
        np.testing.assert_equal(margin, [-25, -25])

    def test_no_future_information(self):
        y = pd.Series(range(1, 9), index=range(1, 9))
        f = backtest(y)
        self.assertEqual(f.groupby("horizon").size().tolist(), [4, 3, 2, 1])
        self.assertEqual(f.iloc[:4].mean4.tolist(), [2.5]*4)
        y.loc[5:] = 9999
        self.assertEqual(backtest(y).iloc[:4].mean4.tolist(), [2.5]*4)
        with self.assertRaises(ValueError):
            backtest(y.drop(3))
