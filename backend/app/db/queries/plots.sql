-- name: list_crop_configs
SELECT crop, display_hi, display_en, agmarknet_commodity,
       supports_cold_storage, supports_msp,
       default_loss_pct, default_storage_rent_q, default_commission_pct,
       default_loading_q, default_transport_q, season_info, notes
FROM crop_configs
ORDER BY crop;

-- name: get_crop_config
SELECT crop, display_hi, display_en, agmarknet_commodity,
       supports_cold_storage, supports_msp,
       default_loss_pct, default_storage_rent_q, default_commission_pct,
       default_loading_q, default_transport_q, season_info, notes
FROM crop_configs
WHERE crop = %(crop)s;

-- name: list_crop_stages
SELECT crop, stage_code, stage_hi, stage_en, min_day, max_day,
       irrigation_sensitive, is_harvest_stage, source_url, source_date
FROM crop_stages
WHERE crop = %(crop)s
ORDER BY min_day;

-- name: list_plots
SELECT id, farmer_id, name, district, state, location_label, lat, lon, crop, variety, sowing_date,
       location_accuracy, area_ha, local_area_unit, local_area_value, bigha_to_ha, quantity_q,
       irrigation_type, storage_access, min_acceptable_price_q,
       price_later_low_q, price_later_expected_q, price_later_high_q,
       cash_needed, cash_by, is_harvested, is_selected, created_at, updated_at
FROM plots
WHERE farmer_id = %(farmer_id)s
ORDER BY is_selected DESC, created_at ASC;

-- name: get_plot
SELECT id, farmer_id, name, district, state, location_label, lat, lon, crop, variety, sowing_date,
       location_accuracy, area_ha, local_area_unit, local_area_value, bigha_to_ha, quantity_q,
       irrigation_type, storage_access, min_acceptable_price_q,
       price_later_low_q, price_later_expected_q, price_later_high_q,
       cash_needed, cash_by, is_harvested, is_selected, created_at, updated_at
FROM plots
WHERE id = %(plot_id)s AND farmer_id = %(farmer_id)s;

-- name: get_selected_plot
SELECT id, farmer_id, name, district, state, location_label, lat, lon, crop, variety, sowing_date,
       location_accuracy, area_ha, local_area_unit, local_area_value, bigha_to_ha, quantity_q,
       irrigation_type, storage_access, min_acceptable_price_q,
       price_later_low_q, price_later_expected_q, price_later_high_q,
       cash_needed, cash_by, is_harvested, is_selected, created_at, updated_at
FROM plots
WHERE farmer_id = %(farmer_id)s AND is_selected = true
LIMIT 1;

-- name: unselect_all_plots
UPDATE plots
SET is_selected = false, updated_at = now()
WHERE farmer_id = %(farmer_id)s AND is_selected = true;

-- name: select_plot
UPDATE plots
SET is_selected = true, updated_at = now()
WHERE id = %(plot_id)s AND farmer_id = %(farmer_id)s
RETURNING id, farmer_id, name, district, state, location_label, lat, lon, crop, variety, sowing_date,
          location_accuracy, area_ha, local_area_unit, local_area_value, bigha_to_ha, quantity_q,
          irrigation_type, storage_access, min_acceptable_price_q,
          price_later_low_q, price_later_expected_q, price_later_high_q,
          cash_needed, cash_by, is_harvested, is_selected, created_at, updated_at;

-- name: create_plot
INSERT INTO plots (
    farmer_id, name, district, state, location_label, lat, lon, crop, variety, sowing_date, location_accuracy,
    area_ha, local_area_unit, local_area_value, bigha_to_ha, quantity_q,
    irrigation_type, storage_access, min_acceptable_price_q,
    price_later_low_q, price_later_expected_q, price_later_high_q,
    cash_needed, cash_by, is_harvested, is_selected
) VALUES (
    %(farmer_id)s, %(name)s, %(district)s, COALESCE(%(state)s, 'Uttar Pradesh'), %(location_label)s, %(lat)s, %(lon)s, %(crop)s, %(variety)s, %(sowing_date)s, %(location_accuracy)s,
    %(area_ha)s, %(local_area_unit)s, %(local_area_value)s, %(bigha_to_ha)s, %(quantity_q)s,
    %(irrigation_type)s, %(storage_access)s, %(min_acceptable_price_q)s,
    %(price_later_low_q)s, %(price_later_expected_q)s, %(price_later_high_q)s,
    %(cash_needed)s, %(cash_by)s, %(is_harvested)s, %(is_selected)s
)
RETURNING id, farmer_id, name, district, state, location_label, lat, lon, crop, variety, sowing_date,
          location_accuracy, area_ha, local_area_unit, local_area_value, bigha_to_ha, quantity_q,
          irrigation_type, storage_access, min_acceptable_price_q,
          price_later_low_q, price_later_expected_q, price_later_high_q,
          cash_needed, cash_by, is_harvested, is_selected, created_at, updated_at;

-- name: update_plot
UPDATE plots
SET name = %(name)s,
    district = %(district)s,
    state = COALESCE(%(state)s, 'Uttar Pradesh'),
    location_label = %(location_label)s,
    lat = %(lat)s,
    lon = %(lon)s,
    location_accuracy = %(location_accuracy)s,
    crop = %(crop)s,
    variety = %(variety)s,
    sowing_date = %(sowing_date)s,
    area_ha = %(area_ha)s,
    local_area_unit = %(local_area_unit)s,
    local_area_value = %(local_area_value)s,
    bigha_to_ha = %(bigha_to_ha)s,
    quantity_q = %(quantity_q)s,
    irrigation_type = %(irrigation_type)s,
    storage_access = %(storage_access)s,
    min_acceptable_price_q = %(min_acceptable_price_q)s,
    price_later_low_q = %(price_later_low_q)s,
    price_later_expected_q = %(price_later_expected_q)s,
    price_later_high_q = %(price_later_high_q)s,
    cash_needed = %(cash_needed)s,
    cash_by = %(cash_by)s,
    is_harvested = %(is_harvested)s,
    updated_at = now()
WHERE id = %(plot_id)s AND farmer_id = %(farmer_id)s
RETURNING id, farmer_id, name, district, state, location_label, lat, lon, crop, variety, sowing_date,
          location_accuracy, area_ha, local_area_unit, local_area_value, bigha_to_ha, quantity_q,
          irrigation_type, storage_access, min_acceptable_price_q,
          price_later_low_q, price_later_expected_q, price_later_high_q,
          cash_needed, cash_by, is_harvested, is_selected, created_at, updated_at;

-- name: delete_plot
DELETE FROM plots
WHERE id = %(plot_id)s AND farmer_id = %(farmer_id)s
RETURNING id;

-- name: count_plots
SELECT count(*)::int AS total FROM plots WHERE farmer_id = %(farmer_id)s;
