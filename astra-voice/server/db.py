"""SQLite storage. Personal data is encrypted at rest (see security.py).

Encrypted columns: customer name / phone / date of birth / PAN last 4 / address,
call state (holds what was heard and corrections), every transcript line and
SMS bodies. `customers.phone_hash` is a keyed blind index so an inbound missed
call can be matched to a customer without decrypting every row.

Full Aadhaar numbers are never stored: CSV import refuses an Aadhaar column and
transcript lines are redacted before they are written (nlu.redact).
"""

import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import (Boolean, Column, DateTime, ForeignKey, Integer, LargeBinary, String, Text, TypeDecorator,
                        UniqueConstraint, create_engine, inspect, text)
from sqlalchemy.orm import DeclarativeBase, Session, relationship, sessionmaker

from . import security

DB_PATH = os.getenv("DATABASE_PATH", str(Path(__file__).resolve().parent.parent / "data" / "astra.db"))
Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)

engine = create_engine(f"sqlite:///{DB_PATH}", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine, autoflush=False)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _id() -> str:
    return uuid.uuid4().hex[:12]


class Encrypted(TypeDecorator):
    """Text column stored as AES-256-GCM ciphertext; reads plaintext rows from older databases too."""
    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return security.encrypt(value) if value is not None else None

    def process_result_value(self, value, dialect):
        return security.decrypt(value) if value is not None else None


class Base(DeclarativeBase):
    pass


class Customer(Base):
    __tablename__ = "customers"
    id = Column(String, primary_key=True, default=_id)
    name = Column(Encrypted, nullable=False)
    phone = Column(Encrypted, nullable=False)
    phone_hash = Column(String, index=True, nullable=True)
    language = Column(String, nullable=False, default="en")
    date_of_birth = Column(Encrypted, nullable=False)  # YYYY-MM-DD
    pan_last4 = Column(Encrypted, nullable=False)
    address = Column(Encrypted, nullable=False)
    # Branch-issued Astra ID: 4 digits handed over in person, never sent by any message. Only ever compared on a call;
    # never shown back in the app or sent to the conversation model, webhooks or exports.
    astra_id = Column(Encrypted, nullable=True)
    purpose = Column(String, nullable=False, default="KYC confirmation")
    status = Column(String, nullable=False, default="Pending")
    created_at = Column(DateTime(timezone=True), default=_now)
    org_id = Column(String, ForeignKey("organizations.id"), nullable=True, index=True)   # None = platform's own
    calls = relationship("Call", back_populates="customer", order_by="Call.started_at.desc()",
                         cascade="all, delete-orphan")
    callbacks = relationship("Callback", back_populates="customer", cascade="all, delete-orphan")

    def set_phone(self, phone: str) -> None:
        self.phone = phone
        self.phone_hash = security.phone_index(phone)

    def as_engine_dict(self) -> dict:
        return {"name": self.name, "language": self.language, "date_of_birth": self.date_of_birth,
                "pan_last4": self.pan_last4, "address": self.address, "astra_id": self.astra_id or ""}


class Call(Base):
    __tablename__ = "calls"
    id = Column(String, primary_key=True, default=_id)
    customer_id = Column(String, ForeignKey("customers.id"), nullable=False)
    started_at = Column(DateTime(timezone=True), default=_now)
    ended_at = Column(DateTime(timezone=True), nullable=True)
    status = Column(String, nullable=False, default="In progress")
    provider = Column(String, nullable=False, default="demo")       # voice (STT/TTS) provider
    channel = Column(String, nullable=False, default="browser")     # browser | twilio | plivo | exotel
    channel_ref = Column(String, nullable=True)                     # provider call SID
    started_by = Column(String, nullable=True)                      # staff username
    anchored = Column(Boolean, nullable=False, default=False)
    flow = Column(String, nullable=False, default="kyc")            # kyc | form (form-filling help)
    state_json = Column(Encrypted, nullable=False, default="{}")
    customer = relationship("Customer", back_populates="calls")
    turns = relationship("Turn", back_populates="call", order_by="Turn.seq", cascade="all, delete-orphan")

    @property
    def state(self) -> dict:
        return json.loads(self.state_json or "{}")

    @state.setter
    def state(self, value: dict) -> None:
        self.state_json = json.dumps(value, ensure_ascii=False)


