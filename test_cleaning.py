"""Run python -m unittest -v test_cleaning from the repository root.

Set ZIPPTO_ZIP to the official v1.1 archive for offline use. The audit
checks operate on the actual pipeline, with a separate raw-data reference.
"""
import io
import os
import unittest
import urllib.request
import zipfile
from unittest.mock import patch

import pandas as pd
import model


class CleaningTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = os.getenv("ZIPPTO_ZIP")
        if path:
            with open(path, "rb") as source:
                data = source.read()
        else:
            with urllib.request.urlopen(model.URL, timeout=60) as source:
                data = source.read()
        # Reuse the same bytes, keeping the production checksum check.
        with patch.object(model.urllib.request, "urlopen", return_value=io.BytesIO(data)):
            orders, _, cls.audit = model.load()
        cls.orders = orders.set_index("order_id", verify_integrity=True)
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            cls.raw = pd.read_csv(archive.open("orders.csv"))
            cls.stores = pd.read_csv(archive.open("stores.csv")).set_index("store_id")
        cls.unique = cls.raw.drop_duplicates("order_id").set_index("order_id")

    def test_row_balance(self):
        expected = dict(raw=340249, duplicates=3702, unique=336547,
                        tests=900, non_test=335647, cancelled=8661,
                        refund_rows=10005, delivered=316981, post=173726)
        for key, count in expected.items():
            self.assertEqual(self.audit[key], count, key)
        self.assertEqual(len(self.raw), sum(expected[k] for k in
                         ("duplicates", "tests", "cancelled", "refund_rows", "delivered")))
        self.assertEqual(int(self.raw.duplicated().sum()), 1133)
        self.assertEqual(len(self.orders), expected["post"])

    def test_city_lookup(self):
        cities = self.raw.store_id.map(self.stores.city)
        self.assertFalse(cities.isna().any())
        self.assertEqual((cities != self.raw.city).sum(), 102359)
        self.assertEqual(self.audit["city_fixes"], 102359)
        self.assertTrue(self.orders.city.eq(self.orders.store_id.map(self.stores.city)).all())

    def test_local_clock_and_launch_membership(self):
        d = self.unique
        legacy = d.source_system.eq("legacy_pos")
        self.assertEqual(self.raw.source_system.eq("legacy_pos").sum(), 102224)
        self.assertEqual(self.audit["utc"], 102224)
        # Use timezone conversion independently of the model's offset arithmetic.
        utc = pd.to_datetime(d.loc[legacy, "created_at"], utc=True)
        local = pd.concat([utc.dt.tz_convert("Asia/Kolkata").dt.tz_localize(None),
                           pd.to_datetime(d.loc[~legacy, "created_at"])]).reindex(d.index)
        eligible = d.status.eq("DELIVERED") & ~d.is_test & local.ge("2026-09-28")
        self.assertTrue(local[eligible].index.sort_values().equals(self.orders.index.sort_values()))
        times = local.loc[self.orders.index]
        self.assertTrue(times.eq(self.orders.ts).all())
        self.assertTrue(times.dt.hour.between(0, 3).eq(self.orders.band.eq("Night")).all())
        self.assertEqual(self.orders.band.eq("Night").sum(), 29343)

    def test_refund_amounts_and_parent_ids(self):
        d = self.unique
        refunds = d.loc[d.status.eq("REFUNDED") & ~d.is_test, "gmv"].copy()
        self.assertTrue((refunds < 0).all())
        refunds.index = refunds.index.str.removesuffix("-R")
        self.assertTrue(refunds.index.is_unique)
        parents = d.loc[refunds.index]
        self.assertTrue((parents.status.eq("DELIVERED") & ~parents.is_test).all())
        self.assertEqual(self.audit["unmatched"], 0)
        expected = -refunds.reindex(self.orders.index, fill_value=0)
        self.assertTrue(expected.eq(self.orders.refund).all())


if __name__ == "__main__":
    unittest.main()
