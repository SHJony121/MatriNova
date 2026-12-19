-- MatriNova care-continuity platform schema for Supabase PostgreSQL.
-- Paste this into Supabase SQL Editor (or run via Supabase CLI) once per project.
-- The FastAPI service (`engines/platform_api.py`) also ensures these tables exist
-- on its first request when `DATABASE_URL` is configured.

CREATE TABLE IF NOT EXISTS public.records (
  entity TEXT NOT NULL,
  id TEXT NOT NULL,
  patient_id TEXT,
  updated_at TEXT NOT NULL,
  payload TEXT NOT NULL,
  received_at TEXT NOT NULL,
  PRIMARY KEY (entity, id)
);

CREATE INDEX IF NOT EXISTS idx_records_entity_patient
  ON public.records (entity, patient_id);

CREATE TABLE IF NOT EXISTS public.vouchers (
  code TEXT PRIMARY KEY,
  id TEXT UNIQUE NOT NULL,
  patient_id TEXT,
  test TEXT NOT NULL,
  discount_pct DOUBLE PRECISION NOT NULL DEFAULT 10,
  status TEXT NOT NULL DEFAULT 'upcoming',
  issued_at TEXT NOT NULL,
  expires_at TEXT NOT NULL,
  redeemed_at TEXT,
  redeemed_by TEXT,
  history TEXT NOT NULL DEFAULT '[]',
  updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_vouchers_patient_status
  ON public.vouchers (patient_id, status);

-- Security: enable Row-Level Security with no `anon` or `authenticated` policies
-- so the public Supabase REST API cannot expose patient records or vouchers.
-- FastAPI connects server-side via `DATABASE_URL` (the privileged `postgres` role).
ALTER TABLE public.records ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.vouchers ENABLE ROW LEVEL SECURITY;
