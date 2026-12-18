# AutoApply AI — Backend API & Automation Engine

Intelligent FastAPI backend with risk routing, Playwright headless ATS automation, CV semantic parsing, and Telegram 2FA / triage notifications.

---

## ⚡ Features
- **FastAPI (Python 3.12)**: Async REST API endpoints for authentication, applications, company directories, preferences, and scanning.
- **Telegram 2FA & Notification Engine**:
  - Secure Login with Telegram OTP (passwordless).
  - Forgot Password reset via single-use Telegram OTP.
  - Interactive job match notifications with 1-click apply/skip inline buttons.
- **Playwright ATS Applicator**: Headless Chromium automation for Greenhouse, Lever, and Ashby with screenshot proof.
- **Two-Stage Candidate Matching**: Cosine semantic screening + Gemini LLM scoring.
- **All-India & Gujarat IT Directory**: Curated tech companies catalog with state prioritization weighting.

---

## 🛠️ Quick Local Setup

### 1. Create Virtual Environment
```bash
python -m venv venv
# On Windows
venv\Scripts\activate
# On Linux / macOS
source venv/bin/activate
```

### 2. Install Dependencies
```bash
pip install -r requirements.txt
playwright install --with-deps chromium
```

### 3. Environment Variables
Copy `.env.example` to `.env` and configure your credentials:
```bash
cp .env.example .env
```
Key variables:
- `TELEGRAM_BOT_TOKEN`: Your Telegram Bot API token from @BotFather
- `TELEGRAM_BOT_USERNAME`: Your bot handle (e.g. `job_application_system_BOT`)
- `GEMINI_API_KEY`: Google Gemini API key for match scoring
- `JWT_SECRET`: Secret key for JWT signing

### 4. Run Development Server
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
API Documentation will be live at:
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

---

## 🐳 Docker Deployment

Build and run using the production Dockerfile:
```bash
docker build -t job-application-backend .
docker run -d -p 8000:8000 --env-file .env --name job-backend job-application-backend
```

## API quick check

With the local server running, inspect the OpenAPI schema:

```bash
curl http://localhost:8000/openapi.json
```

Use Swagger UI to explore the actual endpoints and authentication requirements. Use test credentials and review application submissions before sending them to employers. Do not commit tokens, resumes or personal applicant data.