class Turn(Base):
    __tablename__ = "turns"
    id = Column(Integer, primary_key=True, autoincrement=True)
    call_id = Column(String, ForeignKey("calls.id"), nullable=False)
    seq = Column(Integer, nullable=False)
    speaker = Column(String, nullable=False)  # agent | customer
    text = Column(Encrypted, nullable=False)       # original language
    text_en = Column(Encrypted, nullable=True)     # English (agent lines) / interpretation (customer)
    lang = Column(String, nullable=False)
    step = Column(String, nullable=True)
    confidence = Column(String, nullable=True)
    at = Column(DateTime(timezone=True), default=_now)
    at_iso = Column(String, nullable=True)      # exact timestamp string that was hashed
    prev_hash = Column(String, nullable=True)   # tamper-evident chain (see audit.py)
    hash = Column(String, nullable=True)
    kind = Column(String, nullable=True)        # kyc | digression | backchannel | noise (not hashed)
    call = relationship("Call", back_populates="turns")


class User(Base):
    __tablename__ = "users"
    id = Column(String, primary_key=True, default=_id)
    username = Column(String, unique=True, nullable=False)
    password_hash = Column(String, nullable=False)
    role = Column(String, nullable=False, default="agent")
    active = Column(Boolean, nullable=False, default=True)
    session_version = Column(Integer, nullable=False, default=1)   # bump to log out everywhere
    failed_logins = Column(Integer, nullable=False, default=0)
    locked_until = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=_now)
    last_login = Column(DateTime(timezone=True), nullable=True)
    org_id = Column(String, ForeignKey("organizations.id"), nullable=True, index=True)   # None = platform staff
    org = relationship("Organization")
    # what people fill in about themselves (name, phone, job title, guided tour seen), encrypted as one JSON blob;
    # username, role and organisation are set by whoever gave them access and are not part of it
    profile_json = Column(Encrypted, nullable=True)

    @property
    def profile(self) -> dict:
        return json.loads(self.profile_json or "{}")

    @profile.setter
    def profile(self, value: dict) -> None:
        self.profile_json = json.dumps(value, ensure_ascii=False)


class Organization(Base):
    """A business that uses Astra with its own customers, workflows and team (see security.py, Organisations)."""
    __tablename__ = "organizations"
    id = Column(String, primary_key=True, default=_id)
    name = Column(String, unique=True, nullable=False)
    features_json = Column(Text, nullable=False, default="[]")
    active = Column(Boolean, nullable=False, default=True)
    created_by = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), default=_now)
    # Organisation page (org admins): contact details and the name Astra says on calls, encrypted as one JSON blob
    profile_json = Column(Encrypted, nullable=True)
    call_hours = Column(String, nullable=True)       # "09:00-18:00" IST, inside the platform's CALL_WINDOW; None = that window
    calling_number = Column(String, nullable=True)   # unique: index made in _migrate   # dedicated caller ID on the platform's phone account

    @property
    def profile(self) -> dict:
        return json.loads(self.profile_json or "{}")

    @profile.setter
    def profile(self, value: dict) -> None:
        self.profile_json = json.dumps(value, ensure_ascii=False)

    @property
    def features(self) -> list[str]:
        return json.loads(self.features_json or "[]")

    @features.setter
    def features(self, value: list[str]) -> None:
        self.features_json = json.dumps(sorted(set(value)))


class Invite(Base):
    """A one-time link to join as a staff member, with the role (and organisation) fixed when it is made."""
    __tablename__ = "invites"
    id = Column(String, primary_key=True, default=_id)
    token_hash = Column(String, unique=True, nullable=False)
    role = Column(String, nullable=False)
    org_id = Column(String, ForeignKey("organizations.id"), nullable=True)
    note = Column(Encrypted, nullable=True)            # who it is for, e.g. their name or email
    created_by = Column(String, nullable=False)
    created_at = Column(DateTime(timezone=True), default=_now)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    used_at = Column(DateTime(timezone=True), nullable=True)
    used_by = Column(String, nullable=True)            # username created with it
    revoked = Column(Boolean, nullable=False, default=False)


class StaffIdentity(Base):
    """A Google / Microsoft / GitHub account linked to a staff login (see sso.py). Matched by the provider's
    stable account id, never by email."""
    __tablename__ = "staff_identities"
    __table_args__ = (UniqueConstraint("provider", "subject"),)
    id = Column(String, primary_key=True, default=_id)
    user_id = Column(String, ForeignKey("users.id"), nullable=False, index=True)
    provider = Column(String, nullable=False)
    subject = Column(String, nullable=False)
    email = Column(Encrypted, nullable=True)     # shown on the profile only
    created_at = Column(DateTime(timezone=True), default=_now)
    last_used = Column(DateTime(timezone=True), nullable=True)


