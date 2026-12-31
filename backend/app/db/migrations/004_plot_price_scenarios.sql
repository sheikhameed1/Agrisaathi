ALTER TABLE plots
    ADD COLUMN IF NOT EXISTS price_later_low_q numeric(10,2)
        CHECK (price_later_low_q IS NULL OR price_later_low_q >= 0),
    ADD COLUMN IF NOT EXISTS price_later_expected_q numeric(10,2)
        CHECK (price_later_expected_q IS NULL OR price_later_expected_q >= 0),
    ADD COLUMN IF NOT EXISTS price_later_high_q numeric(10,2)
        CHECK (price_later_high_q IS NULL OR price_later_high_q >= 0);
