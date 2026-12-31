-- name: upsert_market_price
INSERT INTO market_prices (
    state, district, market_name, commodity, variety,
    min_price, modal_price, max_price, price_date, source, source_url, is_demo, fetched_at
) VALUES (
    %(state)s, %(district)s, %(market_name)s, %(commodity)s, %(variety)s,
    %(min_price)s, %(modal_price)s, %(max_price)s, %(price_date)s, %(source)s, %(source_url)s, %(is_demo)s, now()
)
ON CONFLICT (market_name, commodity, variety, price_date, source)
DO UPDATE SET
    min_price = EXCLUDED.min_price,
    modal_price = EXCLUDED.modal_price,
    max_price = EXCLUDED.max_price,
    fetched_at = now()
RETURNING id;

-- name: get_agmarknet_commodity
SELECT agmarknet_commodity
FROM crop_configs
WHERE crop = %(crop)s;

-- name: list_latest_prices
SELECT DISTINCT ON (market_name, commodity, variety)
    id, state, district, market_name, commodity, variety,
    min_price, modal_price, max_price, price_date, source, source_url, is_demo, fetched_at
FROM market_prices
WHERE (%(district)s::text IS NULL OR lower(district) = lower(%(district)s))
  AND (%(commodity)s::text IS NULL OR lower(commodity) LIKE lower(%(commodity)s))
ORDER BY market_name, commodity, variety, is_demo ASC, price_date DESC, fetched_at DESC;

-- name: list_price_history
SELECT id, state, district, market_name, commodity, variety,
       min_price, modal_price, max_price, price_date, source, source_url, is_demo, fetched_at
FROM market_prices
WHERE lower(district) = lower(%(district)s)
  AND lower(commodity) LIKE lower(%(commodity)s)
ORDER BY price_date DESC, is_demo ASC, fetched_at DESC
LIMIT %(limit)s;

-- name: get_latest_msp
SELECT id, crop, season_label, price_per_q, window_start, window_end,
       procurement_open, quality_notes, source_url, verified_date, is_demo
FROM msp_rates
WHERE crop = %(crop)s
ORDER BY window_end DESC
LIMIT 1;
