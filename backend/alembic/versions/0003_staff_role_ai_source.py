"""staff role, invitation role, ai run source

Revision ID: 0003
Revises: 0002
"""
import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("invitations", sa.Column("role", sa.String(20), nullable=False, server_default="MANAGER"))
    op.add_column("ai_agent_runs", sa.Column("source", sa.String(20), nullable=True))
    op.drop_constraint("ck_user_role", "users", type_="check")
    op.create_check_constraint("ck_user_role", "users", "role in ('OWNER','MANAGER','STAFF')")


def downgrade():
    op.drop_constraint("ck_user_role", "users", type_="check")
    op.create_check_constraint("ck_user_role", "users", "role in ('OWNER','MANAGER')")
    op.drop_column("ai_agent_runs", "source")
    op.drop_column("invitations", "role")
