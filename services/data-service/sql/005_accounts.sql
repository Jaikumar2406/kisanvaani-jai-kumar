-- Self sign-up and chosen names.
-- New farmers who register themselves get a row in app.accounts (IDs F1001,
-- F1002, ...); the 40 pack farmers stay in farmer.farmers. Staff accounts are
-- never self-created. Everyone may set the name the app greets them with.

ALTER TABLE app.accounts ADD COLUMN IF NOT EXISTS district TEXT;
ALTER TABLE app.accounts ADD COLUMN IF NOT EXISTS language TEXT;
ALTER TABLE app.accounts ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ DEFAULT now();

CREATE TABLE IF NOT EXISTS app.profiles (
    user_id       TEXT PRIMARY KEY,
    display_name  TEXT NOT NULL CHECK (char_length(display_name) BETWEEN 1 AND 40),
    updated_at    TIMESTAMPTZ DEFAULT now()
);

GRANT SELECT, INSERT, UPDATE ON app.profiles TO kv_app;
ALTER TABLE app.profiles ENABLE ROW LEVEL SECURITY;

-- Your own name only: read, create and change it, never anyone else's.
DROP POLICY IF EXISTS profiles_self ON app.profiles;
CREATE POLICY profiles_self ON app.profiles
    USING (user_id = current_setting('app.user_id', true))
    WITH CHECK (user_id = current_setting('app.user_id', true));
