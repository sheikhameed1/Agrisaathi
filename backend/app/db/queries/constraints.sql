-- name: expire_stale_constraints
UPDATE constraints
SET status = 'expired', active = false
WHERE farmer_id = %(farmer_id)s
  AND status = 'active'
  AND active = true
  AND expires_on < CURRENT_DATE;

-- name: list_active_constraints
SELECT id, farmer_id, plot_id, type, detail, status, origin_response_id, confirmed_at, expires_on, active, created_at
FROM constraints
WHERE farmer_id = %(farmer_id)s
  AND active = true
  AND status = 'active'
  AND expires_on >= CURRENT_DATE
  AND (%(plot_id)s::uuid IS NULL OR plot_id IS NULL OR plot_id = %(plot_id)s)
ORDER BY created_at DESC;

-- name: create_constraint
INSERT INTO constraints (
    farmer_id, plot_id, type, detail, status, origin_response_id, confirmed_at, expires_on, active
) VALUES (
    %(farmer_id)s, %(plot_id)s, %(type)s, %(detail)s::jsonb, 'active', %(origin_response_id)s, now(), %(expires_on)s, true
)
RETURNING id, farmer_id, plot_id, type, detail, status, origin_response_id, confirmed_at, expires_on, active, created_at;

-- name: get_constraint_by_id
SELECT id, farmer_id, plot_id, type, detail, status, origin_response_id, confirmed_at, expires_on, active, created_at
FROM constraints
WHERE id = %(constraint_id)s AND farmer_id = %(farmer_id)s;

-- name: remove_constraint
UPDATE constraints
SET status = 'removed', active = false
WHERE id = %(constraint_id)s AND farmer_id = %(farmer_id)s
RETURNING id, status, active;

-- name: restore_constraint
UPDATE constraints
SET status = 'active', active = true
WHERE id = %(constraint_id)s AND farmer_id = %(farmer_id)s
RETURNING id, farmer_id, plot_id, type, detail, status, origin_response_id, confirmed_at, expires_on, active, created_at;
