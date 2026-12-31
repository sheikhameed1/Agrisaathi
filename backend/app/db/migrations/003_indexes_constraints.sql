-- 003_indexes_constraints.sql
-- Performance indexes and integrity guards.

-- At most one selected plot per farmer
CREATE UNIQUE INDEX IF NOT EXISTS idx_plots_one_selected_per_farmer
    ON plots (farmer_id) WHERE is_selected = true;

CREATE INDEX IF NOT EXISTS idx_plots_farmer_id ON plots (farmer_id);
CREATE INDEX IF NOT EXISTS idx_sessions_farmer_active ON sessions (farmer_id) WHERE revoked_at IS NULL;
CREATE INDEX IF NOT EXISTS idx_market_prices_lookup ON market_prices (district, commodity, price_date DESC);
CREATE INDEX IF NOT EXISTS idx_weather_lookup ON weather_snapshots (district, fetched_at DESC);
CREATE INDEX IF NOT EXISTS idx_recommendations_farmer_plot ON recommendations (farmer_id, plot_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_responses_rec ON responses (recommendation_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_constraints_farmer_active ON constraints (farmer_id, expires_on) WHERE active = true AND status = 'active';
CREATE INDEX IF NOT EXISTS idx_outcomes_farmer_plot ON outcomes (farmer_id, plot_id, sale_date DESC);
CREATE INDEX IF NOT EXISTS idx_reminders_farmer_open ON reminders (farmer_id, due_on) WHERE status = 'open';
CREATE INDEX IF NOT EXISTS idx_chat_messages_farmer ON chat_messages (farmer_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_pending_actions_farmer_pending ON pending_actions (farmer_id, expires_at) WHERE status = 'pending';
CREATE INDEX IF NOT EXISTS idx_knowledge_docs_filter ON knowledge_documents (approved, crop, district, issue_date DESC);
CREATE INDEX IF NOT EXISTS idx_tool_logs_farmer_time ON tool_logs (farmer_id, created_at DESC);