class Callback(Base):
    """A call to place later: missed call from the customer, 'call me later', or no answer."""
    __tablename__ = "callbacks"
    id = Column(String, primary_key=True, default=_id)
    customer_id = Column(String, ForeignKey("customers.id"), nullable=False)
    due_at = Column(DateTime(timezone=True), nullable=False)
    source = Column(String, nullable=False)     # missed_call | customer_request | no_answer | staff | workflow
    status = Column(String, nullable=False, default="scheduled")  # scheduled | dialing | done | failed | cancelled
    attempts = Column(Integer, nullable=False, default=0)
    last_error = Column(String, nullable=True)
    call_id = Column(String, nullable=True)
    flow = Column(String, nullable=False, default="kyc")
    created_at = Column(DateTime(timezone=True), default=_now)
    created_by = Column(String, nullable=True)   # the staff member who queued it (source staff); the call carries their name
    customer = relationship("Customer", back_populates="callbacks")


class Form(Base):
    """A blank paper form (PDF) uploaded by an admin, and the numbered boxes read from it (forms.py).

    Replaced forms stay as inactive rows, so old call records still know their box names."""
    __tablename__ = "forms"
    id = Column(String, primary_key=True, default=_id)
    code = Column(String, nullable=False, default="")   # "A" in "FORM A"
    # The form's number (Form 1, Form 2 ...): kept by every new version of the form, never given to another form,
    # so a printed "Form 3" always means the same form. Callers can say it instead of the name.
    serial = Column(Integer, nullable=True, index=True)
    mime = Column(String, nullable=False, default="application/pdf")   # the upload: a PDF, or a photo / scan of the form
    title = Column(String, nullable=False)
    filename = Column(String, nullable=False)
    pdf = Column(LargeBinary, nullable=False)          # empty for forms designed in the app (printed from HTML)
    fields_json = Column(Text, nullable=False)
    source = Column(String, nullable=False, default="pdf")   # pdf (uploaded) | designed (built in the form designer)
    updated_by = Column(String, nullable=True)
    active = Column(Boolean, nullable=False, default=True)
    uploaded_by = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), default=_now)

    def as_engine_dict(self) -> dict:
        return {"id": self.id, "serial": self.serial, "code": self.code, "title": self.title,
                "fields": json.loads(self.fields_json)}


class Workflow(Base):
    """A call workflow drawn in the Workflows page (see workflows.py). Calls keep a snapshot of the graph,
    so editing or deleting a workflow never changes past records."""
    __tablename__ = "workflows"
    id = Column(String, primary_key=True, default=_id)
    name = Column(String, nullable=False)
    description = Column(String, nullable=False, default="")
    graph_json = Column(Text, nullable=False, default='{"nodes": [], "edges": []}')
    active = Column(Boolean, nullable=False, default=False)      # triggers armed
    created_by = Column(String, nullable=True)
    updated_by = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), default=_now)
    updated_at = Column(DateTime(timezone=True), default=_now)
    last_run_on = Column(String, nullable=True)                  # IST date of the last scheduled run
    org_id = Column(String, ForeignKey("organizations.id"), nullable=True, index=True)

    @property
    def graph(self) -> dict:
        return json.loads(self.graph_json or "{}")

    def as_engine_dict(self) -> dict:
        return {"id": self.id, "name": self.name, "graph": self.graph}


class RevokedSession(Base):
    """A session ended with Log out: its cookie must not work again, even if it was copied."""
    __tablename__ = "revoked_sessions"
    nonce = Column(String, primary_key=True)
    expires_at = Column(DateTime, nullable=False)


class WorkflowCard(Base):
    """A card a company made for its own work: one pre-filled block, or a whole flow to start from."""
    __tablename__ = "workflow_cards"
    id = Column(String, primary_key=True, default=_id)
    name = Column(String, nullable=False)
    sector = Column(String, nullable=False, default="general")   # a built-in sector key or the company's own label
    kind = Column(String, nullable=False, default="block")       # block | flow
    payload_json = Column(Text, nullable=False)
    created_by = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), default=_now)
    org_id = Column(String, ForeignKey("organizations.id"), nullable=True, index=True)


