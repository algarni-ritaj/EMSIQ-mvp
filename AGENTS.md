# Working on EMS-Link

## Ground rules

- **Synthetic data only.** Never add real patient data. Keep names clearly fictional.
- **Simulated providers only.** Do not use official logos or imply a partnership.
- **Alerts are deterministic rules.** Do not use AI to create, change or suppress an alert.
- **AI may only reword** the overview, and the output must pass `fact_guard.check`.
- **Alert wording is a consideration** ("Consider…"), never an order ("Give…"). A test enforces this.
- **Minimum necessary data.** Only fields in `merge.build_summary` reach storage or the screens.
- **Audit everything** that reads or changes patient information (`services/audit.record`).
- **Calm UI:** red only for critical alerts, no sounds or flashing, big touch targets (52 px or more), light theme.

## Commands

```bash
pip install -r requirements-dev.txt
python run.py          # http://localhost:8000
pytest                 # tests
ruff check . && ruff format --check .
```

## Where things are

- Rules: `app/services/rules.py`, documented in `docs/risk-rules.md`. Update both together.
- Synthetic records: `app/providers/data/*.json`. Set `"simulate": {"<id>": "offline" | "slow"}` to show outages.
- Screens: `web/js/paramedic.js`, `ed.js` and `supervisor.js`. Use the `html` template from `dom.js` so values are escaped.
