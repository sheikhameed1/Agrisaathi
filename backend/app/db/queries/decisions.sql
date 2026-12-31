-- name: insert_recommendation
INSERT INTO recommendations (
    farmer_id, plot_id, parent_id, card_type, action, title_hi, title_en,
    window_start, window_end, reasons, sources, trade_off, what_changes_advice,
    confidence, confidence_why, inputs_snapshot
) VALUES (
    %(farmer_id)s, %(plot_id)s, %(parent_id)s, %(card_type)s, %(action)s, %(title_hi)s, %(title_en)s,
    %(window_start)s, %(window_end)s, %(reasons)s::jsonb, %(sources)s::jsonb, %(trade_off)s, %(what_changes_advice)s,
    %(confidence)s, %(confidence_why)s, %(inputs_snapshot)s::jsonb
)
RETURNING id, farmer_id, plot_id, parent_id, card_type, action, title_hi, title_en,
          window_start, window_end, reasons, sources, trade_off, what_changes_advice,
          confidence, confidence_why, inputs_snapshot, created_at;

-- name: get_latest_recommendation
SELECT id, farmer_id, plot_id, parent_id, card_type, action, title_hi, title_en,
       window_start, window_end, reasons, sources, trade_off, what_changes_advice,
       confidence, confidence_why, inputs_snapshot, created_at
FROM recommendations
WHERE farmer_id = %(farmer_id)s AND plot_id = %(plot_id)s
ORDER BY created_at DESC
LIMIT 1;

-- name: get_recommendation_by_id
SELECT id, farmer_id, plot_id, parent_id, card_type, action, title_hi, title_en,
       window_start, window_end, reasons, sources, trade_off, what_changes_advice,
       confidence, confidence_why, inputs_snapshot, created_at
FROM recommendations
WHERE id = %(recommendation_id)s AND farmer_id = %(farmer_id)s;

-- name: list_recommendation_history
SELECT r.id, r.farmer_id, r.plot_id, p.name AS plot_name, p.crop, r.parent_id,
       r.card_type, r.action, r.title_hi, r.title_en,
       r.window_start, r.window_end, r.reasons, r.sources, r.trade_off,
       r.what_changes_advice, r.confidence, r.confidence_why, r.inputs_snapshot, r.created_at,
       resp.choice AS last_choice, resp.reason_code AS last_reason_code, resp.reason_text AS last_reason_text
FROM recommendations r
JOIN plots p ON p.id = r.plot_id
LEFT JOIN LATERAL (
    SELECT choice, reason_code, reason_text
    FROM responses
    WHERE recommendation_id = r.id
    ORDER BY created_at DESC
    LIMIT 1
) resp ON true
WHERE r.farmer_id = %(farmer_id)s
  AND (%(plot_id)s::uuid IS NULL OR r.plot_id = %(plot_id)s)
ORDER BY r.created_at DESC
LIMIT %(limit)s;

-- name: insert_response
INSERT INTO responses (recommendation_id, farmer_id, choice, reason_code, reason_text, remind_on)
VALUES (%(recommendation_id)s, %(farmer_id)s, %(choice)s, %(reason_code)s, %(reason_text)s, %(remind_on)s)
RETURNING id, recommendation_id, farmer_id, choice, reason_code, reason_text, remind_on, created_at;

-- name: list_open_sell_store_cards
SELECT r.id, r.plot_id, p.name AS plot_name, p.crop, p.district,
       r.action, r.title_hi, r.title_en, r.inputs_snapshot, r.created_at
FROM recommendations r
JOIN plots p ON p.id = r.plot_id
LEFT JOIN LATERAL (
    SELECT choice FROM responses WHERE recommendation_id = r.id ORDER BY created_at DESC LIMIT 1
) resp ON true
WHERE r.farmer_id = %(farmer_id)s
  AND r.card_type = 'sell_store'
  AND (resp.choice IS NULL OR resp.choice IN ('remind', 'edit'))
ORDER BY r.created_at DESC
LIMIT 10;

-- name: create_reminder
INSERT INTO reminders (farmer_id, plot_id, recommendation_id, title, due_on)
VALUES (%(farmer_id)s, %(plot_id)s, %(recommendation_id)s, %(title)s, %(due_on)s)
RETURNING id, farmer_id, plot_id, recommendation_id, title, due_on, status, created_at;

-- name: list_reminders
SELECT id, farmer_id, plot_id, recommendation_id, title, due_on, status, created_at
FROM reminders
WHERE farmer_id = %(farmer_id)s
  AND (%(only_open)s::boolean = false OR status = 'open')
ORDER BY due_on ASC, created_at DESC;

-- name: update_reminder_status
UPDATE reminders
SET status = %(status)s
WHERE id = %(reminder_id)s AND farmer_id = %(farmer_id)s
RETURNING id, farmer_id, plot_id, recommendation_id, title, due_on, status, created_at;

-- name: insert_undo_event
INSERT INTO undo_events (farmer_id, entity_type, entity_id, operation, previous_state, expires_at)
VALUES (%(farmer_id)s, %(entity_type)s, %(entity_id)s, %(operation)s, %(previous_state)s::jsonb, %(expires_at)s)
RETURNING id, entity_type, entity_id, operation, expires_at;

-- name: get_last_undo_event
SELECT id, farmer_id, entity_type, entity_id, operation, previous_state, used, expires_at, created_at
FROM undo_events
WHERE farmer_id = %(farmer_id)s
  AND used = false
  AND expires_at > now()
ORDER BY created_at DESC
LIMIT 1;

-- name: mark_undo_used
UPDATE undo_events SET used = true WHERE id = %(undo_id)s AND farmer_id = %(farmer_id)s;
