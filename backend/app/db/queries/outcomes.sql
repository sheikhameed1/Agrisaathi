-- name: create_outcome
INSERT INTO outcomes (
    farmer_id, plot_id, recommendation_id, channel, sold_qty_q,
    actual_price_q, total_costs, net_take_home, predicted_net_at_advice, sale_date, notes
) VALUES (
    %(farmer_id)s, %(plot_id)s, %(recommendation_id)s, %(channel)s, %(sold_qty_q)s,
    %(actual_price_q)s, %(total_costs)s, %(net_take_home)s, %(predicted_net_at_advice)s, %(sale_date)s, %(notes)s
)
RETURNING id, farmer_id, plot_id, recommendation_id, channel, sold_qty_q,
          actual_price_q, total_costs, net_take_home, predicted_net_at_advice, sale_date, notes, created_at;

-- name: list_outcomes
SELECT o.id, o.farmer_id, o.plot_id, p.name AS plot_name, p.crop, o.recommendation_id,
       o.channel, o.sold_qty_q, o.actual_price_q, o.total_costs, o.net_take_home,
       o.predicted_net_at_advice, o.sale_date, o.notes, o.created_at
FROM outcomes o
JOIN plots p ON p.id = o.plot_id
WHERE o.farmer_id = %(farmer_id)s
  AND (%(plot_id)s::uuid IS NULL OR o.plot_id = %(plot_id)s)
ORDER BY o.sale_date DESC, o.created_at DESC
LIMIT %(limit)s;
