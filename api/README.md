# /api — FGF Sentinel backend

FastAPI app. Deployed to Railway.

## Local dev

```bash
cd api
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env  # add your ANTHROPIC_API_KEY
uvicorn main:app --reload
```

Endpoints:
- `GET /health` — liveness check
- `POST /agent/echo` — SSE stream for E1-T5 hello-world

## Deploy

Railway picks up `Procfile` + `runtime.txt`. Set these env vars in Railway:
- `ANTHROPIC_API_KEY`
- `CORS_ORIGINS` — set to the Vercel URL once known
