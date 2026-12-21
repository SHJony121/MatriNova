-- Accounts, sessions, assignments and activity log for MatriNova.
-- The server (engines/db.py) creates the same objects by itself on first start, so running this
-- by hand is optional. It is safe to run more than once and never removes data.

ALTER TABLE public.records ADD COLUMN IF NOT EXISTS version INTEGER NOT NULL DEFAULT 1;
ALTER TABLE public.records ADD COLUMN IF NOT EXISTS updated_by TEXT;
ALTER TABLE public.records ADD COLUMN IF NOT EXISTS deleted_at TEXT;

CREATE TABLE IF NOT EXISTS public.users (
  id TEXT PRIMARY KEY,
  username TEXT UNIQUE NOT NULL,
  name TEXT NOT NULL,
  role TEXT NOT NULL,
  phone TEXT,
  patient_id TEXT,
  program TEXT,
  facility TEXT,
  password_hash TEXT NOT NULL,
  active INTEGER NOT NULL DEFAULT 1,
  must_change INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL,
  created_by TEXT,
  last_login_at TEXT
);

CREATE TABLE IF NOT EXISTS public.sessions (
  token_hash TEXT PRIMARY KEY,
  id TEXT UNIQUE NOT NULL,
  user_id TEXT NOT NULL,
  created_at TEXT NOT NULL,
  last_seen_at TEXT NOT NULL,
  expires_at TEXT NOT NULL,
  ended_at TEXT,
  end_reason TEXT,
  device TEXT
);

CREATE TABLE IF NOT EXISTS public.assignments (
  patient_id TEXT PRIMARY KEY,
  worker_id TEXT NOT NULL,
  since TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS public.audit_log (
  id TEXT PRIMARY KEY,
  at TEXT NOT NULL,
  user_id TEXT,
  username TEXT,
  role TEXT,
  action TEXT NOT NULL,
  outcome TEXT NOT NULL,
  target TEXT,
  detail TEXT
);

CREATE TABLE IF NOT EXISTS public.login_attempts (
  key TEXT PRIMARY KEY,
  failures INTEGER NOT NULL,
  last_at TEXT NOT NULL,
  locked_until TEXT
);

CREATE TABLE IF NOT EXISTS public.app_settings (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL
);

ALTER TABLE public.users ADD COLUMN IF NOT EXISTS phone TEXT;

CREATE TABLE IF NOT EXISTS public.password_reset_otps (
  patient_id TEXT PRIMARY KEY,
  user_id TEXT NOT NULL,
  requested_by TEXT NOT NULL,
  phone_masked TEXT NOT NULL,
  code_hash TEXT NOT NULL,
  code_preview TEXT,
  attempts INTEGER NOT NULL DEFAULT 0,
  expires_at TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_records_entity_patient ON public.records (entity, patient_id);
CREATE INDEX IF NOT EXISTS idx_vouchers_patient_status ON public.vouchers (patient_id, status);
CREATE INDEX IF NOT EXISTS idx_sessions_user ON public.sessions (user_id, ended_at);
CREATE INDEX IF NOT EXISTS idx_assignments_worker ON public.assignments (worker_id);
CREATE INDEX IF NOT EXISTS idx_audit_at ON public.audit_log (at);

-- Row-level security with no policies: Supabase's public REST API can read none of these tables.
ALTER TABLE public.records ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.vouchers ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.assignments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.audit_log ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.login_attempts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.app_settings ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.password_reset_otps ENABLE ROW LEVEL SECURITY;
