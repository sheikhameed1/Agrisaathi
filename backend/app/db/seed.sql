-- seed.sql
-- Reference crop configs, crop stages, and clearly marked DEMO DATA for Kanpur Dehat, UP.
-- IMPORTANT: Verify MSP rates, procurement windows, and UP subsidy caps on official portals
-- before any real-farmer launch.

-- 1. Crop configurations (shared engine reads these instead of hardcoding crop logic)
INSERT INTO crop_configs (
    crop, display_hi, display_en, agmarknet_commodity,
    supports_cold_storage, supports_msp,
    default_loss_pct, default_storage_rent_q, default_commission_pct,
    default_loading_q, default_transport_q, season_info, notes
) VALUES
(
    'potato', 'आलू', 'Potato', 'Potato',
    true, false,
    5.00, 260.00, 0.00,
    25.00, 35.00,
    '{"season": "Rabi", "sowing_months": [10, 11], "harvest_months": [2, 3]}'::jsonb,
    'DEMO estimate defaults; editable per calculation. Cold storage subsidy applies to eligible potato only.'
),
(
    'wheat', 'गेहूँ', 'Wheat', 'Wheat',
    false, true,
    2.50, 45.00, 0.00,
    20.00, 30.00,
    '{"season": "Rabi", "sowing_months": [11, 12], "harvest_months": [3, 4]}'::jsonb,
    'DEMO estimate defaults; compare mandi sale vs government MSP procurement vs home storage.'
),
(
    'paddy', 'धान', 'Paddy (Rice)', 'Paddy(Dhan)(Common)',
    false, true,
    3.00, 50.00, 0.00,
    20.00, 30.00,
    '{"season": "Kharif", "sowing_months": [6, 7], "harvest_months": [10, 11]}'::jsonb,
    'DEMO estimate defaults; compare mandi sale vs government MSP procurement vs home storage.'
)
ON CONFLICT (crop) DO NOTHING;

-- 2. Approximate crop stages (days after sowing; prototype reference)
INSERT INTO crop_stages (crop, stage_code, stage_hi, stage_en, min_day, max_day, irrigation_sensitive, is_harvest_stage, source_url, source_date)
VALUES
    ('wheat', 'cri', 'सीआरआई (पहली सिंचाई)', 'CRI (Crown Root Initiation)', 18, 25, true, false, 'https://iiwbr.org.in', CURRENT_DATE),
    ('wheat', 'tillering', 'कल्ले निकलना', 'Tillering', 26, 55, true, false, 'https://iiwbr.org.in', CURRENT_DATE),
    ('wheat', 'flowering', 'फूल / बाली बनना', 'Flowering / Heading', 75, 100, true, false, 'https://iiwbr.org.in', CURRENT_DATE),
    ('wheat', 'grain_fill', 'दाना भरना', 'Grain Filling / Milking', 101, 125, true, false, 'https://iiwbr.org.in', CURRENT_DATE),
    ('wheat', 'harvest', 'कटाई', 'Harvest / Maturity', 126, 155, false, true, 'https://iiwbr.org.in', CURRENT_DATE),
    ('paddy', 'vegetative', 'वानस्पतिक वृद्धि', 'Active Tillering', 15, 45, true, false, 'https://icar-crri.in', CURRENT_DATE),
    ('paddy', 'panicle', 'बाली बनना', 'Panicle Initiation / Booting', 46, 80, true, false, 'https://icar-crri.in', CURRENT_DATE),
    ('paddy', 'flowering', 'फूल आना', 'Flowering', 81, 100, true, false, 'https://icar-crri.in', CURRENT_DATE),
    ('paddy', 'harvest', 'कटाई', 'Harvest / Maturity', 101, 145, false, true, 'https://icar-crri.in', CURRENT_DATE),
    ('potato', 'emergence', 'अंकुरण', 'Emergence', 10, 25, true, false, 'https://cpri.icar.gov.in', CURRENT_DATE),
    ('potato', 'tuber_init', 'कंद बनना', 'Tuber Initiation', 26, 50, true, false, 'https://cpri.icar.gov.in', CURRENT_DATE),
    ('potato', 'bulking', 'कंद बढ़ना', 'Tuber Bulking', 51, 80, true, false, 'https://cpri.icar.gov.in', CURRENT_DATE),
    ('potato', 'harvest', 'खुदाई', 'Harvest / Haulm Cutting', 81, 120, false, true, 'https://cpri.icar.gov.in', CURRENT_DATE)
ON CONFLICT (crop, stage_code) DO NOTHING;

