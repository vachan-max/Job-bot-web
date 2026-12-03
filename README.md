# PingScore Job Bot

PingScore is a job search assistant with a React web app and a FastAPI service. Set job preferences, upload a PDF resume, run a search on demand or on a daily schedule, and review matching roles in your history. The backend can score jobs with Groq, create tailored cover letters, and send email alerts through Resend.

## Features

- Google sign-in through Firebase Authentication
- Job search by title, location, and experience level
- Optional AI relevance scoring and resume matching
- Optional generated cover letters
- Manual job searches and scheduled daily alerts
- Email notifications and searchable job history
- PDF resume text extraction and per-user preferences

## Project structure

```text
.
├── backend/    # FastAPI API, scheduler, job search and integrations
└── frontend/   # React 19 + Vite single-page application
```

## Requirements

- Python 3.11+
- Node.js and npm (use a version compatible with the Vite version in `frontend/package.json`)
- MongoDB, local or hosted
- Firebase project with Google sign-in enabled
- RapidAPI JSearch API key(s)
- Groq API key for AI scoring and cover letters
- Resend API key for email alerts

The app can be started without using every optional feature, but configure the matching integration before enabling that feature.

## Configuration

Create `backend/.env` with the server-side settings below. Do not commit credentials.

```dotenv
MONGO_URI=mongodb://localhost:27017
DB_NAME=jobbot
FIREBASE_CREDENTIALS_B64=<base64-encoded Firebase Admin service-account JSON>
GROQ_API_KEY=<Groq API key>
RAPIDAPI_KEY_1=<RapidAPI JSearch key>
RESEND_API_KEY=<Resend API key>
RESEND_FROM=<verified sender address>
YOUR_NAME=<name used in generated cover letters>
```

The job fetcher reads every environment variable whose name starts with `RAPIDAPI_KEY_`, so additional keys can be named `RAPIDAPI_KEY_2`, `RAPIDAPI_KEY_3`, and so on. `MONGO_URI` defaults to `mongodb://localhost:27017`, `DB_NAME` to `jobbot`, `RESEND_FROM` to `onboarding@resend.dev`, and `YOUR_NAME` to the account name when omitted.

`FIREBASE_CREDENTIALS_B64` must contain the base64 encoding of the Firebase Admin service-account JSON. For example, generate the value locally from your downloaded service-account file; keep that file and the encoded value private. The backend does not require a separate service-account file when this variable is set.

Create `frontend/.env` with your Firebase web app settings and the backend URL:

```dotenv
VITE_API_URL=http://localhost:8000
VITE_FIREBASE_API_KEY=<Firebase web API key>
VITE_FIREBASE_AUTH_DOMAIN=<project-id>.firebaseapp.com
VITE_FIREBASE_PROJECT_ID=<Firebase project ID>
VITE_FIREBASE_APP_ID=<Firebase web app ID>
```

These `VITE_` values are included in the browser bundle. Use Firebase's intended web-app configuration; never put service-account credentials or other server secrets in the frontend environment.

## Run locally

Start MongoDB first, then run the backend and frontend in separate terminals.

### Backend

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

On macOS or Linux, activate the virtual environment with `source .venv/bin/activate`.

The API is available at `http://localhost:8000`. Interactive API docs are at `http://localhost:8000/docs`; the health endpoint is `http://localhost:8000/health`.

### Frontend

```powershell
cd frontend
npm install
npm run dev
```

Open the local URL printed by Vite (normally `http://localhost:5173`). Add that host to Firebase Authentication's authorized domains if needed.

## Docker backend

The backend includes a Dockerfile. From the `backend` directory, build and run it with your environment file:

```powershell
docker build -t pingscore-job-bot .
docker run --env-file .env -p 8080:8080 pingscore-job-bot
```

The container listens on port `8080`; set the frontend's `VITE_API_URL` to the deployed API origin. Ensure MongoDB is reachable from the container (for Docker Desktop, `localhost` inside the container refers to the container itself).

## How it works

1. A user signs in with Google through Firebase. The frontend sends the Firebase ID token to the API, which verifies it and creates or finds the user's MongoDB account.
2. The user saves job criteria and optional features in the dashboard and can upload a text-based PDF resume from the profile page.
3. A manual search calls `POST /jobs/run`. A background scheduler checks active users every minute and runs searches at each user's configured `schedule_time`.
4. The backend fetches jobs using JSearch, removes previously sent links, optionally scores results and generates cover letters with Groq, then optionally emails results through Resend.
5. Results are stored in MongoDB and shown in the history page. Old alerts and deduplication links are cleaned up by a daily scheduled task.

Scheduled times use the backend host's local timezone. Configure the host timezone to match the time users expect.

## API overview

Authenticated routes expect a Firebase ID token in the `Authorization: Bearer <token>` header.

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/health` | API and MongoDB health |
| `POST` | `/auth/google` | Verify login and register/find the user |
| `GET`, `PUT` | `/users/me` | Read or update the profile |
| `GET`, `PUT` | `/users/me/preferences` | Read or save job preferences |
| `GET`, `POST`, `DELETE` | `/users/me/resume` | Check, upload, or remove a PDF resume |
| `POST` | `/jobs/run` | Run a job search now |
| `GET` | `/jobs/history` | List recent job alerts |
| `DELETE` | `/jobs/history/{alert_id}` | Delete one history item |
| `DELETE` | `/jobs/history/all` | Clear job history |
| `GET` | `/jobs/usage` | Check integration usage |
| `GET` | `/jobs/scheduler-status` | Check scheduler status |

## Frontend commands

Run from `frontend/`:

```bash
npm run dev      # Start the Vite development server
npm run build    # Create a production build in dist/
npm run preview  # Preview the production build locally
npm run lint     # Run ESLint
```

## Deployment notes

- Deploy the backend with its environment variables and a reachable MongoDB instance. The provided Dockerfile exposes port `8080`.
- Deploy the frontend as a Vite static site, set its `VITE_` variables at build time, and configure the API URL to the deployed backend.
- Configure Firebase Google sign-in and authorized domains for the deployed frontend.
- The backend CORS allowlist is defined in `backend/main.py`; add the deployed frontend origin there if it is not already included.
- The scheduler starts with the API process. Run a single backend instance unless you have coordinated scheduling, since each instance starts its own scheduler.

## Security

Do not commit `.env` files, Firebase service-account keys, API tokens, or other credentials. Keep backend secrets on the server and rotate any credentials that have been exposed. Resume text is stored in MongoDB for the user's job matching and can be removed from the profile page.
