-- name: create_farmer
INSERT INTO farmers (name, phone, pin_hash, language, is_demo)
VALUES (%(name)s, %(phone)s, %(pin_hash)s, %(language)s, false)
RETURNING id, name, phone, language, speech_speed, text_scale, is_demo, created_at;

-- name: get_farmer_by_phone
SELECT id, name, phone, pin_hash, language, speech_speed, text_scale,
       failed_attempts, locked_until, is_demo, created_at, updated_at
FROM farmers
WHERE phone = %(phone)s;

-- name: get_farmer_by_id
SELECT id, name, phone, language, speech_speed, text_scale,
       is_demo, created_at, updated_at
FROM farmers
WHERE id = %(farmer_id)s;

-- name: get_farmer_pin_hash
SELECT id, pin_hash, failed_attempts, locked_until
FROM farmers
WHERE id = %(farmer_id)s;

-- name: record_failed_login
UPDATE farmers
SET failed_attempts = failed_attempts + 1,
    locked_until = CASE
        WHEN failed_attempts + 1 >= %(max_attempts)s THEN %(locked_until)s
        ELSE locked_until
    END,
    updated_at = now()
WHERE id = %(farmer_id)s
RETURNING failed_attempts, locked_until;

-- name: reset_failed_login
UPDATE farmers
SET failed_attempts = 0,
    locked_until = NULL,
    updated_at = now()
WHERE id = %(farmer_id)s;

-- name: update_farmer_preferences
UPDATE farmers
SET name = COALESCE(%(name)s, name),
    language = COALESCE(%(language)s, language),
    speech_speed = COALESCE(%(speech_speed)s, speech_speed),
    text_scale = COALESCE(%(text_scale)s, text_scale),
    updated_at = now()
WHERE id = %(farmer_id)s
RETURNING id, name, phone, language, speech_speed, text_scale, is_demo, created_at, updated_at;

-- name: update_farmer_pin
UPDATE farmers
SET pin_hash = %(pin_hash)s,
    failed_attempts = 0,
    locked_until = NULL,
    updated_at = now()
WHERE id = %(farmer_id)s;

-- name: delete_farmer_account
DELETE FROM farmers
WHERE id = %(farmer_id)s;

-- name: create_session
INSERT INTO sessions (farmer_id, token_hash, csrf_token, user_agent, expires_at)
VALUES (%(farmer_id)s, %(token_hash)s, %(csrf_token)s, %(user_agent)s, %(expires_at)s)
RETURNING id, farmer_id, csrf_token, expires_at, created_at;

-- name: get_active_session
SELECT s.id, s.farmer_id, s.csrf_token, s.expires_at,
       f.name, f.phone, f.language, f.speech_speed, f.text_scale, f.is_demo
FROM sessions s
JOIN farmers f ON f.id = s.farmer_id
WHERE s.token_hash = %(token_hash)s
  AND s.revoked_at IS NULL
  AND s.expires_at > now();

-- name: revoke_session_by_hash
UPDATE sessions
SET revoked_at = now()
WHERE token_hash = %(token_hash)s
  AND revoked_at IS NULL;

-- name: revoke_all_farmer_sessions
UPDATE sessions
SET revoked_at = now()
WHERE farmer_id = %(farmer_id)s
  AND revoked_at IS NULL;
