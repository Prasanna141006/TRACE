# TRACE

**The Intelligent Lost & Found Network**  
Every lost item leaves a trail.

TRACE includes a React dashboard with Firebase sign-in, private lost and found reports for Ameerpet Metro Station, a FastAPI service, and a single-container production build.

## Local development

Use Node.js 24 LTS (24.12 or newer), npm, and Python 3.12. From the repository root on Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements-dev.txt
npm.cmd --prefix frontend ci
```

In a backend terminal:

```powershell
Set-Location backend
..\.venv\Scripts\python.exe -m app --reload
```

In a second terminal from the repository root:

```powershell
npm.cmd --prefix frontend run dev
```

Open <http://localhost:5173>. Vite forwards `/api`, `/health`, and `/ready` to FastAPI at `http://127.0.0.1:8000`. Open <http://127.0.0.1:8000/docs> for API documentation. On macOS or Linux, use `python3.12` to create the environment, `.venv/bin/python` (or `../.venv/bin/python` from `backend/`) to run Python, and `npm` in place of `npm.cmd`.

Copy `.env.example` to `.env` in the repository root and fill in the Web SDK values for **TRACE Web** in Firebase project `trace-9316d`. The required Web values are the API key, auth domain, project ID, and app ID. The backend's `TRACE_FIREBASE_PROJECT_ID` must match the frontend. Restart Vite and FastAPI after changing these values. The service-status page and system API are available before sign-in is configured.

Vite normally proxies API requests. To access FastAPI directly from another development origin, set `VITE_API_ORIGIN` and add the frontend's exact origin to `TRACE_CORS_ORIGINS`. Treat `VITE_` variables as public build inputs. Keep private credentials out of `.env.example`, frontend configuration, and source control.

## Firebase

