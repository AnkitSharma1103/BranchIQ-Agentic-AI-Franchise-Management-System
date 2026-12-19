"""PostgreSQL schema. Every tenant-owned table carries business_id, and branch references use a
composite foreign key (branch_id, business_id) so a row can never point at another business's branch."""
import uuid
from datetime import date, datetime, time, timezone

from sqlalchemy import (JSON, CheckConstraint, Date, DateTime, ForeignKey, ForeignKeyConstraint, Index, Integer,
                        Numeric, String, Time, UniqueConstraint, Uuid)
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base

now = lambda: datetime.now(timezone.utc)  # noqa: E731
pk = lambda: mapped_column(Uuid, primary_key=True, default=uuid.uuid4)  # noqa: E731


class Business(Base):
    __tablename__ = "businesses"
    id: Mapped[uuid.UUID] = pk()
    business_id: Mapped[str] = mapped_column(String(16), unique=True, index=True)  # human-readable FAI-XXXXXX
    name: Mapped[str] = mapped_column(String(160))
    type: Mapped[str] = mapped_column(String(40))
    category: Mapped[str | None] = mapped_column(String(80))
    email: Mapped[str | None] = mapped_column(String(160))
    phone: Mapped[str | None] = mapped_column(String(40))
    website: Mapped[str | None] = mapped_column(String(200))
    country: Mapped[str | None] = mapped_column(String(80))
    state: Mapped[str | None] = mapped_column(String(80))
    city: Mapped[str | None] = mapped_column(String(80))
    address: Mapped[str | None] = mapped_column(String(300))
    status: Mapped[str] = mapped_column(String(20), default="Active")
    operations: Mapped[dict | None] = mapped_column(JSON)  # flexible onboarding answers only
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("business_id", "email", name="uq_user_business_email"),
                      CheckConstraint("role in ('OWNER','FRANCHISE_OWNER','MANAGER','STAFF')", name="ck_user_role"))
    id: Mapped[uuid.UUID] = pk()
    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("businesses.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(160))
    phone: Mapped[str | None] = mapped_column(String(40))
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), default="Active")
    monthly_salary: Mapped[float] = mapped_column(Numeric(12, 2), default=0, server_default="0")
    payroll_amount: Mapped[float] = mapped_column(Numeric(12, 2), default=0, server_default="0")
    permissions: Mapped[list | None] = mapped_column(JSON)  # manager permission keys
    last_login: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Branch(Base):
    __tablename__ = "branches"
    __table_args__ = (UniqueConstraint("id", "business_id", name="uq_branch_id_business"),
                      UniqueConstraint("business_id", "name", name="uq_branch_business_name"))
    id: Mapped[uuid.UUID] = pk()
    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("businesses.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    city: Mapped[str | None] = mapped_column(String(80))
    address: Mapped[str | None] = mapped_column(String(300))
    phone: Mapped[str | None] = mapped_column(String(40))
    manager_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    status: Mapped[str] = mapped_column(String(20), default="Active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class UserBranch(Base):
    __tablename__ = "user_branch_assignments"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    branch_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("branches.id", ondelete="CASCADE"), primary_key=True)


class Invitation(Base):
    __tablename__ = "invitations"
    id: Mapped[uuid.UUID] = pk()
    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("businesses.id", ondelete="CASCADE"), index=True)
    token: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(160))
    phone: Mapped[str | None] = mapped_column(String(40))
    role: Mapped[str] = mapped_column(String(20), default="MANAGER", server_default="MANAGER")
    branch_ids: Mapped[list] = mapped_column(JSON)
    permissions: Mapped[list | None] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(20), default="Pending")
    invited_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


def _branch_fk(table: str):
    return ForeignKeyConstraint(["branch_id", "business_id"], ["branches.id", "branches.business_id"],
                                ondelete="CASCADE", name=f"fk_{table}_branch_tenant")


