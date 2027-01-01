# Demo script (about 4 minutes)

Before recording: start the databases, run `build-data` and `build-graph`, then
start the API and the web app (see the README). Do one full run first. Model
replies are saved, so the recorded run is fast and uses no quota.

Password for every login: `SUPPLY_RISK_DEMO_PASSWORD` in `.env`. Do not show
the `.env` file on screen.

| Time | Do | Say |
|---|---|---|
| 0:00 | Log in as `operations_manager@orvane.example` | A disruption hits a company you may never have heard of |
| 0:20 | Investigations: Supplier, `Eastcliff Substrates`, 21 days, 2024-04-03 | Agents run in parallel; code checks what is missing |
| 1:20 | Open the report | The backup supplier is rejected: it depends on the same sub-supplier |
| 1:50 | Approve | Nothing is acted on without a person |
| 2:00 | Investigations: Port, `Port of Kaohsiung`, 7 days, 2024-07-24 | A closed port needs a new route, not a new supplier |
| 2:40 | Ask: `What is the unit price of KP-1?`, then log in as `logistics_planner@orvane.example` and ask again | The same question, filtered by role before the model sees anything |
| 3:20 | Log in as `administrator@orvane.example`, open the dashboard | Cost, latency and cache hits for every request |
| 3:40 | Show the results table in the README | What helped, and what did not |
