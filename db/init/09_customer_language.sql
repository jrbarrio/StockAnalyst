-- The language in which a customer sees the app. Null: they haven't chosen one, and the page follows their browser.
ALTER TABLE customers ADD COLUMN IF NOT EXISTS language TEXT;
ALTER TABLE customers DROP CONSTRAINT IF EXISTS customers_language_check;
ALTER TABLE customers ADD CONSTRAINT customers_language_check CHECK (language IN ('en', 'es'));
