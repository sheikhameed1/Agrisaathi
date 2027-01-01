-- 005_nullable_plot_area.sql
-- Allow plots created during setup with "unknown bigha" to store NULL area_ha.

ALTER TABLE plots
    ALTER COLUMN area_ha DROP NOT NULL,
    DROP CONSTRAINT IF EXISTS plots_area_ha_check,
    ADD CONSTRAINT plots_area_ha_check CHECK (area_ha IS NULL OR (area_ha > 0 AND area_ha <= 500));
