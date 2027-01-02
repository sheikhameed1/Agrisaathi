ALTER TABLE plots
    ADD COLUMN IF NOT EXISTS location_accuracy text NOT NULL DEFAULT 'approximate'
    CHECK (location_accuracy IN ('approximate', 'gps'));
