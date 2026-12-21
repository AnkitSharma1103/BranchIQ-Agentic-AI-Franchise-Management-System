"""Add email OTP authentication and verification."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision = "0008_email_otp_auth"
down_revision = "0007_business_specific_record_details"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)

    # 1. Add email_verified_at only if missing
    user_columns = [col["name"] for col in inspector.get_columns("users")]
    if "email_verified_at" not in user_columns:
        op.add_column(
            "users",
            sa.Column(
                "email_verified_at",
                sa.DateTime(timezone=True),
                nullable=True,
            ),
        )

    # 2. Create email_otps table only if missing
    existing_tables = inspector.get_table_names()
    if "email_otps" not in existing_tables:
        op.create_table(
            "email_otps",
            sa.Column("id", sa.Uuid(), nullable=False),
            sa.Column("email", sa.String(160), nullable=False),
            sa.Column("purpose", sa.String(30), nullable=False),
            sa.Column("account_scope", sa.String(80), nullable=False),
            sa.Column("business_id", sa.Uuid(), nullable=True),
            sa.Column("user_id", sa.Uuid(), nullable=True),
            sa.Column("otp_hash", sa.String(64), nullable=False),
            sa.Column(
                "attempts",
                sa.Integer(),
                server_default="0",
                nullable=False,
            ),
            sa.Column(
                "expires_at",
                sa.DateTime(timezone=True),
                nullable=False,
            ),
            sa.Column(
                "verified_at",
                sa.DateTime(timezone=True),
                nullable=True,
            ),
            sa.Column("token_hash", sa.String(64), nullable=True),
            sa.Column(
                "token_expires_at",
                sa.DateTime(timezone=True),
                nullable=True,
            ),
            sa.Column(
                "consumed_at",
                sa.DateTime(timezone=True),
                nullable=True,
            ),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
            ),
            sa.PrimaryKeyConstraint("id"),
            sa.ForeignKeyConstraint(
                ["business_id"],
                ["businesses.id"],
                ondelete="CASCADE",
            ),
            sa.ForeignKeyConstraint(
                ["user_id"],
                ["users.id"],
                ondelete="CASCADE",
            ),
            sa.UniqueConstraint(
                "email",
                "purpose",
                "account_scope",
                name="uq_email_otp_scope",
            ),
            sa.UniqueConstraint("token_hash"),
            sa.CheckConstraint(
                "purpose in ('email_verification','password_reset')",
                name="ck_email_otp_purpose",
            ),
            sa.CheckConstraint(
                "attempts >= 0",
                name="ck_email_otp_attempts",
            ),
        )

    # 3. Create indexes only if missing
    existing_indexes = {
        idx["name"] for idx in inspector.get_indexes("email_otps")
    }
    if "ix_email_otps_email" not in existing_indexes:
        op.create_index(
            "ix_email_otps_email",
            "email_otps",
            ["email"],
        )

    if "ix_email_otps_business_id" not in existing_indexes:
        op.create_index(
            "ix_email_otps_business_id",
            "email_otps",
            ["business_id"],
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)

    if "email_otps" in inspector.get_table_names():
        existing_indexes = {
            idx["name"] for idx in inspector.get_indexes("email_otps")
        }
        if "ix_email_otps_business_id" in existing_indexes:
            op.drop_index(
                "ix_email_otps_business_id",
                table_name="email_otps",
            )
        if "ix_email_otps_email" in existing_indexes:
            op.drop_index(
                "ix_email_otps_email",
                table_name="email_otps",
            )
        op.drop_table("email_otps")

    user_columns = [col["name"] for col in inspector.get_columns("users")]
    if "email_verified_at" in user_columns:
        op.drop_column("users", "email_verified_at")
