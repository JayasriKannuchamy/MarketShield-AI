# MarketShield AI
**Marketplace fraud review and incident response · Jayasri**

[Try the live demo](https://marketshield-ai-jayasri.varshasrao06.chatgpt.site) · [Watch the one-minute walkthrough](docs/MarketShield_Demo.mp4) · [Verification record](VERIFICATION.md) · [Setup](START_HERE.txt)

How many more purchases should an analyst review to catch 21 additional fraud cases? In the synthetic test set, lowering the risk cutoff from 50 to 30 adds 29 reviews. Explore the trade-off, then follow a flagged purchase through escalation and resolution.

![Live synthetic transaction monitoring and incident queue](docs/operations.png)

Open **docs/index.html** locally for a browser-only simulation. It resets on reload. The narrated video shows the full FastAPI application with shared state. Use the instructions below for authentication, role enforcement and persistent incident histories.

## Project scope


A local fraud review dashboard with FastAPI authentication, shared SQLite decisions and three permission levels. Built with AI assistance for Jayasri's security engineering portfolio. This independent educational project uses fictional data and has no Mercari affiliation.

## Docker quick start

Extract the ZIP. Open a terminal in the folder containing compose.yaml. Choose either Docker Compose v2 or the Python launcher below. Both use port 8000. Docker Desktop should be running with Linux containers. The first build needs internet.

```sh
docker compose up -d --build --wait
docker compose exec marketshield python accounts.py --reset
```

**Run the second command only for initial setup or deliberate password recovery.** It replaces all demo passwords, restores roles, re-enables accounts and revokes sessions. Record the printed credentials privately. The container keeps them out of startup logs. Visit [MarketShield](http://127.0.0.1:8000), sign in as analyst and open Live SOC. Start replay, investigate an alert and download a report. The initial credentials printed by the non-Docker launcher belong to a separate SQLite database.

```sh
docker compose ps
docker compose logs --tail=40 marketshield
docker compose down
docker compose up -d --wait
```

Normal shutdown preserves the named volume. Do not remove the volume unless you intend to delete all Docker accounts and case history. On restart, reuse the passwords. If the application is unhealthy, inspect the logs, verify port 8000 is available and confirm the Docker project is running. The anonymous /healthz endpoint returns a minimal readiness response.

### Delivery workflow

Keep the hidden .github directory, .dockerignore and .gitignore when adding this project to a repository. The repository root must contain compose.yaml and .github/workflows/verify.yml. Do not commit private/, notes, passwords or downloaded reports. Use a Git client that includes dotfiles. Enable Actions in repository settings if disabled.

1. Branch pushes, pull requests, manual dispatches and Monday scheduled runs verify dependencies, scan Python sources and run security, API and Chromium tests.
2. With checks passing, GitHub builds the multi-stage image and starts the local stack on an isolated runner. The smoke test verifies health, anonymous denial, non-root identity, writable state, login, an alert and incident persistence across restart. Its account reset is for the disposable runner only.
3. Only a pushed version tag such as v4.0.0 publishes the tested image to GitHub Container Registry with the version and commit SHA tags. Configure tag protection and restrict release rights to trusted maintainers. The repository's Actions policy must allow packages:write. No personal access token is required by this workflow.
4. Inspect the Actions run and Packages page before sharing a release. Publishing an image does not host a public website. Package visibility depends on GitHub settings. No deployment to a public server is configured.

### Maintenance and scope

- The runtime is a Python 3.12 slim image with UID 10001, read-only application files, dropped capabilities and a named SQLite volume. Compose publishes on host loopback. Keep the container on the dedicated Compose network. Do not publish the internal port to the internet.
- One documented Bandit B104 exception covers the internal container listener. Docker networking requires reaching the service outside container loopback. The normal Python launcher binds to loopback. CI verifies the effective host port and isolation settings using check_compose.py.
- The Docker build context explicitly allows runtime inputs only. Training data CSV, developer tools, test code and account databases remain outside the image. The synthetic test database is included.
- Weekly Dependabot configuration covers GitHub Actions, Docker and Python. Review any proposed edits and regenerate corresponding lock files from the .in inputs. Python runtime, training and test pins include distribution hashes. Run the tests after any change.
- Run the same local checks with the commands below. Use a separate tooling environment for Bandit and pip-audit. Advisories depend on the service and time of query. The Python audit checks locked Python packages. It does not cover base-image OS packages or prove absence of vulnerabilities.
- The test suite uses the historical synthetic model. The app is intended for local demonstrations. Secrets in a terminal, writable local databases, inline JavaScript and HTTP cookies remain local-demo limitations.

```sh
uv pip compile --generate-hashes --universal requirements.in -o requirements.txt
uv pip compile --generate-hashes --universal testing.in -o testing.txt
uv pip compile --generate-hashes --universal training.in -o training.txt
pipx run --spec bandit==1.9.4 bandit -ll -q server.py stream.py accounts.py build.py practice.py
pipx run --spec pip-audit==2.10.1 pip-audit --disable-pip --no-deps --strict -r requirements.txt
pipx run --spec pip-audit==2.10.1 pip-audit --disable-pip --no-deps --strict -r testing.txt
pipx run --spec pip-audit==2.10.1 pip-audit --disable-pip --no-deps --strict -r training.txt
```

## Start with Python instead of Docker

Extract the entire ZIP into a writable directory. Python 3.12 is recommended. On Windows double-click **Start_Windows.bat**. For macOS or Linux, open a terminal in the project directory and run

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python server.py
```

For manual Windows setup use `py -3 -m venv .venv` followed by `.venv\Scripts\activate.bat` in Command Prompt and the last two commands above. Package installation requires internet on first setup. The running app has no external service dependencies.

**Save the three generated passwords from the terminal privately.** Visit [the local dashboard](http://127.0.0.1:8000) using the same hostname throughout. Keep the terminal running. Stop with Ctrl+C. To restart use the launcher or run `python server.py` inside the activated environment. If port 8000 is busy, stop the previous instance first.

Lost the credentials? Stop the service and run `python server.py --reset` in the activated environment. This rotates all demo credentials, restores default roles, enables both managed users and revokes sessions. Reviews and history remain. Restrict access to the local computer and project directory.

## Live SOC walkthrough

1. Sign in as analyst. Open **Live SOC**, select 1, 2 or 5 seconds per transaction and choose **Start replay**. A single shared server job produces up to 100 simulated events per start. Stop replay ends the batch. Starting again begins another 100 and continues the sequence. Leaving the tab does not stop the server job.
2. In a separate private browser window, sign in as viewer. Both windows see the same server events. The viewer can inspect and download reports but cannot control replay or change a case.
3. Click the newest alert or a queue card. Read the evidence and choose Acknowledge, then Escalate. Add a short fictional investigation note and Resolve. Use Reopen to return a resolved case to Open.
4. Download the auto-generated text report. It includes the model inputs, score, severity, status, UTC timeline, analyst notes and next action. Every incident has a report from creation. Each transition regenerates it in SQLite. Downloaded copies remain snapshots.
5. Use **All reports** to browse the full archive, including resolved cases. Sign in as admin to see operator actions under Access & audit. Restarting stops any running batch and preserves history.

### Data flow

The local FastAPI worker replays records from the bundled synthetic test set and assigns new transaction IDs and UTC arrival times. The first event and every tenth thereafter deliberately sample a high-risk example for reliable demos. Other rows follow a deterministic traversal. Source IDs may repeat. The stream is enriched for alerts, so its alert fraction cannot estimate real fraud prevalence.

The same five model inputs and logistic weights produce the live risk score. Scores below 50 are routine, scores from 50 to below 80 are elevated and scores from 80 are high. The fixed SOC threshold is separate from exploratory settings in Model report. Historical reviews and SOC cases use separate tables and workflows.

Server-sent events deliver changed snapshots roughly every 0.8 seconds while the tab is open. The chart and feed show the most recent 30 events. Counts cover all retained runs. The queue shows up to 100 cases, prioritizing active cases, and the paged archive includes all reports. Notifications are in-app only. The single-worker local demo retains events and notes indefinitely. Use fictional notes only. It does not monitor a real marketplace or contact users.

### Additional API routes

| Route | Role and behavior |
|---|---|
| GET /api/soc and /api/soc/live | All signed-in users, current snapshot and authenticated SSE |
| POST /api/soc/control | Analyst or admin, Start or Pause (stop the current batch), pace in seconds |
| GET /api/incidents | Signed-in users, offset-based archive with one lookahead row |
| GET /api/incidents/{id} | Signed-in users, report and valid next states. Add ?download=true for text |
| PUT /api/incidents/{id} | Analyst or admin, state, version and optional note. Resolution requires a note |

All mutations use the same session and header checks as historical reviews. Concurrent writes require the latest version. Reopen a stale detail view after a conflict. The admin audit log tracks replay controls and incident decisions. The timeline includes the analyst's note.

### Optional migration from Phase 2 or 3

For a clean start, use the ZIP as extracted. To keep your own Phase 2 or 3 reviews, stop both servers, back up the old private folder and copy that folder into a fresh Phase 4 project before first launch. Never overwrite an existing Phase 4 database. The launcher creates missing tables and retains old passwords and roles. Keep the original database private and outside Git.

## Role demonstration

| Initial username | View, simulate, filter and export synthetic rows | Save reviews | Manage access and view history |
|---|---|---|---|
| viewer | Yes | No | No |
| analyst | Yes | Yes | No |
| admin | Yes | Yes | Yes |

1. Sign in as analyst. Click an event ID, compare its risk factors, and choose Escalated. Refresh to confirm persistence.
2. Sign out and sign in as viewer. Filter by Reviewed events. Open the same ID to see the saved outcome without editing controls.
3. Sign in as admin. In Access & audit, inspect the review, change analyst to viewer and save. Sign in as analyst again to verify the restriction. Restore the analyst role afterward.
4. Try Routine and Unusual in Risk simulator. Open Model report and lower 50 to 30. Inspect missed fraud by clicking the count and export the filtered rows. Restore 50.

The two managed usernames are fixed. Their roles can change. Saving access revokes that user's sessions. A previously rendered screen can remain visible until refresh or the next server request. Downloads and data already delivered cannot be recalled. Thresholds and simulations are personal and temporary. Refresh reloads shared decisions and resets the view. Phase 1 browser-only decisions are not imported.

## Architecture and permissions

The browser loads the sign-in page at / and retrieves protected data after authentication. FastAPI checks the session and current role on the server. The bundled SQLite event database supplies model scores. JavaScript displays scores on a 0–100 scale and runs hypothetical simulations locally using the fitted weights.

| Endpoint | Access and behavior |
|---|---|
| POST /api/login | Username and password, issues session cookie |
| POST /api/logout | Revokes current session and clears cookie |
| GET /api/dashboard | All active users, model, events and shared decisions |
| PUT /api/reviews/{event} | Analyst or admin, state and current version, 409 on stale writes |
| GET /api/admin | Admin, account status and latest 100 audit records in UTC |
| PUT /api/users/{name} | Admin, role and active status for analyst or viewer accounts |

Review values are Open, Escalated or Cleared. New reviews start at version zero. The API records the actor from the session. Writes require the X-MarketShield header with value 1. No cross-origin permission is enabled.

- Passwords use scrypt with independent random salts. The service retains session token hashes in private/access.db and uses eight-hour HttpOnly SameSite=Strict cookies.
- After 12 failed attempts in one minute the demo temporarily blocks all login attempts. This shared limit is designed for a single local workspace.
- The dashboard uses fictional data, and all signed-in roles can access the entire test set, including labels. Filters and export operate locally. The audit history tracks sign-ins, failed logins, account changes, initialization and reviews. It is editable by someone with filesystem access.
- Use only on loopback. Local HTTP cookies lack Secure, and the UI uses inline scripts. Before external deployment, add HTTPS, secure cookies, stricter script policy, managed identities, stronger abuse controls, protected audit storage and data minimization. Do not expose this demo with a public tunnel.

## Development and verification

Run from an activated environment with the application dependencies installed. The API and UI tests use temporary accounts and isolated databases. The browser test starts its own loopback server. If Chromium is already installed, set CHROME_BIN to its executable path instead of downloading it.

```sh
python -m pip install --require-hashes -r testing.txt
python test_security.py
python -m playwright install chromium
python test_api.py
python test_ui.py
python practice.py
```

Tests cover authentication, role enforcement, disabled accounts, revoked and expired sessions, concurrent review conflicts, persistence, admin changes, mobile page width, filters, exports, simulator presets and dashboard scores. The simulated scores come from the same fitted model as Phase 1.

Optional retraining requires `python -m pip install -r training.txt` followed by `python build.py` while the server is stopped. This replaces generated events, model and review.db. The separate private database persists, so use a fresh project directory if changing event identities. The server loads the model at startup.

## Measured results

The last ten simulated days contain 154 fraud labels and 1,846 benign purchases. At the exploratory 50/100 cutoff, precision is 85.2%, recall is 63.6%, F1 is 72.9% and the false positive rate is 0.92%. Average precision across thresholds is 0.775. Accuracy alone would be misleading because predicting every purchase as benign already yields 92.3% accuracy.

| Threshold | Reviews | True alerts | False alerts | Missed fraud |
|---:|---:|---:|---:|---:|
| 30 | 144 | 119 | 25 | 35 |
| 50 | 115 | 98 | 17 | 56 |
| 80 | 70 | 62 | 8 | 92 |

A higher cutoff saves analyst time but misses more fraud. No operating threshold has been validated on real users.

## How it works

- **build.py** generates 30 days of fictional purchases with seed 2027. It samples a fraud label and a noisy latent behavior pattern, then draws signals with overlapping distributions. Two test days simulate increased fraud prevalence.
- A scikit-learn logistic regression fits November 1–20. November 21–30 is held out chronologically. The five inputs are log(purchase / typical amount), unfamiliar device, new region, recent password reset and failed sign-in count. IDs, dates and labels never enter the feature vector.
- **model.json** contains coefficients, intercept, average precision and the confusion matrix. Matrix rows are actual benign and fraud, columns are predicted benign and fraud.
- **dashboard.html** contains the UI and JavaScript inference. FastAPI serves the weights and test events after login. For simulations the browser computes 100 times the sigmoid of the intercept plus the weighted inputs. Contributions are in log-odds, not percentage points. The threshold uses full precision.
- **data/events.csv** holds all 6,000 records. **data/review.db** contains the 2,000 test rows and their model scores in the events table.

## Data dictionary

| Field | Meaning |
|---|---|
| event, account | Fictional purchase ID and randomly sampled account alias |
| time | Local timestamp in JST, minute precision |
| jpy, usual | Purchase and simulated historical typical purchase in yen |
| device, region | 1 means unfamiliar device or new region respectively |
| reset | 1 indicates a password reset in the preceding 24 hours |
| failures | Failed sign-ins in the previous hour, 0–6 |
| fraud | Synthetic evaluation label, 1 for fraud |
| split | train or test |
| score | SQLite only, risk estimate from 0 to 1. Dashboard multiplies by 100 |

## Practice SQL

From the extracted project folder run the following with Python 3. The built-in sqlite3 module is enough.

```sh
python practice.py
```

Read **queries.sql** alongside the output. Start with COUNT, then filter with WHERE and summarize each day with GROUP BY. Try changing 0.5 to 0.3 in query 4. The false alert count should increase from 17 to 25.


## GitHub

Commit the extracted project contents with README.md at the repository root. Keep .gitignore and exclude private/, virtual environments, generated credentials and exported reviews. GitHub Pages cannot run the Python backend. Demonstrate locally using the launcher. Explain your own contributions and disclose AI assistance.