class OrgSecret(Base):
    """A secret or provider setting saved on the Secrets screen (see settings.py). org_id None = platform default."""
    __tablename__ = "org_secrets"
    __table_args__ = (UniqueConstraint("org_id", "name", name="uq_org_secret"),)
    id = Column(String, primary_key=True, default=_id)
    org_id = Column(String, ForeignKey("organizations.id"), nullable=True, index=True)
    name = Column(String, nullable=False)
    value = Column(Encrypted, nullable=False)
    updated_by = Column(String, nullable=True)
    updated_at = Column(DateTime(timezone=True), default=_now)


class NumberRequest(Base):
    """An organisation admin asks for a calling number of their own. A platform admin buys it from the phone
    provider and assigns it (Organization.calling_number): from then on it is the only number that calls the
    organisation's customers, and no other organisation can use it."""
    __tablename__ = "number_requests"
    id = Column(String, primary_key=True, default=_id)
    org_id = Column(String, ForeignKey("organizations.id"), nullable=False, index=True)
    requested_by = Column(String, nullable=False)
    kind = Column(String, nullable=False, default="local")   # local | mobile | toll_free
    area = Column(String, nullable=False, default="")       # city or STD code wanted, e.g. "Bengaluru (080)"
    note = Column(String, nullable=False, default="")
    status = Column(String, nullable=False, default="pending")   # pending | assigned | rejected | cancelled
    number = Column(String, nullable=True)
    decided_by = Column(String, nullable=True)
    decided_at = Column(DateTime(timezone=True), nullable=True)
    reason = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), default=_now)


class TestCall(Base):
    """A staff member's test phone call to their own number (a few per day each)."""
    __tablename__ = "test_calls"
    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String, nullable=False, index=True)
    call_id = Column(String, nullable=False)
    at = Column(DateTime(timezone=True), default=_now)


GUEST_ID = "guest"


def guest(db: Session) -> Customer:
    """Stand-in customer for form help to people who are not in the customer list. Nothing about them is stored."""
    c = db.get(Customer, GUEST_ID)
    if c is None:
        c = Customer(id=GUEST_ID, name="Guest caller", phone="", language="en", date_of_birth="", pan_last4="", address="",
                     purpose="Form help")
        db.add(c)
        db.flush()
    return c


class SmsLog(Base):
    __tablename__ = "sms_log"
    id = Column(Integer, primary_key=True, autoincrement=True)
    call_id = Column(String, nullable=True)
    to_masked = Column(String, nullable=False)
    body = Column(Encrypted, nullable=False)   # demo outbox keeps the text; real providers store it redacted
    provider = Column(String, nullable=False)
    status = Column(String, nullable=False)
    at = Column(DateTime(timezone=True), default=_now)


class CallIssue(Base):
    """The issue archive (issues.py): moments a call went wrong, kept apart from the call log and the audit trail.
    The snippet is masked before it is stored, and encrypted at rest."""
    __tablename__ = "call_issues"
    id = Column(Integer, primary_key=True, autoincrement=True)
    at = Column(DateTime(timezone=True), default=_now, index=True)
    call_id = Column(String, nullable=False, index=True)
    org_id = Column(String, nullable=True, index=True)
    flow = Column(String, nullable=True)
    lang = Column(String, nullable=True)
    step = Column(String, nullable=True)
    kind = Column(String, nullable=False)
    detail = Column(String, nullable=True)
    snippet = Column(Encrypted, nullable=True)


class StaffEvent(Base):
    """The audit log: who did what and when, for root-cause analysis. Every sign-in, sign-out and change made through
    the API is written here (main.audit_trail), next to the named events (customer.edited, secrets.changed, ...).
    `detail` never holds customer PII. When a record is edited, the old and new values are kept in `changes`,
    encrypted, shown only to staff with the audit permission, and wiped if the customer is erased."""
    __tablename__ = "staff_events"
    id = Column(Integer, primary_key=True, autoincrement=True)
    at = Column(DateTime(timezone=True), default=_now)
    username = Column(String, nullable=False)
    action = Column(String, nullable=False)
    target = Column(String, nullable=True)
    detail = Column(Text, nullable=True)
    changes = Column(Encrypted, nullable=True)   # JSON {field: [old, new]}
    # the organisation the person belonged to when they acted (None = platform staff): organisation audit
    # views filter on this, so moving or deleting someone never shows their history to another organisation
    org_id = Column(String, nullable=True, index=True)


class SiteSetting(Base):
    """Platform-wide text the platform admin can edit, such as the note at the foot of every page."""
    __tablename__ = "site_settings"
    key = Column(String, primary_key=True)
    value = Column(Text, nullable=False, default="")
    updated_by = Column(String, nullable=True)
    updated_at = Column(DateTime(timezone=True), default=_now)


