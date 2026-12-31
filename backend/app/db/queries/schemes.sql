-- name: list_active_schemes
SELECT id, code, crop, title_hi, title_en, summary_hi, summary_en,
       eligibility_rules, per_q_rate, max_cap, portal_url, verified_date, active, is_demo
FROM schemes
WHERE active = true
ORDER BY id ASC;
