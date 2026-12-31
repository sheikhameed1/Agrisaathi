-- 001_initial_schema.sql
-- Core relational schema for Agrisaathi (Kanpur Dehat, UP).
-- Conventions: UUID PKs for user-facing entities, timestamptz, numeric(12,2) for money,
-- explicit CHECK constraints, and farmer_id ownership foreign keys.

CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- 1. Farmers & auth sessions (HttpOnly SameSite=Strict cookie + CSRF token)
CREATE TABLE IF NOT EXISTS farmers (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name                text NOT NULL CHECK (char_length(trim(name)) BETWEEN 1 AND 100),
    phone               text NOT NULL UNIQUE CHECK (phone ~ '^[6-9][0-9]{9}$'),
    pin_hash            text NOT NULL,
    language            text NOT NULL DEFAULT 'hi' CHECK (language IN ('hi', 'en')),
    speech_speed        numeric(3,2) NOT NULL DEFAULT 1.00 CHECK (speech_speed BETWEEN 0.60 AND 1.60),
    text_scale          numeric(3,2) NOT NULL DEFAULT 1.00 CHECK (text_scale BETWEEN 0.90 AND 1.50),
    failed_attempts     integer NOT NULL DEFAULT 0 CHECK (failed_attempts >= 0),
    locked_until        timestamptz,
    is_demo             boolean NOT NULL DEFAULT false,
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS sessions (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    farmer_id           uuid NOT NULL REFERENCES farmers(id) ON DELETE CASCADE,
    token_hash          text NOT NULL UNIQUE,
    csrf_token          text NOT NULL,
    user_agent          text,
    expires_at          timestamptz NOT NULL,
    revoked_at          timestamptz,
    created_at          timestamptz NOT NULL DEFAULT now(),
    CHECK (expires_at > created_at)
);

-- 2. Data-driven crop configuration (shared engine, zero crop-branch hardcoding)
CREATE TABLE IF NOT EXISTS crop_configs (
    crop                    text PRIMARY KEY CHECK (crop IN ('wheat', 'paddy', 'potato')),
    display_hi              text NOT NULL,
    display_en              text NOT NULL,
    agmarknet_commodity     text NOT NULL,
    supports_cold_storage   boolean NOT NULL DEFAULT false,
    supports_msp            boolean NOT NULL DEFAULT false,
    default_loss_pct        numeric(5,2) NOT NULL DEFAULT 5.00 CHECK (default_loss_pct BETWEEN 0 AND 50),
    default_storage_rent_q  numeric(10,2) NOT NULL DEFAULT 0.00 CHECK (default_storage_rent_q >= 0),
    default_commission_pct  numeric(5,2) NOT NULL DEFAULT 0.00 CHECK (default_commission_pct BETWEEN 0 AND 20),
    default_loading_q       numeric(10,2) NOT NULL DEFAULT 25.00 CHECK (default_loading_q >= 0),
    default_transport_q     numeric(10,2) NOT NULL DEFAULT 30.00 CHECK (default_transport_q >= 0),
    season_info             jsonb NOT NULL DEFAULT '{}'::jsonb,
    notes                   text,
    updated_at              timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS crop_stages (
    id                      serial PRIMARY KEY,
    crop                    text NOT NULL REFERENCES crop_configs(crop) ON DELETE CASCADE,
    stage_code              text NOT NULL,
    stage_hi                text NOT NULL,
    stage_en                text NOT NULL,
    min_day                 integer NOT NULL CHECK (min_day >= 0),
    max_day                 integer NOT NULL CHECK (max_day >= min_day),
    irrigation_sensitive    boolean NOT NULL DEFAULT false,
    is_harvest_stage        boolean NOT NULL DEFAULT false,
    source_url              text,
    source_date             date,
    UNIQUE (crop, stage_code)
);

CREATE TABLE IF NOT EXISTS msp_rates (
    id                  serial PRIMARY KEY,
    crop                text NOT NULL REFERENCES crop_configs(crop) ON DELETE CASCADE,
    season_label        text NOT NULL,
    price_per_q         numeric(10,2) NOT NULL CHECK (price_per_q > 0),
    window_start        date NOT NULL,
    window_end          date NOT NULL,
    procurement_open    boolean NOT NULL DEFAULT false,
    quality_notes       text,
    source_url          text NOT NULL,
    verified_date       date NOT NULL,
    is_demo             boolean NOT NULL DEFAULT false,
    CHECK (window_end >= window_start),
    UNIQUE (crop, season_label)
);

CREATE TABLE IF NOT EXISTS schemes (
    id                  serial PRIMARY KEY,
    code                text NOT NULL UNIQUE,
    crop                text REFERENCES crop_configs(crop) ON DELETE SET NULL,
    title_hi            text NOT NULL,
    title_en            text NOT NULL,
    summary_hi          text NOT NULL,
    summary_en          text NOT NULL,
    eligibility_rules   jsonb NOT NULL DEFAULT '{}'::jsonb,
    per_q_rate          numeric(10,2) CHECK (per_q_rate IS NULL OR per_q_rate >= 0),
    max_cap             numeric(12,2) CHECK (max_cap IS NULL OR max_cap >= 0),
    portal_url          text NOT NULL,
    verified_date       date NOT NULL,
    active              boolean NOT NULL DEFAULT true,
    is_demo             boolean NOT NULL DEFAULT false
);

-- 3. Farmer plots (one farmer can have multiple plots, one crop each)
CREATE TABLE IF NOT EXISTS plots (
    id                      uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    farmer_id               uuid NOT NULL REFERENCES farmers(id) ON DELETE CASCADE,
    name                    text NOT NULL CHECK (char_length(trim(name)) BETWEEN 1 AND 80),
    district                text NOT NULL DEFAULT 'Kanpur Dehat',
    lat                     numeric(8,5) NOT NULL CHECK (lat BETWEEN -90 AND 90),
    lon                     numeric(8,5) NOT NULL CHECK (lon BETWEEN -180 AND 180),
    crop                    text NOT NULL REFERENCES crop_configs(crop),
    variety                 text,
    sowing_date             date,
    area_ha                 numeric(10,4) NOT NULL CHECK (area_ha > 0 AND area_ha <= 500),
    local_area_unit         text NOT NULL DEFAULT 'bigha' CHECK (local_area_unit IN ('bigha', 'acre', 'hectare')),
    local_area_value        numeric(10,4) CHECK (local_area_value IS NULL OR local_area_value > 0),
    bigha_to_ha             numeric(10,6) CHECK (bigha_to_ha IS NULL OR bigha_to_ha BETWEEN 0.05 AND 1.0),
    quantity_q              numeric(12,2) CHECK (quantity_q IS NULL OR quantity_q >= 0),
    irrigation_type         text CHECK (irrigation_type IS NULL OR irrigation_type IN ('tubewell', 'canal', 'rainfed', 'mixed', 'unknown')),
    storage_access          text CHECK (storage_access IS NULL OR storage_access IN ('none', 'home', 'private_cold_storage', 'cooperative_cold_storage', 'unknown')),
    min_acceptable_price_q  numeric(10,2) CHECK (min_acceptable_price_q IS NULL OR min_acceptable_price_q >= 0),
    cash_needed             numeric(12,2) CHECK (cash_needed IS NULL OR cash_needed >= 0),
    cash_by                 date,
    is_harvested            boolean NOT NULL DEFAULT false,
    is_selected             boolean NOT NULL DEFAULT false,
    created_at              timestamptz NOT NULL DEFAULT now(),
    updated_at              timestamptz NOT NULL DEFAULT now()
);

-- 4. External market & weather snapshots (always labelled with source, date, fetch time)
CREATE TABLE IF NOT EXISTS market_prices (
    id                  bigserial PRIMARY KEY,
    state               text NOT NULL,
    district            text NOT NULL,
    market_name         text NOT NULL,
    commodity           text NOT NULL,
    variety             text NOT NULL DEFAULT 'Other',
    min_price           numeric(10,2) NOT NULL CHECK (min_price >= 0),
    modal_price         numeric(10,2) NOT NULL CHECK (modal_price >= 0),
    max_price           numeric(10,2) NOT NULL CHECK (max_price >= 0),
    price_date          date NOT NULL,
    source              text NOT NULL,
    source_url          text,
    is_demo             boolean NOT NULL DEFAULT false,
    fetched_at          timestamptz NOT NULL DEFAULT now(),
    UNIQUE (market_name, commodity, variety, price_date, source)
);

CREATE TABLE IF NOT EXISTS weather_snapshots (
    id                  bigserial PRIMARY KEY,
    district            text NOT NULL,
    lat                 numeric(8,5) NOT NULL,
    lon                 numeric(8,5) NOT NULL,
    forecast            jsonb NOT NULL,
    rain_24h_mm         numeric(8,2) NOT NULL DEFAULT 0 CHECK (rain_24h_mm >= 0),
    rain_prob_24h       integer NOT NULL DEFAULT 0 CHECK (rain_prob_24h BETWEEN 0 AND 100),
    rain_prob_6h        integer NOT NULL DEFAULT 0 CHECK (rain_prob_6h BETWEEN 0 AND 100),
    wind_max_6h_kmh     numeric(8,2) NOT NULL DEFAULT 0 CHECK (wind_max_6h_kmh >= 0),
    temp_min_c          numeric(5,2),
    temp_max_c          numeric(5,2),
    source              text NOT NULL DEFAULT 'Open-Meteo (non-government)',
    data_time           timestamptz NOT NULL,
    is_demo             boolean NOT NULL DEFAULT false,
    fetched_at          timestamptz NOT NULL DEFAULT now()
);

-- 5. Decision Engine: Recommendations, Farmer Responses, Constraints, Outcomes, Reminders
CREATE TABLE IF NOT EXISTS recommendations (
    id                      uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    farmer_id               uuid NOT NULL REFERENCES farmers(id) ON DELETE CASCADE,
    plot_id                 uuid NOT NULL REFERENCES plots(id) ON DELETE CASCADE,
    parent_id               uuid REFERENCES recommendations(id) ON DELETE SET NULL,
    card_type               text NOT NULL CHECK (card_type IN ('sell_store', 'irrigation', 'spray', 'post_harvest', 'next_season', 'alert')),
    action                  text NOT NULL,
    title_hi                text NOT NULL,
    title_en                text NOT NULL,
    window_start            date,
    window_end              date,
    reasons                 jsonb NOT NULL DEFAULT '[]'::jsonb,
    sources                 jsonb NOT NULL DEFAULT '[]'::jsonb,
    trade_off               text,
    what_changes_advice     text,
    confidence              text NOT NULL CHECK (confidence IN ('high', 'medium', 'low')),
    confidence_why          text NOT NULL,
    inputs_snapshot         jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at              timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS responses (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    recommendation_id   uuid NOT NULL REFERENCES recommendations(id) ON DELETE CASCADE,
    farmer_id           uuid NOT NULL REFERENCES farmers(id) ON DELETE CASCADE,
    choice              text NOT NULL CHECK (choice IN ('accept', 'reject', 'edit', 'remind')),
    reason_code         text,
    reason_text         text,
    remind_on           date,
    created_at          timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS constraints (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    farmer_id           uuid NOT NULL REFERENCES farmers(id) ON DELETE CASCADE,
    plot_id             uuid REFERENCES plots(id) ON DELETE CASCADE,
    type                text NOT NULL CHECK (type IN ('cash_needed', 'equipment_unavailable', 'storage_unavailable', 'labour_unavailable', 'other')),
    detail              jsonb NOT NULL DEFAULT '{}'::jsonb,
    status              text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'removed', 'expired')),
    origin_response_id  uuid REFERENCES responses(id) ON DELETE SET NULL,
    confirmed_at        timestamptz NOT NULL DEFAULT now(),
    expires_on          date NOT NULL,
    active              boolean NOT NULL DEFAULT true,
    created_at          timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS outcomes (
    id                      uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    farmer_id               uuid NOT NULL REFERENCES farmers(id) ON DELETE CASCADE,
    plot_id                 uuid NOT NULL REFERENCES plots(id) ON DELETE CASCADE,
    recommendation_id       uuid REFERENCES recommendations(id) ON DELETE SET NULL,
    channel                 text NOT NULL CHECK (channel IN ('mandi', 'procurement', 'cold_store', 'home_sale', 'other')),
    sold_qty_q              numeric(12,2) NOT NULL CHECK (sold_qty_q > 0),
    actual_price_q          numeric(10,2) NOT NULL CHECK (actual_price_q >= 0),
    total_costs             numeric(12,2) NOT NULL DEFAULT 0 CHECK (total_costs >= 0),
    net_take_home           numeric(12,2) NOT NULL,
    predicted_net_at_advice numeric(12,2),
    sale_date               date NOT NULL,
    notes                   text,
    created_at              timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS reminders (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    farmer_id           uuid NOT NULL REFERENCES farmers(id) ON DELETE CASCADE,
    plot_id             uuid REFERENCES plots(id) ON DELETE CASCADE,
    recommendation_id   uuid REFERENCES recommendations(id) ON DELETE SET NULL,
    title               text NOT NULL CHECK (char_length(trim(title)) BETWEEN 1 AND 160),
    due_on              date NOT NULL,
    status              text NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'done', 'dismissed')),
    created_at          timestamptz NOT NULL DEFAULT now()
);

-- 6. AI Chat, Tool Audit Logs, Two-Step Pending Actions, Undo Pointer
CREATE TABLE IF NOT EXISTS chat_messages (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    farmer_id           uuid NOT NULL REFERENCES farmers(id) ON DELETE CASCADE,
    plot_id             uuid REFERENCES plots(id) ON DELETE SET NULL,
    role                text NOT NULL CHECK (role IN ('user', 'assistant')),
    content             text NOT NULL,
    safety_flag         text,
    metadata            jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at          timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS tool_logs (
    id                  bigserial PRIMARY KEY,
    farmer_id           uuid NOT NULL REFERENCES farmers(id) ON DELETE CASCADE,
    request_id          text NOT NULL,
    tool_name           text NOT NULL,
    args_json           jsonb NOT NULL DEFAULT '{}'::jsonb,
    result_status       text NOT NULL,
    latency_ms          integer,
    error_text          text,
    created_at          timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS pending_actions (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    farmer_id           uuid NOT NULL REFERENCES farmers(id) ON DELETE CASCADE,
    action_type         text NOT NULL CHECK (action_type IN (
        'add_plot', 'update_plot', 'respond_to_card', 'set_reminder',
        'record_constraint', 'remove_constraint', 'record_outcome'
    )),
    payload_json        jsonb NOT NULL,
    summary_hi          text NOT NULL,
    summary_en          text NOT NULL,
    status              text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'confirmed', 'cancelled', 'expired')),
    expires_at          timestamptz NOT NULL,
    confirmed_at        timestamptz,
    created_at          timestamptz NOT NULL DEFAULT now(),
    CHECK (expires_at > created_at)
);

CREATE TABLE IF NOT EXISTS undo_events (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    farmer_id           uuid NOT NULL REFERENCES farmers(id) ON DELETE CASCADE,
    entity_type         text NOT NULL,
    entity_id           uuid NOT NULL,
    operation           text NOT NULL CHECK (operation IN ('create', 'update', 'delete')),
    previous_state      jsonb,
    used                boolean NOT NULL DEFAULT false,
    expires_at          timestamptz NOT NULL,
    created_at          timestamptz NOT NULL DEFAULT now()
);