class Notification(Base):
    """A message shown under the bell. org_id None = every organisation (platform admins only);
    roles empty = everyone in the audience. Automatic ones (a calling number assigned, ...) have kind 'auto'."""
    __tablename__ = "notifications"
    id = Column(String, primary_key=True, default=_id)
    org_id = Column(String, nullable=True, index=True)
    platform_staff = Column(Boolean, nullable=False, default=True)   # with org_id None: also show platform staff
    roles_json = Column(Text, nullable=False, default="[]")
    title = Column(String, nullable=False)
    body = Column(Text, nullable=False, default="")
    level = Column(String, nullable=False, default="info")   # info | success | warning | urgent
    link = Column(String, nullable=True)
    kind = Column(String, nullable=False, default="manual")
    created_by = Column(String, nullable=False)
    created_at = Column(DateTime(timezone=True), default=_now, index=True)

    @property
    def roles(self) -> list[str]:
        return json.loads(self.roles_json or "[]")

    @roles.setter
    def roles(self, value: list[str]) -> None:
        self.roles_json = json.dumps(sorted(set(value)))


class NotificationRead(Base):
    __tablename__ = "notification_reads"
    __table_args__ = (UniqueConstraint("notification_id", "user_id"),)
    id = Column(Integer, primary_key=True, autoincrement=True)
    notification_id = Column(String, ForeignKey("notifications.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(String, nullable=False, index=True)
    read_at = Column(DateTime(timezone=True), default=_now)


SEED = [
    ("Ramesh Kumar", "+91 98450 11223", "kn", "1978-06-12", "4821", "14 Station Road, Hubli, Karnataka"),
    ("Lakshmi Devi", "+91 94480 33445", "kn", "1985-01-23", "7310", "2nd Cross, Gandhi Nagar, Dharwad, Karnataka"),
    ("Manjunath Gowda", "+91 99860 55667", "kn", "1969-11-05", "2264", "Near Bus Stand, Mandya, Karnataka"),
    ("Sunita Yadav", "+91 98390 77889", "hi", "1982-08-15", "5502", "House 45, Aliganj, Lucknow, Uttar Pradesh"),
    ("Rajesh Verma", "+91 97110 99001", "hi", "1975-03-30", "6198", "Ward 7, Kankarbagh, Patna, Bihar"),
    ("Priya Nair", "+91 98860 12121", "en", "1992-12-02", "3047", "Flat 3B, Indiranagar, Bengaluru, Karnataka"),
    ("Arjun Mehta", "+91 98200 34343", "en", "1988-04-18", "9155", "12 Linking Road, Bandra, Mumbai, Maharashtra"),
    ("Kavitha Subramanian", "+91 94440 56565", "ta", "1980-09-07", "1386", "17 Gandhi Street, Mylapore, Chennai, Tamil Nadu"),
    ("Srinivas Reddy", "+91 98480 78787", "te", "1973-02-14", "8452", "Plot 22, Kukatpally, Hyderabad, Telangana"),
]


def _migrate() -> None:
    """Bring databases from earlier versions up to date and encrypt any plaintext rows."""
    insp = inspect(engine)
    backfill_event_orgs = "org_id" not in {c["name"] for c in insp.get_columns("staff_events")} \
        if insp.has_table("staff_events") else False
    add = {
        "turns": [("at_iso", "VARCHAR"), ("prev_hash", "VARCHAR"), ("hash", "VARCHAR"), ("kind", "VARCHAR")],
        "customers": [("phone_hash", "VARCHAR"), ("org_id", "VARCHAR"), ("astra_id", "VARCHAR")],
        "users": [("org_id", "VARCHAR"), ("profile_json", "VARCHAR")],
        "workflows": [("org_id", "VARCHAR")],
        "workflow_cards": [("org_id", "VARCHAR")],
        "calls": [("channel", "VARCHAR NOT NULL DEFAULT 'browser'"), ("channel_ref", "VARCHAR"),
                  ("started_by", "VARCHAR"), ("anchored", "BOOLEAN NOT NULL DEFAULT 0"),
                  ("flow", "VARCHAR NOT NULL DEFAULT 'kyc'")],
        "callbacks": [("flow", "VARCHAR NOT NULL DEFAULT 'kyc'"), ("created_by", "VARCHAR")],
        "staff_events": [("changes", "VARCHAR"), ("org_id", "VARCHAR")],
        "organizations": [("profile_json", "VARCHAR"), ("call_hours", "VARCHAR"), ("calling_number", "VARCHAR")],
        "forms": [("source", "VARCHAR NOT NULL DEFAULT 'pdf'"), ("updated_by", "VARCHAR"), ("serial", "INTEGER"),
                  ("mime", "VARCHAR NOT NULL DEFAULT 'application/pdf'")],
    }
    with engine.begin() as conn:
        for table, cols in add.items():
            have = {c["name"] for c in insp.get_columns(table)}
            for name, ddl in cols:
                if name not in have:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}"))
        # one organisation per dedicated calling number (NULLs do not clash)
        conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS uq_org_calling_number ON organizations (calling_number)"))
        if backfill_event_orgs:
            conn.execute(text("UPDATE staff_events SET org_id = (SELECT org_id FROM users WHERE users.username = staff_events.username)"))
    # Encrypt plaintext rows written by the pre-encryption version (runs once; cheap afterwards).
    enc_cols = {"customers": ["name", "phone", "date_of_birth", "pan_last4", "address"],
                "calls": ["state_json"], "turns": ["text", "text_en"]}
    with engine.begin() as conn:
        for table, cols in enc_cols.items():
            key = "id"
            for col in cols:
                rows = conn.execute(text(
                    f"SELECT {key}, {col} FROM {table} WHERE {col} IS NOT NULL AND {col} NOT LIKE :p"),
                    {"p": security.ENC_PREFIX + "%"}).fetchall()
                for rid, val in rows:
                    conn.execute(text(f"UPDATE {table} SET {col} = :v WHERE {key} = :i"),
                                 {"v": security.encrypt(val), "i": rid})
        rows = conn.execute(text("SELECT id, phone FROM customers WHERE phone_hash IS NULL")).fetchall()
        for rid, phone in rows:
            conn.execute(text("UPDATE customers SET phone_hash = :h WHERE id = :i"),
                         {"h": security.phone_index(security.decrypt(phone)), "i": rid})


def number_forms(db: Session) -> None:
    """Give forms from earlier versions a number. Versions of one form (same code, or same title) share it."""
    rows = db.query(Form).order_by(Form.created_at).all()
    if all(f.serial for f in rows):
        return
    by_code, by_title = {}, {}
    for f in rows:
        if f.serial:
            if f.code:
                by_code.setdefault(f.code, f.serial)
            by_title.setdefault(f.title.strip().lower(), f.serial)
    nxt = max((f.serial or 0 for f in rows), default=0)
    for f in rows:
        if f.serial:
            continue
        same = (by_code.get(f.code) if f.code else None) or by_title.get(f.title.strip().lower())
        if not same:
            nxt += 1
            same = nxt
        f.serial = same
        if f.code:
            by_code.setdefault(f.code, same)
        by_title.setdefault(f.title.strip().lower(), same)
    db.commit()


def demo_mode() -> bool:
    return (os.getenv("DEMO_MODE") or "true").strip().lower() in ("1", "true", "yes", "on")


def init_db() -> None:
    Base.metadata.create_all(engine)
    _migrate()
    with SessionLocal() as db:
        number_forms(db)
        # Sample customers only in demo mode: a real deployment starts empty (upload a CSV).
        if demo_mode() and db.query(Customer).count() == 0:
            seed(db)


def seed(db: Session) -> None:
    for name, phone, lang, dob, pan, addr in SEED:
        c = Customer(name=name, language=lang, date_of_birth=dob, pan_last4=pan, address=addr)
        c.set_phone(phone)
        db.add(c)
    db.commit()


def reset(db: Session) -> None:
    db.query(Turn).delete()
    db.query(Call).delete()
    db.query(Callback).delete()
    db.query(SmsLog).delete()
    db.query(Customer).delete()
    db.commit()
    seed(db)


def log_event(db: Session, username: str, action: str, target: str | None = None, detail: str | None = None,
              changes: dict | None = None) -> None:
    db.add(StaffEvent(username=username, action=action, target=target, detail=detail, org_id=_org_of(db, username),
                      changes=json.dumps(changes, ensure_ascii=False, default=str) if changes else None))


def _org_of(db: Session, username: str) -> str | None:
    """The actor's organisation right now (including an account being created in this same transaction)."""
    for obj in db.new:
        if isinstance(obj, User) and obj.username == username:
            return obj.org_id
    return db.query(User.org_id).filter(User.username == username).scalar()
