"""Run python -m unittest -v test_economics. Set ZIPPTO_ZIP for offline use."""
import io
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch
import urllib.request
import zipfile

import numpy as np
import pandas as pd

import model
from report import answers


class Economics(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = os.getenv("ZIPPTO_ZIP")
        if path:
            cls.data = Path(path).read_bytes()
        else:
            with urllib.request.urlopen(model.URL, timeout=60) as response:
                cls.data = response.read()
        with zipfile.ZipFile(io.BytesIO(cls.data)) as z:
            def csv(name):
                return pd.read_csv(z.open(name + ".csv"))
            raw = csv("orders")
            stores = csv("stores")
            rates = csv("cost_rider_by_hour").set_index("hour")
            cls.assignment = csv("experiment_assignment")
            cost = json.loads(z.read("cost_sheet.json"))
        cls.x, a, audit = cls.run_model()
        cls.results = answers(cls.x, a, audit).set_index("Q").Result.to_dict()
        cls.audit = audit
        cls.fee = cost["night_store_cost_per_store_per_night_inr"]
        cls.enabled = stores[stores.night_enabled].set_index("store_id").city
        cls.utc = int(raw.source_system.eq("legacy_pos").sum())
        cls.duplicates = len(raw) - raw.order_id.nunique()
        rows = raw.drop_duplicates("order_id", keep="last").set_index("order_id")
        rows = rows[~rows.is_test]
        refunds = rows.loc[rows.status.eq("REFUNDED"), "gmv"].copy()
        refunds.index = refunds.index.str.removesuffix("-R")
        d = rows[rows.status.eq("DELIVERED")].copy()
        cls.delivered = len(d)
        # Interpret naive app times as IST and offset-bearing times as instants.
        clock = d.created_at.where(d.source_system.ne("app"), d.created_at + "+05:30")
        local = pd.to_datetime(clock, format="mixed", utc=True).dt.tz_convert("Asia/Kolkata")
        d = d[local >= pd.Timestamp("2026-09-28", tz="Asia/Kolkata")].copy()
        d["hour"] = local.dt.hour
        d["city"] = d.store_id.map(stores.set_index("store_id").city)
        d["credit"] = refunds.reindex(d.index, fill_value=0)
        d["variable"] = ((d.gmv - d.discount) * cost["gross_margin_on_goods"]
                         + d.delivery_fee - cost["packaging_cost_per_order"]
                         - d.hour.map(rates.rider_cost_per_order))
        cls.d = d
        cls.n = d[d.hour < 4]

    @classmethod
    def run_model(cls):
        with patch.object(model.urllib.request, "urlopen", return_value=io.BytesIO(cls.data)):
            return model.load()

    def test_all_twelve(self):
        d, n = self.d, self.n
        net = (d.gmv + d.credit).groupby(d.city).sum().sort_values(ascending=False)
        fixed = self.enabled.value_counts() * 56 * self.fee
        by_city = n.groupby("city").variable
        margins = (by_city.sum() - fixed) / by_city.size()
        repeat = n.customer_id.value_counts().ge(2).mean()
        counts = n.customer_id.value_counts()
        users = self.assignment
        rates = users.customer_id.map(counts).fillna(0).groupby(users.experiment_group).mean()
        expected = {
            1: [[self.delivered]], 2: list(net.items()), 3: [[100*len(n)/len(d)]],
            7: [[margins.idxmin(), margins.min()]], 8: [[100*repeat]],
            10: [[self.duplicates]], 11: [[self.utc]],
            12: [[k, v, 100*(v/rates["control"]-1)] for k, v in rates.items()]
        }
        for band, subset, bill in [("Day", d[d.hour >= 4], 0), ("Night", n, fixed.sum())]:
            values = {4: subset.gmv.mean(),
                      5: 100*(subset.delivered_minutes <= subset.promised_minutes).mean(),
                      6: (subset.variable.sum()-bill)/len(subset),
                      9: -100*subset.credit.sum()/subset.gmv.sum()}
            for q, value in values.items():
                expected.setdefault(q, []).append([band, value])
        self.assertEqual(set(self.results), set(range(1, 13)))
        for q, rows in expected.items():
            with self.subTest(question=q):
                actual = [r.split(" · ") for r in self.results[q].split("<br>")]
                if q != 2:
                    actual.sort()
                self.assertEqual(len(actual), len(rows))
                for got, want in zip(actual, rows):
                    self.assertEqual(len(got), len(want))
                    for j, (v, target) in enumerate(zip(got, want)):
                        if isinstance(target, str):
                            self.assertEqual(v, target)
                        else:
                            places = 2 if q in (2, 4) else 6 if (q,j)==(12,1) else 3
                            self.assertAlmostEqual(float(v), target, delta=.500001*10**-places)

    def test_calendar(self):
        self.assertTrue(self.x.loc[self.x.hour >= 4, "fixed"].eq(0).all())
        bills = self.x[self.x.hour < 4].groupby(["store_id","date"]).fixed.sum()
        dates = pd.date_range("2026-09-28", periods=56)
        calendar = bills.reindex(pd.MultiIndex.from_product([self.enabled.index, dates]))
        self.assertEqual(len(calendar), 896)
        self.assertEqual(self.audit["empty_nights"], 0)
        np.testing.assert_allclose(calendar, self.fee)
        self.assertAlmostEqual(calendar.sum(), 2060800)

    def test_empty_night(self):
        # Remove one store-night and linked refunds in memory after archive verification.
        night = self.x[self.x.hour < 4]
        store, date = night.iloc[0][["store_id", "date"]]
        ids = night[(night.store_id == store) & (night.date == date)].order_id
        reader = pd.read_csv

        def omit(source, **kwargs):
            rows = reader(source, **kwargs)
            if "order_id" in rows:
                return rows[~rows.order_id.str.removesuffix("-R").isin(ids)].copy()
            return rows

        with patch.object(pd, "read_csv", side_effect=omit):
            changed, _, audit = self.run_model()
        self.assertEqual(audit["empty_nights"], 1)
        self.assertEqual(len(changed), len(self.x)-len(ids))
        self.assertAlmostEqual(changed.fixed.sum(), 2060800)
        bills = changed[changed.hour < 4].groupby(["store_id","week"]).fixed.sum()
        self.assertEqual(len(bills), 16*8)
        np.testing.assert_allclose(bills, 7*self.fee)
        self.assertAlmostEqual(changed.cm.sum(), self.d.variable.sum()
                               - self.d.loc[ids].variable.sum() - 2060800, places=5)