class Employee(Base):
    __tablename__ = "employees"
    __table_args__ = (_branch_fk("employees"), UniqueConstraint("business_id", "emp_code"),
                      UniqueConstraint("id", "business_id", name="uq_employee_id_business"),
                      CheckConstraint("performance between 0 and 100", name="ck_emp_perf"))
    id: Mapped[uuid.UUID] = pk()
    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("businesses.id", ondelete="CASCADE"), index=True)
    branch_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    emp_code: Mapped[str] = mapped_column(String(20))
    name: Mapped[str] = mapped_column(String(120))
    position: Mapped[str] = mapped_column(String(80))
    phone: Mapped[str | None] = mapped_column(String(40))
    email: Mapped[str | None] = mapped_column(String(160))
    joined_on: Mapped[date] = mapped_column(Date, default=date.today)
    performance: Mapped[int] = mapped_column(Integer, default=75)
    status: Mapped[str] = mapped_column(String(20), default="Active")
    monthly_salary: Mapped[float] = mapped_column(Numeric(12, 2), default=0, server_default="0")
    payroll_amount: Mapped[float] = mapped_column(Numeric(12, 2), default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Customer(Base):
    __tablename__ = "customers"
    __table_args__ = (_branch_fk("customers"), UniqueConstraint("business_id", "phone", name="uq_customer_business_phone"),
                      UniqueConstraint("id", "business_id", name="uq_customer_id_business"))
    id: Mapped[uuid.UUID] = pk()
    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("businesses.id", ondelete="CASCADE"), index=True)
    branch_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    name: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str] = mapped_column(String(40))
    email: Mapped[str | None] = mapped_column(String(160))
    joined_on: Mapped[date] = mapped_column(Date, default=date.today)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class InventoryItem(Base):
    __tablename__ = "inventory"
    __table_args__ = (_branch_fk("inventory"), UniqueConstraint("business_id", "branch_id", "sku"),
                      CheckConstraint("quantity >= 0", name="ck_inv_qty"), CheckConstraint("reorder_level >= 0", name="ck_inv_reorder"),
                      CheckConstraint("unit_price >= 0", name="ck_inv_price"))
    id: Mapped[uuid.UUID] = pk()
    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("businesses.id", ondelete="CASCADE"), index=True)
    branch_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    name: Mapped[str] = mapped_column(String(160))
    category: Mapped[str] = mapped_column(String(80))
    sku: Mapped[str] = mapped_column(String(40))
    quantity: Mapped[int] = mapped_column(Integer, default=0)
    reorder_level: Mapped[int] = mapped_column(Integer, default=0)
    unit_price: Mapped[float] = mapped_column(Numeric(12, 2), default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class InventoryTransaction(Base):
    """Append-only stock ledger: every change to inventory.quantity is recorded with a reason."""
    __tablename__ = "inventory_transactions"
    id: Mapped[uuid.UUID] = pk()
    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("businesses.id", ondelete="CASCADE"), index=True)
    item_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("inventory.id", ondelete="CASCADE"), index=True)
    change: Mapped[int] = mapped_column(Integer)
    quantity_after: Mapped[int] = mapped_column(Integer)
    reason: Mapped[str] = mapped_column(String(60))
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Sale(Base):
    __tablename__ = "sales"
    __table_args__ = (_branch_fk("sales"), UniqueConstraint("business_id", "txn"),
                      ForeignKeyConstraint(["customer_id", "business_id"], ["customers.id", "customers.business_id"], name="fk_sales_customer_tenant"),
                      CheckConstraint("amount >= 0", name="ck_sale_amount"),
                      Index("ix_sales_business_date", "business_id", "date"))
    id: Mapped[uuid.UUID] = pk()
    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("businesses.id", ondelete="CASCADE"), index=True)
    branch_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    customer_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    txn: Mapped[str] = mapped_column(String(20))
    item: Mapped[str] = mapped_column(String(160))
    category: Mapped[str | None] = mapped_column(String(80))
    amount: Mapped[float] = mapped_column(Numeric(12, 2))
    payment: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), default="Completed")
    date: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class Appointment(Base):
    __tablename__ = "appointments"
    __table_args__ = (_branch_fk("appointments"),
                      ForeignKeyConstraint(["customer_id", "business_id"], ["customers.id", "customers.business_id"], name="fk_appt_customer_tenant"),
                      ForeignKeyConstraint(["employee_id", "business_id"], ["employees.id", "employees.business_id"], name="fk_appt_employee_tenant"))
    id: Mapped[uuid.UUID] = pk()
    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("businesses.id", ondelete="CASCADE"), index=True)
    branch_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    customer_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    employee_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    service: Mapped[str] = mapped_column(String(160))
    date: Mapped[date] = mapped_column(Date, index=True)
    time: Mapped[time] = mapped_column(Time)
    price: Mapped[float] = mapped_column(Numeric(12, 2), default=0)
    status: Mapped[str] = mapped_column(String(20), default="Scheduled")
    sale_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("sales.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[uuid.UUID] = pk()
    business_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, index=True)
    user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    action: Mapped[str] = mapped_column(String(60))
    detail: Mapped[str | None] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class AIAgentRun(Base):
    """Execution log for AI agents: who asked what, when, and how much data was read. Agents are read-only."""
    __tablename__ = "ai_agent_runs"
    id: Mapped[uuid.UUID] = pk()
    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("businesses.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    agent_id: Mapped[str] = mapped_column(String(30))
    question: Mapped[str] = mapped_column(String(500))
    routed: Mapped[bool] = mapped_column(default=False)
    source: Mapped[str | None] = mapped_column(String(20))  # offline | gemini | offline-fallback | denied
    blocks: Mapped[list | None] = mapped_column(JSON)  # the answer that was returned (kept so it can be saved as an insight)
    confidential: Mapped[bool] = mapped_column(default=False)  # answer was produced with confidential-finance access
    records_read: Mapped[str | None] = mapped_column(String(300))
    blocks_returned: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class AIInsight(Base):
    """A saved agent answer. Gemini-generated insights are stored automatically; any answer can be saved by the user.
    The owner sees all of the business's insights; everyone else sees only their own, and only while they still have access."""
    __tablename__ = "ai_insights"
    __table_args__ = (UniqueConstraint("run_id", name="uq_insight_run"),)
    id: Mapped[uuid.UUID] = pk()
    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("businesses.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    run_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("ai_agent_runs.id", ondelete="SET NULL"))
    agent_id: Mapped[str] = mapped_column(String(30))
    title: Mapped[str] = mapped_column(String(200))
    question: Mapped[str] = mapped_column(String(500))
    source: Mapped[str] = mapped_column(String(20))  # gemini | offline
    model: Mapped[str | None] = mapped_column(String(60))
    blocks: Mapped[list] = mapped_column(JSON)
    confidential: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, index=True)


class Attendance(Base):
    """One row per employee per day. The branch is always taken from the employee, never from the request."""
    __tablename__ = "attendance"
    __table_args__ = (_branch_fk("attendance"), UniqueConstraint("business_id", "employee_id", "date", name="uq_attendance_employee_day"),
                      ForeignKeyConstraint(["employee_id", "business_id"], ["employees.id", "employees.business_id"], ondelete="CASCADE", name="fk_attendance_employee_tenant"),
                      CheckConstraint("status in ('Present','Late','Half-day','Absent','On leave')", name="ck_attendance_status"),
                      Index("ix_attendance_business_date", "business_id", "date"))
    id: Mapped[uuid.UUID] = pk()
    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("businesses.id", ondelete="CASCADE"), index=True)
    branch_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    employee_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    date: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(12))
    check_in: Mapped[time | None] = mapped_column(Time)
    check_out: Mapped[time | None] = mapped_column(Time)
    note: Mapped[str | None] = mapped_column(String(200))
    marked_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)



class EmailOTP(Base):
    __tablename__ = "email_otps"

    __table_args__ = (
        UniqueConstraint(
            "email", "purpose", "account_scope",
            name="uq_email_otp_scope"
        ),
        CheckConstraint(
            "purpose in ('email_verification','password_reset')",
            name="ck_email_otp_purpose"
        ),
        CheckConstraint(
            "attempts >= 0",
            name="ck_email_otp_attempts"
        ),
    )

    id: Mapped[uuid.UUID] = pk()

    email: Mapped[str] = mapped_column(
        String(160), index=True
    )

    purpose: Mapped[str] = mapped_column(String(30))

    account_scope: Mapped[str] = mapped_column(String(80))

    business_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"),
        index=True
    )

    user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )

    otp_hash: Mapped[str] = mapped_column(String(64))

    attempts: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0"
    )

    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True)
    )

    verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    token_hash: Mapped[str | None] = mapped_column(
        String(64), unique=True
    )

    token_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    consumed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now
    )
