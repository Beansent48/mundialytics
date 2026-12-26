-- Sessions no longer store the IP address or the browser (lib/auth.ts), and the
-- privacy page says so. This clears what earlier sessions had stored; nobody is
-- signed out.
UPDATE "session" SET "ip_address" = NULL, "user_agent" = NULL;
