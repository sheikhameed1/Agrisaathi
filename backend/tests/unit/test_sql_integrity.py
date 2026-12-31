"""Verify raw SQL migration numbering and named query files load cleanly."""

from pathlib import Path

from app.db.sql_loader import QUERIES_DIR, load_queries

MIGRATIONS_DIR = Path(__file__).resolve().parent.parent.parent / "app" / "db" / "migrations"


def test_migrations_are_numbered_and_non_empty() -> None:
    files = sorted(MIGRATIONS_DIR.glob("*.sql"))
    assert len(files) >= 3
    for i, f in enumerate(files, start=1):
        assert f.name.startswith(f"{i:03d}_"), f"Unexpected migration name: {f.name}"
        content = f.read_text(encoding="utf-8").strip()
        assert len(content) > 50


def test_all_query_files_parse_named_statements() -> None:
    files = sorted(QUERIES_DIR.glob("*.sql"))
    assert len(files) == 10
    for f in files:
        queries = load_queries(f.name)
        assert queries, f"No named queries found in {f.name}"
        for name, sql in queries.items():
            assert len(sql) > 10, f"Query {name} in {f.name} is empty"
            assert ";" in sql or "SELECT" in sql.upper() or "INSERT" in sql.upper()


def test_key_queries_reference_farmer_ownership() -> None:
    plots = load_queries("plots.sql")
    for qname in ("list_plots", "get_plot", "update_plot", "delete_plot", "select_plot"):
        assert "farmer_id = %(farmer_id)s" in plots[qname], f"{qname} missing farmer_id isolation"

    constraints = load_queries("constraints.sql")
    for qname in ("list_active_constraints", "get_constraint_by_id", "remove_constraint"):
        assert "farmer_id = %(farmer_id)s" in constraints[qname], f"{qname} missing farmer_id isolation"


def test_chat_messages_have_stable_turn_timestamps_and_order() -> None:
    chat = load_queries("chat.sql")
    assert "clock_timestamp()" in chat["insert_chat_message"]
    assert "CASE role WHEN 'assistant' THEN 0 ELSE 1 END" in chat["list_recent_chat_messages"]