- Enable Email/Password and Phone in Firebase Authentication. For live phone sign-in, authorize the hosted domain, link Cloud Billing, and allow your target country in the SMS region policy. Set up a fictional test number in the Firebase Console if you want to exercise the live project without sending an actual SMS. Firebase handles reCAPTCHA through its Web SDK. [Firebase phone authentication](https://firebase.google.com/docs/auth/web/phone-auth)
- Use the Cloud Run runtime service account with Application Default Credentials. Give it the permissions needed to read account status (revocation and disabled-user checks) and the Firestore access required by your application. For live local admin tests, use appropriately configured ADC, such as service account impersonation. [Firebase Admin setup](https://firebase.google.com/docs/admin/setup)
- The Web SDK initializes Firestore, and Firestore access for TRACE is designed to go through authorized backend services. `firestore.rules` denies direct client reads and writes. Review and release the rules to the default database in `trace-9316d` via your normal Firebase deployment process before enabling live clients. The Admin SDK bypasses these rules, so the server enforces document ownership. [Firestore security rules](https://firebase.google.com/docs/firestore/security/get-started)

### Local authentication tests

The browser tests use a dedicated `demo-trace` project. In one terminal from the repository root, run:

```powershell
npx firebase-tools emulators:start --only auth,firestore --project demo-trace
```

In a second terminal from the root, point FastAPI at the demo Auth emulator:

```powershell
$env:TRACE_ENVIRONMENT = 'development'
$env:TRACE_FIREBASE_PROJECT_ID = 'demo-trace'
$env:FIREBASE_AUTH_EMULATOR_HOST = '127.0.0.1:9099'
$env:FIRESTORE_EMULATOR_HOST = '127.0.0.1:8081'
Set-Location backend
..\.venv\Scripts\python.exe -m app
```

In a third terminal from the root, install the test browser and run the tests:

```powershell
npm.cmd --prefix frontend exec -- playwright install chromium
npm.cmd --prefix frontend run test:e2e
```

Playwright starts a separate Vite server on port 5174 and injects demo configuration. The Firestore emulator requires a supported Java runtime. To run the normal Vite app against emulators, set both project IDs to `demo-trace`, use `demo-api-key` as the Web API key, `localhost` as the auth domain, `1:123456789:web:trace` as the app ID, and set `VITE_FIREBASE_AUTH_EMULATOR_URL=http://127.0.0.1:9099`. The backend must use the Auth and Firestore emulator hosts shown above. Reporting uses Firestore through FastAPI. The production backend rejects emulator settings.

## Reporting

Sign in and choose **Report a lost item** or **Report a found item** from Overview. Each form uses Ameerpet station levels and zones and takes the approximate time in IST. **My reports** shows your submissions newest first. Open a report to resolve or reopen it. Retrying an unchanged submission after a connection error returns the existing record if it was already saved.

For live reporting, apply the composite index in `firestore.indexes.json` to the default Firestore database and let it finish building before using **My reports**. Keep Firestore's client rules restricted to backend access and grant the runtime service account the Firestore permissions needed to read and write reports.

Photos are optional. To enable them, provision a private bucket and set `TRACE_REPORT_PHOTOS_BUCKET` to its bucket name. For a Firebase Storage bucket, the project must be on Blaze. Enable public access prevention and uniform bucket-level access, apply the checked-in Firebase Storage client rules if the bucket is Firebase-managed, and give the backend service account object read and create permissions on that bucket. FastAPI checks report ownership before serving a photograph and re-encodes uploads to strip embedded location metadata. If an object upload succeeds before an ambiguous database failure, retry the unchanged report to reuse the object. An abandoned upload in that situation may leave a private unreferenced object. [Firebase Storage billing](https://firebase.google.com/docs/storage/faqs-storage-changes-announced-sept-2024) · [Cloud Storage upload permissions](https://cloud.google.com/storage/docs/uploading-objects)

## API and verification

| Endpoint | Response |
| --- | --- |
| `GET /health` | `200` when FastAPI is responding |
| `GET /ready` | `200` in development and when the production frontend build is present, or `503` if the production build is missing |
| `GET /api` | Service name, identifier, and version |
| `GET /api/me` | Verified caller UID. Requires a Firebase ID token in the Bearer authorization header |
| `GET /api/report-options` | Station, levels, zones, categories, and photo availability |
| `PUT /api/reports/submissions/{submission_id}` | Create a report from a JSON `report` field and an optional `photo` file in multipart form data. Use a UUIDv4 submission ID |
| `GET /api/reports` | Up to 20 of the caller's latest reports. Use the returned `next_cursor` to request the next page |
| `GET /api/reports/{report_id}` | The caller's report detail |
| `PATCH /api/reports/{report_id}/status` | Change the caller's report to `open` or `resolved` |
| `GET /api/reports/{report_id}/photo` | Authenticated delivery of the caller's report photo |
| `POST /api/matches/analyse/{report_id}` | Run Gemini analysis and save ranked candidates for the caller's open report |
| `GET /api/matches` | List the caller's ranked matches. Optionally filter with `report_id` |
| `GET /api/matches/{match_id}` | Read the caller's match and an ownership-appropriate candidate preview |

The readiness check covers the web service and the production frontend build. Firebase is checked when a protected operation needs it. FastAPI errors include a request ID that also appears in the response header and JSON server logs.

### Gemini matching

Set `TRACE_GEMINI_API_KEY` in the root `.env` for local use or supply it to the deployed backend as a secret. `GEMINI_API_KEY` is also accepted. `TRACE_GEMINI_MODEL` defaults to `gemini-3.5-flash-lite`. Restart FastAPI after changing these settings. [Gemini API documentation](https://ai.google.dev/gemini-api/docs)

Open a report and select **Analyse matches**. TRACE shortlists up to three candidates from a bounded scan of open, opposite-kind reports at the station. The backend sends item descriptions and available private photo bytes to Gemini for structured attribute extraction. Match results expose a limited preview for a report owned by another account. The original report and its photo remain owner-only.

The ranking weights appearance from both photos at 35%, description and extracted attributes at 30%, station proximity at 20%, and time compatibility at 15%. When photo evidence is unavailable, TRACE distributes the visual weight across the other signals and caps the confidence label at medium. Scores are ranking heuristics. Failed Gemini calls leave reports and any prior matches intact.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
npm.cmd --prefix frontend run build
```

## Container

Build and run from the repository root:

```powershell
docker build -t trace:phase-1 .
docker run --rm -p 8080:8080 trace:phase-1
```

Open <http://localhost:8080>. To enable Firebase sign-in in the image, pass the Web SDK values as `--build-arg VITE_FIREBASE_…` at build time and set `TRACE_FIREBASE_PROJECT_ID` at runtime. The image runs Uvicorn as a non-root user and serves the compiled app and API from the same port. The default container port is `8080`. Cloud Run supplies its configured `PORT` to the container. Cloud project, service identity, and deployment configuration are managed separately.
