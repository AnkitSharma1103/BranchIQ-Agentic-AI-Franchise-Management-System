"""allow franchise owners with outlet-scoped access"""
from alembic import op

revision = "0006_franchise_owner_role"
down_revision = "0005_team_payroll"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("ck_user_role", "users", type_="check")
    op.create_check_constraint(
        "ck_user_role", "users", "role in ('OWNER','FRANCHISE_OWNER','MANAGER','STAFF')"
    )


def downgrade() -> None:
    op.execute("UPDATE users SET role = 'MANAGER' WHERE role = 'FRANCHISE_OWNER'")
    op.drop_constraint("ck_user_role", "users", type_="check")
    op.create_check_constraint("ck_user_role", "users", "role in ('OWNER','MANAGER','STAFF')")
