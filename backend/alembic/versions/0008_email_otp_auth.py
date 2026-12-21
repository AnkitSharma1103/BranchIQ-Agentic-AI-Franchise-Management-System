
"""Add email OTP authentication and verification."""

from alembic import op
import sqlalchemy as sa


revision = "0008_email_otp_auth"
down_revision = "0007_business_specific_record_details"
branch_labels = None
depends_on = None


def upgrade() -> None:

    op.add_column(
        "users",
        sa.Column(
            "email_verified_at",
            sa.DateTime(timezone=True),
            nullable=True
        )
    )

    op.create_table(
        "email_otps",

        sa.Column("id", sa.Uuid(), nullable=False),

        sa.Column("email", sa.String(160), nullable=False),

        sa.Column("purpose", sa.String(30), nullable=False),

        sa.Column(
            "account_scope", sa.String(80), nullable=False
        ),

        sa.Column("business_id", sa.Uuid(), nullable=True),

        sa.Column("user_id", sa.Uuid(), nullable=True),

        sa.Column("otp_hash", sa.String(64), nullable=False),

        sa.Column(
            "attempts",
            sa.Integer(),
            server_default="0",
            nullable=False
        ),

        sa.Column(
            "expires_at",
            sa.DateTime(timezone=True),
            nullable=False
        ),

        sa.Column(
            "verified_at",
            sa.DateTime(timezone=True),
            nullable=True
        ),

        sa.Column("token_hash", sa.String(64), nullable=True),

        sa.Column(
            "token_expires_at",
            sa.DateTime(timezone=True),
            nullable=True
        ),

        sa.Column(
            "consumed_at",
            sa.DateTime(timezone=True),
            nullable=True
        ),

        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False
        ),

        sa.PrimaryKeyConstraint("id"),

        sa.ForeignKeyConstraint(
            ["business_id"],
            ["businesses.id"],
            ondelete="CASCADE"
        ),

        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            ondelete="CASCADE"
        ),

        sa.UniqueConstraint(
            "email", "purpose", "account_scope",
            name="uq_email_otp_scope"
        ),

        sa.UniqueConstraint("token_hash"),

        sa.CheckConstraint(
            "purpose in ('email_verification','password_reset')",
            name="ck_email_otp_purpose"
        ),

        sa.CheckConstraint(
            "attempts >= 0",
            name="ck_email_otp_attempts"
        )
    )

    op.create_index(
        "ix_email_otps_email",
        "email_otps",
        ["email"]
    )

    op.create_index(
        "ix_email_otps_business_id",
        "email_otps",
        ["business_id"]
    )


def downgrade() -> None:

    op.drop_index(
        "ix_email_otps_business_id",
        table_name="email_otps"
    )

    op.drop_index(
        "ix_email_otps_email",
        table_name="email_otps"
    )

    op.drop_table("email_otps")

    op.drop_column("users", "email_verified_at")