-- 3. Reference MSP rows (DEMO placeholder values — verify on cacp.dacnet.nic.in / fcs.up.gov.in)
INSERT INTO msp_rates (crop, season_label, price_per_q, window_start, window_end, procurement_open, quality_notes, source_url, verified_date, is_demo)
VALUES
    ('wheat', 'RMS 2026-27 (VERIFY)', 2585.00, '2026-04-01', '2026-06-15', false, 'FAQ quality norms apply; verify live procurement portal before selling.', 'https://fcs.up.gov.in', CURRENT_DATE, true),
    ('paddy', 'KMS 2026-27 (VERIFY)', 2369.00, '2026-10-01', '2027-01-31', true, 'Common paddy FAQ moisture limit ~17%; verify on UP e-Procurement portal.', 'https://fcs.up.gov.in', CURRENT_DATE, true)
ON CONFLICT (crop, season_label) DO NOTHING;

-- 4. Reference UP scheme (must verify current notification & caps on official portal)
INSERT INTO schemes (code, crop, title_hi, title_en, summary_hi, summary_en, eligibility_rules, per_q_rate, max_cap, portal_url, verified_date, active, is_demo)
VALUES
(
    'UP_POTATO_COLD_STORAGE_SUBSIDY',
    'potato',
    'UP आलू कोल्ड स्टोरेज सब्सिडी (पोर्टल पर जांचें)',
    'UP Potato Cold Storage Subsidy (Verify on Portal)',
    'पात्र निजी कोल्ड स्टोरेज में आलू रखने पर संभावित सहायता (उदाहरण सीमा ₹100/क्विंटल, अधिकतम ₹20,000)। पात्रता के लिए आधिकारिक पोर्टल जांचें।',
    'Potential subsidy support for storing eligible potato in approved private cold storage (example cap Rs 100/q, max Rs 20,000). Verify eligibility on the official UP portal.',
    '{"crop": "potato", "storage_access": ["private_cold_storage"]}'::jsonb,
    100.00,
    20000.00,
    'https://horticulture.up.gov.in',
    CURRENT_DATE,
    true,
    true
),
(
    'UP_MSP_PROCUREMENT_SUPPORT',
    NULL,
    'UP सरकारी MSP खरीद पंजीकरण (गेहूँ/धान)',
    'UP Government MSP Procurement (Wheat/Paddy)',
    'खरीद केंद्र खुला होने और गुणवत्ता मानक पूरे होने पर किसान गेहूँ व धान MSP पर बेच सकते हैं।',
    'Farmers with wheat or paddy can sell at MSP when procurement centres are open and FAQ quality standards are met.',
    '{"crops": ["wheat", "paddy"]}'::jsonb,
    NULL,
    NULL,
    'https://fcs.up.gov.in',
    CURRENT_DATE,
    true,
    true
)
ON CONFLICT (code) DO NOTHING;

-- 5. Sample Kanpur Dehat market prices (DEMO DATA — replaced automatically when live AGMARKNET sync runs)
INSERT INTO market_prices (state, district, market_name, commodity, variety, min_price, modal_price, max_price, price_date, source, source_url, is_demo)
VALUES
    ('Uttar Pradesh', 'Kanpur Dehat', 'Rura (DEMO)', 'Potato', 'Local', 760.00, 860.00, 960.00, CURRENT_DATE - INTERVAL '1 day', 'DEMO DATA (AGMARKNET fallback)', 'https://agmarknet.gov.in', true),
    ('Uttar Pradesh', 'Kanpur Dehat', 'Jhinjhak (DEMO)', 'Potato', 'Local', 780.00, 890.00, 980.00, CURRENT_DATE - INTERVAL '1 day', 'DEMO DATA (AGMARKNET fallback)', 'https://agmarknet.gov.in', true),
    ('Uttar Pradesh', 'Kanpur Dehat', 'Pukhrayan (DEMO)', 'Wheat', 'Dara', 2380.00, 2460.00, 2520.00, CURRENT_DATE - INTERVAL '1 day', 'DEMO DATA (AGMARKNET fallback)', 'https://agmarknet.gov.in', true),
    ('Uttar Pradesh', 'Kanpur Dehat', 'Jhinjhak (DEMO)', 'Paddy(Dhan)(Common)', 'Common', 2100.00, 2240.00, 2320.00, CURRENT_DATE - INTERVAL '1 day', 'DEMO DATA (AGMARKNET fallback)', 'https://agmarknet.gov.in', true)
ON CONFLICT (market_name, commodity, variety, price_date, source) DO NOTHING;

-- 6. Sample weather snapshot (DEMO DATA — non-government Open-Meteo format)
INSERT INTO weather_snapshots (
    district, lat, lon, forecast, rain_24h_mm, rain_prob_24h, rain_prob_6h,
    wind_max_6h_kmh, temp_min_c, temp_max_c, source, data_time, is_demo
)
SELECT
    'Kanpur Dehat', 26.38000, 79.95000,
    '{"summary": "Clear to partly cloudy (DEMO DATA)", "daily": []}'::jsonb,
    0.50, 15, 10, 9.50, 11.00, 23.00,
    'Open-Meteo (DEMO DATA, non-government)', now(), true
WHERE NOT EXISTS (
    SELECT 1 FROM weather_snapshots WHERE district = 'Kanpur Dehat'
);
