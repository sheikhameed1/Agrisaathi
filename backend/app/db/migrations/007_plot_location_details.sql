ALTER TABLE plots
    ADD COLUMN IF NOT EXISTS state text NOT NULL DEFAULT 'Uttar Pradesh',
    ADD COLUMN IF NOT EXISTS location_label text;

CREATE INDEX IF NOT EXISTS idx_plots_district ON plots (district);
