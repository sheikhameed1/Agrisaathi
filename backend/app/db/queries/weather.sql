-- name: insert_weather_snapshot
INSERT INTO weather_snapshots (
    district, lat, lon, forecast, rain_24h_mm, rain_prob_24h, rain_prob_6h,
    wind_max_6h_kmh, temp_min_c, temp_max_c, source, data_time, is_demo, fetched_at
) VALUES (
    %(district)s, %(lat)s, %(lon)s, %(forecast)s::jsonb, %(rain_24h_mm)s, %(rain_prob_24h)s,
    %(rain_prob_6h)s, %(wind_max_6h_kmh)s, %(temp_min_c)s, %(temp_max_c)s,
    %(source)s, %(data_time)s, %(is_demo)s, now()
)
RETURNING id, district, lat, lon, forecast, rain_24h_mm, rain_prob_24h, rain_prob_6h,
          wind_max_6h_kmh, temp_min_c, temp_max_c, source, data_time, is_demo, fetched_at;

-- name: get_latest_weather
SELECT id, district, lat, lon, forecast, rain_24h_mm, rain_prob_24h, rain_prob_6h,
       wind_max_6h_kmh, temp_min_c, temp_max_c, source, data_time, is_demo, fetched_at
FROM weather_snapshots
WHERE lower(district) = lower(%(district)s)
  AND (
    %(lat)s::numeric IS NULL
    OR %(lon)s::numeric IS NULL
    OR (ABS(lat - %(lat)s::numeric) <= 0.1 AND ABS(lon - %(lon)s::numeric) <= 0.1)
  )
ORDER BY is_demo ASC, fetched_at DESC
LIMIT 1;
