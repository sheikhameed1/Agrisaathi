-- name: insert_chat_message
INSERT INTO chat_messages (farmer_id, plot_id, role, content, safety_flag, metadata, created_at)
VALUES (%(farmer_id)s, %(plot_id)s, %(role)s, %(content)s, %(safety_flag)s, %(metadata)s::jsonb, clock_timestamp())
RETURNING id, farmer_id, plot_id, role, content, safety_flag, metadata, created_at;

-- name: list_recent_chat_messages
SELECT id, farmer_id, plot_id, role, content, safety_flag, metadata, created_at
FROM chat_messages
WHERE farmer_id = %(farmer_id)s
ORDER BY created_at DESC, CASE role WHEN 'assistant' THEN 0 ELSE 1 END
LIMIT %(limit)s;

-- name: list_all_chat_messages
SELECT id, farmer_id, plot_id, role, content, safety_flag, metadata, created_at
FROM chat_messages
WHERE farmer_id = %(farmer_id)s
ORDER BY created_at ASC, CASE role WHEN 'assistant' THEN 1 ELSE 0 END;

-- name: delete_chat_message
DELETE FROM chat_messages
WHERE id = %(message_id)s AND farmer_id = %(farmer_id)s
RETURNING id;

-- name: list_pending_actions
SELECT id, farmer_id, action_type, payload_json, summary_hi, summary_en,
       CASE WHEN status = 'pending' AND expires_at <= now() THEN 'expired' ELSE status END AS status,
       expires_at, confirmed_at, created_at
FROM pending_actions
WHERE farmer_id = %(farmer_id)s
  AND status IN ('pending', 'expired')
ORDER BY created_at DESC
LIMIT 20;

-- name: insert_tool_log
INSERT INTO tool_logs (farmer_id, request_id, tool_name, args_json, result_status, latency_ms, error_text)
VALUES (%(farmer_id)s, %(request_id)s, %(tool_name)s, %(args_json)s::jsonb, %(result_status)s, %(latency_ms)s, %(error_text)s);

-- name: create_pending_action
INSERT INTO pending_actions (farmer_id, action_type, payload_json, summary_hi, summary_en, expires_at)
VALUES (%(farmer_id)s, %(action_type)s, %(payload_json)s::jsonb, %(summary_hi)s, %(summary_en)s, %(expires_at)s)
RETURNING id, farmer_id, action_type, payload_json, summary_hi, summary_en, status, expires_at, created_at;

-- name: get_pending_action_for_update
SELECT id, farmer_id, action_type, payload_json, summary_hi, summary_en, status, expires_at, confirmed_at, created_at
FROM pending_actions
WHERE id = %(action_id)s AND farmer_id = %(farmer_id)s
FOR UPDATE;

-- name: mark_pending_action_status
UPDATE pending_actions
SET status = %(status)s,
    confirmed_at = CASE WHEN %(status)s = 'confirmed' THEN now() ELSE confirmed_at END
WHERE id = %(action_id)s AND farmer_id = %(farmer_id)s
RETURNING id, action_type, status, confirmed_at;
