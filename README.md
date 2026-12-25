# Zippto Night Owl

[Read the CFO memo and full report](REPORT.md) · [SQLite answers](answers.sql)

Python 3.12. Run from the repository root.

```sh
python -m pip install -r requirements.txt
python report.py > regenerated.md
streamlit run app.py
```

The first run downloads the official v1.1 ZIP and verifies its SHA-256. For offline report generation pass a local ZIP as the first argument. Raw data stays out of Git. The app caches the dataset in memory. The filters apply to performance, store detail and the rule-based query tool. Experiment and report always show the complete population.

Follow model.py from timestamps through contribution, experiment.py for user-level uncertainty, and report.py for SQLite inputs, the forecast and report generation. The first six lines of answers.sql cover headline metrics. The last query retains nonbuyers with a left join. The report includes assumptions and AI assistance.

## Verification

Run `python -m unittest -v` from the repository root. Set ZIPPTO_ZIP to the local path of the original archive to run tests or the dashboard offline. Leave it unset for Streamlit Community Cloud. Deploy app.py with Python 3.12 and requirements.txt.

Store detail ranks stores by margin per order. Choose a store, date and hour to see how revenue and costs reconcile. The CSV covers all filtered hours for the selected store and contains aggregates only. A customer's repeat status depends on the selected time window, so do not sum repeat rates across hours.
