"""add transaction_details, outcomes, case_files

Revision ID: 0005_agentic_tables
Revises: 0004_add_rules_engine_settings
Create Date: 2026-12-21
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0005_agentic_tables"
down_revision = "0004_add_rules_engine_settings"
branch_labels = None
depends_on = None


def _is_sqlite() -> bool:
    return op.get_bind().dialect.name == "sqlite"


def upgrade():
    schema = None if _is_sqlite() else "fraudguard"
    tx_fk = "transactions.id" if _is_sqlite() else "fraudguard.transactions.id"
    tx_id_type = sa.String() if _is_sqlite() else postgresql.UUID(as_uuid=False)
    now = sa.func.now()

    def tx_col():
        return sa.Column("tx_id", tx_id_type, nullable=False)

    op.create_table(
        "transaction_details",
        tx_col(),
        sa.Column("merchant", sa.String(), nullable=True),
        sa.Column("category", sa.String(), nullable=True),
        sa.Column("customer_ref", sa.String(), nullable=True),
        sa.Column("initiator_type", sa.String(), nullable=True),
        sa.Column("agent_id", sa.String(), nullable=True),
        sa.Column("txn_time", sa.String(), nullable=True),
        sa.Column("ml_score", sa.Integer(), nullable=True),
        sa.Column("rule_hits", sa.Text(), nullable=True),
        sa.Column("status", sa.String(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=now, nullable=True),
        sa.ForeignKeyConstraint(["tx_id"], [tx_fk], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("tx_id"),
        schema=schema,
    )
    op.create_index("ix_transaction_details_customer_ref", "transaction_details", ["customer_ref"], schema=schema)
    op.create_index("ix_transaction_details_agent_id", "transaction_details", ["agent_id"], schema=schema)

    op.create_table(
        "outcomes",
        tx_col(),
        sa.Column("label", sa.String(), nullable=False),
        sa.Column("source", sa.String(), nullable=False, server_default="analyst"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=now, nullable=True),
        sa.ForeignKeyConstraint(["tx_id"], [tx_fk], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("tx_id"),
        schema=schema,
    )

    op.create_table(
        "case_files",
        tx_col(),
        sa.Column("user_id", sa.String(), nullable=False),
        sa.Column("status", sa.String(), nullable=False, server_default="pending"),
        sa.Column("recommendation", sa.String(), nullable=True),
        sa.Column("body", sa.Text(), nullable=True),
        sa.Column("model", sa.String(), nullable=True),
        sa.Column("error", sa.String(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=now, nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=now, nullable=True),
        sa.ForeignKeyConstraint(["tx_id"], [tx_fk], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("tx_id"),
        schema=schema,
    )
    op.create_index("ix_case_files_user_id", "case_files", ["user_id"], schema=schema)


def downgrade():
    schema = None if _is_sqlite() else "fraudguard"
    op.drop_index("ix_case_files_user_id", table_name="case_files", schema=schema)
    op.drop_table("case_files", schema=schema)
    op.drop_table("outcomes", schema=schema)
    op.drop_index("ix_transaction_details_agent_id", table_name="transaction_details", schema=schema)
    op.drop_index("ix_transaction_details_customer_ref", table_name="transaction_details", schema=schema)
    op.drop_table("transaction_details", schema=schema)
