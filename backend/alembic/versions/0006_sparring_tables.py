"""add holes and rule_proposals

Revision ID: 0006_sparring_tables
Revises: 0005_agentic_tables
Create Date: 2026-12-21
"""

from alembic import op
import sqlalchemy as sa

revision = "0006_sparring_tables"
down_revision = "0005_agentic_tables"
branch_labels = None
depends_on = None


def _schema():
    return None if op.get_bind().dialect.name == "sqlite" else "fraudguard"


def upgrade():
    schema, now = _schema(), sa.func.now()
    op.create_table(
        "holes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.String(), nullable=False),
        sa.Column("key", sa.String(), nullable=False),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("bypasses", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("exposure", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("example", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=now, nullable=True),
        sa.PrimaryKeyConstraint("id"),
        schema=schema,
    )
    op.create_index("ix_holes_user_id", "holes", ["user_id"], schema=schema)
    op.create_table(
        "rule_proposals",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.String(), nullable=False),
        sa.Column("hole_key", sa.String(), nullable=False),
        sa.Column("rule", sa.Text(), nullable=False),
        sa.Column("description", sa.String(), nullable=False),
        sa.Column("backtest", sa.Text(), nullable=True),
        sa.Column("status", sa.String(), nullable=False, server_default="proposed"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=now, nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        schema=schema,
    )
    op.create_index("ix_rule_proposals_user_id", "rule_proposals", ["user_id"], schema=schema)
    op.create_index("ix_rule_proposals_status", "rule_proposals", ["status"], schema=schema)


def downgrade():
    schema = _schema()
    op.drop_table("rule_proposals", schema=schema)
    op.drop_table("holes", schema=schema)
