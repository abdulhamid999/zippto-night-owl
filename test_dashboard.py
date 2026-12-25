"""Run python -m unittest test_dashboard from the repository root."""
import unittest
from streamlit.testing.v1 import AppTest


class Dashboard(unittest.TestCase):
    def test_filter_and_drill(self):
        app = AppTest.from_file('app.py', default_timeout=75).run()
        self.assertFalse(app.exception, app.exception)
        self.assertEqual(app.metric[0].value, '173,726')
        app.multiselect(key='band').select('Night').run()
        self.assertEqual(app.metric[0].value, '29,343')
        self.assertEqual(app.metric[4].value, '85.7%')
        self.assertEqual(len(app.dataframe[1].value), 16)
        app.multiselect(key='city').select('Hyderabad').run()
        self.assertEqual(app.metric[0].value, '5,061')
        app.multiselect(key='week').select(8)
        app.multiselect(key='arm').select('control').run()
        self.assertFalse(app.exception, app.exception)
        self.assertEqual(app.metric[0].value, '287')
        self.assertEqual(app.dataframe[1].value.Orders.sum(), 287)
        app.selectbox(key='store').select_index(1).run()
        app.selectbox(key='date').select_index(1).run()
        app.selectbox(key='hour').select_index(0).run()
        self.assertFalse(app.exception, app.exception)
        store = app.selectbox(key='store').value
        self.assertEqual(app.dataframe[1].value.loc[store,'Orders'],
                         app.dataframe[2].value.Orders.sum())
        hours = app.dataframe[3].value
        self.assertTrue(hours.index.isin(range(4)).all())
        self.assertEqual(hours.Orders.sum(), app.dataframe[2].value.iloc[1].Orders)
        app.sidebar.button[0].click().run()
        self.assertFalse(app.exception, app.exception)
        self.assertEqual(app.metric[0].value, '173,726')
