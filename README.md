# Job Bot

Job Bot is a job-search web application with a React frontend and a FastAPI backend. Users sign in with Google through Firebase, manage profile and resume information, build job searches from conversational prompts, review search results, and configure saved searches to run on a schedule. MongoDB stores users, preferences, searches, results, scheduling state, and provider usage.

## Contents

- [Architecture](#architecture)
- [Repository map](#repository-map)
- [Requirements](#requirements)
- [Local setup](#local-setup)
- [Configuration](#configuration)
- [Run the application](#run-the-application)
- [Useful endpoints](#useful-endpoints)
- [Tests and quality checks](#tests-and-quality-checks)
- [Deployment](#deployment)


## Architecture

```text
┌─────────────────────────────────────────────────────────────────────┐
│                           USER'S BROWSER                            │
│                                                                     │
│  ┌────────────────────────────┐       ┌─────────────────────────┐  │
│  │ React 19 + Vite             │──────▶│ Firebase Authentication │  │
│  │ Pages, forms, job results   │◀──────│ Google sign-in + ID token│ │
│  └──────────────┬─────────────┘       └─────────────────────────┘  │
└─────────────────┼───────────────────────────────────────────────────┘
                  │ HTTPS API requests with Firebase Bearer token
                  ▼
┌─────────────────────────────────────────────────────────────────────┐
│                         FASTAPI BACKEND                             │
│                                                                     │
│  ┌──────────────────┐  ┌───────────────────┐  ┌─────────────────┐ │
│  │ Auth & user API  │  │ Job Finder API    │  │ Scheduler       │ │
│  │ Verify ID token  │  │ Interpret → Search│  │ Run saved jobs  │ │
│  └────────┬─────────┘  └─────────┬─────────┘  └────────┬────────┘ │
│           └───────────────────────┴─────────────────────┘          │
│                        Services & rate limits                       │
└─────────────┬─────────────────────┬─────────────────────┬───────────┘
              │                     │                     │
              ▼                     ▼                     ▼
      ┌───────────────┐     ┌──────────────────┐    ┌───────────────┐
      │ MongoDB       │     │ Job data sources │    │ Notifications │
      │ Users, prefs, │     │ SerpApi          │    │ Resend email  │
      │ searches,     │     │ JSearch fallback│    └───────────────┘
      │ results, usage│     │ Firecrawl enrich│
      └───────────────┘     └──────────────────┘
                                    │
                                    ▼
                              ┌───────────┐
                              │ Groq AI   │
                              │ Interpret │
                              │ & scoring │
                              └───────────┘
```

The frontend is a single-page application. `frontend/src/App.jsx` defines routes and authentication guards; `frontend/src/api/index.js` adds the signed-in Firebase ID token to API requests. The backend verifies that token before serving protected profile and job-search endpoints. Provider keys and database credentials belong only in the backend environment.

Job Finder separates interpreting a request from running it: prompt interpretation creates or updates a draft, and the user starts provider searches explicitly. Search results and saved-search scheduling state are stored in MongoDB. The scheduler runs enabled saved searches and can send newly discovered jobs by email.

## Repository map

```text
job-bot-web/
├── backend/                         FastAPI service and job-search logic
│   ├── main.py                      App setup, middleware, route registration, health checks
│   ├── config.py                    MongoDB connection and collection handles
│   ├── firebase_auth.py             Firebase Admin setup and ID-token verification
│   ├── scheduler.py                 Saved-search scheduling and scheduled job runs
│   ├── requirements.txt             Python dependencies
│   ├── Dockerfile                   Backend container definition
│   ├── JOB_FINDER.md                Job Finder configuration and API flow
│   ├── routes/
│   │   ├── auth.py                  Google sign-in user provisioning
│   │   ├── users.py                 Profile, preferences, and resume endpoints
│   │   └── job_finder.py            Search drafts, results, and saved-search schedules
│   ├── models/
│   │   ├── user.py                  Profile and preference request models
│   │   └── job_finder.py            Search filters, request, and result schemas
│   ├── services/
│   │   ├── job_fetcher.py           Legacy JSearch job-fetching flow
│   │   ├── ai_filter.py             AI scoring/filtering for legacy job alerts
│   │   ├── groq_chat.py             Groq chat client configuration
│   │   ├── email_sender.py          Job result email notifications
│   │   ├── resume_parser.py         Loads resume text from MongoDB
│   │   ├── rate_limiter.py          Provider quota tracking
│   │   └── job_finder/
│   │       ├── interpreter.py       Prompt classification and filter interpretation
│   │       ├── pipeline.py          Discovery, normalization, and scoring pipeline
│   │       └── providers/
│   │           ├── serpapi.py       Primary Google Jobs provider
│   │           ├── jsearch.py       JSearch/RapidAPI fallback
│   │           ├── firecrawl.py     Optional job description enrichment
│   │           └── serpapi_cache.json Provider response cache
│   └── tests/
│       ├── test_scheduler.py        Scheduler unit tests
│       └── test_job_finder.py       Job Finder unit tests
├── frontend/                        React single-page application
│   ├── package.json                 npm scripts and dependencies
│   ├── package-lock.json            Locked npm dependency versions
│   ├── vite.config.js               Vite, React, and Tailwind configuration
│   ├── vercel.json                  SPA route fallback for Vercel
│   └── src/
│       ├── main.jsx                 Browser entry point
│       ├── App.jsx                  Routes, auth guards, and theme toggle
│       ├── index.css                Global styles and theme tokens
│       ├── firebase.js              Firebase client and Google Authentication
│       ├── api/index.js             Axios client and Firebase token injection
│       ├── services/
│       │   └── jobFinderService.js  Job Finder API calls
│       ├── pages/                   Login, Job Finder, Profile, History, Scheduler, Usage
│       └── components/              Shared navigation and Job Finder UI pieces
│           └── job-finder/          Chat, filters, result cards, resume, schedule controls
├── render.yaml                      Render backend and static frontend services
├── DESIGN.md                        UI design reference
└── README.md                        Project guide and setup instructions
```

**Frontend pages:** `Login.jsx`, `JobFinder.jsx`, `Profile.jsx`, `History.jsx`, `Scheduler.jsx`, and `Usage.jsx` live under `frontend/src/pages/`. Their page-specific stylesheets are `job-finder.css`, `scheduler.css`, and `usage.css`.

**Other frontend files:** `frontend/index.html` is the Vite HTML shell; `frontend/eslint.config.js` configures linting. `frontend/src/components/AppNavigation.jsx` and `app-navigation.css` implement shared navigation. `frontend/src/components/job-finder/` contains `ChatWindow.jsx`, `SearchFormCard.jsx`, `JobResults.jsx`, `JobCard.jsx`, `ResumeUpload.jsx` and its stylesheet, and `SchedulerSection.jsx`. `frontend/test.py` is a standalone utility and is not included in the Vite scripts.
## Requirements

- Python 3.11 (the backend Docker image uses Python 3.11).
- Node.js and npm (use a version compatible with the Vite version in `frontend/package-lock.json`).
- A MongoDB database, local or hosted.
- A Firebase project with Google sign-in enabled, plus a Firebase Admin service account for the backend.
- Provider accounts and keys for the integrations you intend to use. Groq is required for conversational interpretation; SerpApi is the primary Job Finder provider. JSearch/RapidAPI, Firecrawl, and Resend are optional integrations.

## Local setup

### 1. Configure backend environment

Create `backend/.env` for local development. Do not commit it. Example with placeholders:

```dotenv
MONGO_URI=mongodb://127.0.0.1:27017
DB_NAME=jobbot

# Use either FIREBASE_CREDENTIALS_B64 or a serviceAccountKey.json file in backend/.
FIREBASE_CREDENTIALS_B64=

GROQ_API_KEY=
GROQ_MODEL=openai/gpt-oss-120b
JOB_FINDER_GROQ_MODEL=openai/gpt-oss-20b

SERPAPI_API_KEY=
# SERPAPI_KEY is accepted as an alternative name.
RAPIDAPI_KEY_1=
RAPIDAPI_KEY_2=
FIRECRAWL_API_KEY=

RESEND_API_KEY=
RESEND_FROM=onboarding@resend.dev
```

`FIREBASE_CREDENTIALS_B64` is the Base64-encoded Firebase Admin service-account JSON. Alternatively, place the downloaded service account file at `backend/serviceAccountKey.json`; keep it private and out of version control. Firebase Admin credentials are needed when importing protected route modules.

For the legacy scheduled job-alert workflow, configure its JSearch keys (`RAPIDAPI_KEY_1`, `RAPIDAPI_KEY_2`, and so on), Groq key, and Resend credentials as needed. The old job-alert email preferences may also use Twilio-related configuration, depending on the functionality enabled in the backend.

### 2. Configure frontend environment

Create `frontend/.env.local` with the Firebase web app values and API URL:

```dotenv
VITE_API_URL=http://localhost:8000
VITE_FIREBASE_API_KEY=your-firebase-web-api-key
VITE_FIREBASE_AUTH_DOMAIN=your-project.firebaseapp.com
VITE_FIREBASE_PROJECT_ID=your-project-id
VITE_FIREBASE_APP_ID=your-firebase-app-id
```

Add `localhost` to the authorized domains in Firebase Authentication. `VITE_` variables are bundled into browser code; never put database, Firebase Admin, Groq, SerpApi, RapidAPI, Firecrawl, email, or other private server keys in frontend variables.

### 3. Install dependencies

In one terminal:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

In a second terminal:

```powershell
cd frontend
npm ci
```

On macOS/Linux, activate the backend environment with `source .venv/bin/activate`.

## Run the application

Start the API from `backend/`:

```powershell
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

Start the frontend from `frontend/`:

```powershell
npm run dev
```

Open the Vite URL printed in the terminal (normally `http://localhost:5173`). The API root is `http://localhost:8000/`, interactive OpenAPI documentation is at `http://localhost:8000/docs`, and the health endpoint is `http://localhost:8000/health`.

## Useful endpoints

| Endpoint | Purpose |
| --- | --- |
| `GET /` | API welcome response. |
| `GET /health` | API and MongoDB connectivity status. |
| `POST /auth/google` | Verify Firebase ID token and create/find the user profile. |
| `/users/me` | Read/update the authenticated user's profile. |
| `/users/me/preferences` | Read/write job preferences (see the route implementation for supported methods). |
| `/users/me/resume` | Upload, inspect, or delete the user's PDF resume. |
| `POST /jobs/finder/interpret` | Interpret a prompt into a saved search draft. |
| `POST /jobs/finder/searches/{search_id}/run` | Run providers for the confirmed search filters. |
| `GET /jobs/finder/searches` | List the signed-in user's searches. |
| `GET /jobs/finder/searches/{search_id}/results` | Retrieve saved results for a search. |
| `/saved-searches/{search_id}/schedule` | Update or remove a saved search schedule. |
| `POST /saved-searches/{search_id}/run-now` | Run an enabled saved search immediately. |

All user and job-search routes require `Authorization: Bearer <Firebase-ID-token>`. See the automatically generated `/docs` page and `backend/JOB_FINDER.md` for request details and the Job Finder sequence.

## Tests and quality checks

Backend tests are under `backend/tests/` and use Python's `unittest` framework. From the backend directory:

```powershell
python -m unittest discover -s tests
```

Frontend scripts:

```powershell
npm run lint
npm run build
```

## Deployment

`render.yaml` describes two Render services: a Python API rooted at `backend/` and a static frontend rooted at `frontend/`. Configure the backend secrets and database/Firebase credentials in the backend service environment, then set the frontend's `VITE_API_URL` and Firebase web config in its build environment. Make sure the deployed frontend origin is allowed by the backend CORS configuration in `backend/main.py`.

The frontend also includes `vercel.json` for single-page route fallback when deployed to Vercel. The backend `Dockerfile` can be used to build the API image.



