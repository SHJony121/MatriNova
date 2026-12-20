# MatriNova Full Hosting Guide (Free HTTPS + Live Supabase)

MatriNova uses a **3-layer free cloud architecture** while also supporting a zero-risk local laptop demo synced to the exact same **Supabase PostgreSQL** database:

```text
[Vercel — React/Vite PWA (HTTPS)]
        │  VITE_API_BASE_URL=https://<your-space>.hf.space
        ▼
[Hugging Face Spaces — Docker (16 GB RAM Free, Port 7860)]
   Nginx Reverse Proxy
     ├── /api/anemia/*  ──► Anemia v3 (MediaPipe / NumPy 1.x, port 8000)
     └── /api/*         ──► PPG v3.2 + Breathing v2 + Sync + Vouchers + Supervisor + OCR (port 8001)
                                   │  DATABASE_URL (Session Pooler, SSL)
                                   ▼
                     [Supabase PostgreSQL — ap-southeast-1 (RLS enabled)]
```

---

## 1. Database — Supabase PostgreSQL (Already Live)
- Project ref: `rjvpnrbyocwbwuuuzkza` (Region: `Southeast Asia (Singapore)` / `ap-southeast-1`).
- Migration file: [`supabase/migrations/001_matrinova_platform.sql`](supabase/migrations/001_matrinova_platform.sql) (tables `public.records` and `public.vouchers` with RLS enabled).
- **Important:** Never commit `.env` or share `DATABASE_URL` publicly. Rotate the DB password after the hackathon in **Supabase → Project Settings → Database → Reset database password**.

---

## 2. Backend — Hugging Face Spaces (Free Docker, 16 GB RAM)
1. Go to [huggingface.co/new-space](https://huggingface.co/new-space):
   - **Space name:** `matrinova-api`
   - **SDK:** **Docker** (Blank)
   - **Hardware:** CPU basic (**2 vCPU · 16 GB RAM · Free**)
   - **Visibility:** Public (or Private if you share a token)
2. Upload/push this repository's `Dockerfile`, `.dockerignore`, `requirements-engines.txt`, `backend/`, `engines/`, and `deploy/` to the Space repo.
   *(Or push directly from git: `git remote add hf https://huggingface.co/spaces/<your-hf-username>/matrinova-api && git push hf main`.)*
3. In the Space's **Settings → Variables and secrets**, add these **Secrets**:
   - `DATABASE_URL`: your Supabase **Session Pooler** URI (`postgresql://postgres.<ref>:<password>@aws-1-ap-southeast-1.pooler.supabase.com:5432/postgres`)
   - `MATRINOVA_SUPERVISOR_PIN`: e.g. `1234` (change to a stronger PIN after demo day)
   - *(Optional after Vercel deploy — tighten CORS):*
     - `ANEMIA_ORIGINS`: `https://<your-app>.vercel.app`
     - `ENGINE_ORIGINS`: `https://<your-app>.vercel.app`
4. Wait for the Docker build to finish (~6–8 min first time), then verify:
   - `https://<your-hf-username>-matrinova-api.hf.space/` → `{"status":"ok", ...}`
   - `https://<your-hf-username>-matrinova-api.hf.space/api/platform/health` → `{"status":"ok","database":"postgresql","connected":true}`

> **Tip for Demo Day:** Free HF Spaces sleep after 48 hrs of inactivity. Open `/api/platform/health` in a browser tab 2–3 minutes before a demonstration to wake it up.

---

## 3. Frontend PWA — Vercel (Free HTTPS)
1. Go to [vercel.com/new](https://vercel.com/new) and import `https://github.com/blueblood897/MatriNova`.
2. Leave **Framework Preset** as `Vite` (Build: `npm run build`, Output: `dist`). [`vercel.json`](vercel.json) already configures SPA rewrites (`/passport`, `/supervisor`, `/voucher/:code`) and `sw.js` cache headers.
3. Add **Environment Variables**:
   - `VITE_API_BASE_URL` = `https://<your-hf-username>-matrinova-api.hf.space` *(no trailing slash)*
   - `VITE_DEMO_MODE` = `false` *(or `true` if you want Demo Mode as initial default)*
4. Click **Deploy** → open your permanent `https://*.vercel.app` link on Android/iPhone and tap **Add to Home Screen**!

---

## 4. Zero-Risk Local Stage Demo Backup (Uses the Same Supabase DB)
Run in 2 terminals from the repo root (with `frontend/.env` containing `DATABASE_URL`):
```powershell
# Terminal 1 — Engines + Platform + Live Supabase (port 8001)
c:\Users\JONY\Documents\Matrinova\.venv\Scripts\python.exe -m uvicorn engines.api:app --host 127.0.0.1 --port 8001

# Terminal 2 — Frontend PWA (port 5173)
npm run dev
```
*(Optionally run the Anemia service on port `8000` in a 3rd terminal using its NumPy 1.x venv: `python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000`.)*
