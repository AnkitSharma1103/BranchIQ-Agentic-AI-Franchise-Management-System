"""store optional business-specific customer and sale fields"""
from alembic import op
import sqlalchemy as sa

revision = "0007_business_specific_record_details"
down_revision = "0006_franchise_owner_role"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("customers", sa.Column("details", sa.JSON(), nullable=True))
    op.add_column("sales", sa.Column("details", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("sales", "details")
    op.drop_column("customers", "details")
