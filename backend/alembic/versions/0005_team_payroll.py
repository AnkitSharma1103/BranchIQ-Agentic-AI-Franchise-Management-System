"""add team salary and payroll amounts"""
from alembic import op
import sqlalchemy as sa

revision = "0005_team_payroll"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    for table in ("users", "employees"):
        op.add_column(table, sa.Column("monthly_salary", sa.Numeric(12, 2), nullable=False, server_default="0"))
        op.add_column(table, sa.Column("payroll_amount", sa.Numeric(12, 2), nullable=False, server_default="0"))
    op.execute("UPDATE users SET monthly_salary = CASE role WHEN 'MANAGER' THEN 39000 WHEN 'STAFF' THEN 24000 ELSE 0 END, payroll_amount = CASE role WHEN 'MANAGER' THEN 39000 WHEN 'STAFF' THEN 24000 ELSE 0 END")
    op.execute("UPDATE employees SET monthly_salary = CASE WHEN LOWER(position) LIKE '%supervisor%' OR LOWER(position) LIKE '%senior%' THEN 30000 ELSE 24000 END, payroll_amount = CASE WHEN LOWER(position) LIKE '%supervisor%' OR LOWER(position) LIKE '%senior%' THEN 30000 ELSE 24000 END")


def downgrade() -> None:
    for table in ("employees", "users"):
        op.drop_column(table, "payroll_amount")
        op.drop_column(table, "monthly_salary")
