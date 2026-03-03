"""SQLite-backed scheduler adapter with demo data."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta
from pathlib import Path

import aiosqlite

from rag.agents.adapters.scheduler import SchedulerAdapter
from rag.agents.models import Appointment, QualificationField, QualificationTemplate, TimeSlot

logger = logging.getLogger(__name__)

CREATE_TABLES = """
CREATE TABLE IF NOT EXISTS time_slots (
    slot_id TEXT PRIMARY KEY,
    date TEXT NOT NULL,
    start_time TEXT NOT NULL,
    end_time TEXT NOT NULL,
    available INTEGER DEFAULT 1,
    category TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS appointments (
    appointment_id TEXT PRIMARY KEY,
    slot_id TEXT NOT NULL,
    session_id TEXT DEFAULT '',
    contact_name TEXT DEFAULT '',
    contact_phone TEXT DEFAULT '',
    contact_email TEXT DEFAULT '',
    category TEXT DEFAULT '',
    status TEXT DEFAULT 'confirmed',
    created_at TEXT,
    FOREIGN KEY (slot_id) REFERENCES time_slots(slot_id)
);

CREATE TABLE IF NOT EXISTS qualification_templates (
    template_id TEXT PRIMARY KEY,
    category TEXT NOT NULL,
    name TEXT NOT NULL,
    description TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS qualification_fields (
    field_id TEXT NOT NULL,
    template_id TEXT NOT NULL,
    label TEXT NOT NULL,
    field_type TEXT DEFAULT 'text',
    required INTEGER DEFAULT 1,
    options TEXT DEFAULT '[]',
    validation TEXT DEFAULT '',
    sort_order INTEGER DEFAULT 0,
    FOREIGN KEY (template_id) REFERENCES qualification_templates(template_id)
);
"""


def _generate_demo_slots() -> list[TimeSlot]:
    """Generate 20 slots across 5 business days from tomorrow."""
    slots: list[TimeSlot] = []
    base = datetime.utcnow().date() + timedelta(days=1)
    slot_num = 0
    hours = [("09:00", "09:30"), ("10:00", "10:30"), ("11:00", "11:30"), ("14:00", "14:30")]

    for day_offset in range(7):
        d = base + timedelta(days=day_offset)
        if d.weekday() >= 5:
            continue
        for start, end in hours:
            slot_num += 1
            slots.append(
                TimeSlot(
                    slot_id=f"slot-{slot_num:03d}",
                    date=d.isoformat(),
                    start_time=start,
                    end_time=end,
                    available=True,
                    category="",
                )
            )
            if slot_num >= 20:
                return slots
    return slots


DEMO_TEMPLATES = [
    QualificationTemplate(
        template_id="tmpl-housing",
        category="housing",
        name="Housing Assistance Intake",
        description="Qualification for housing assistance programs",
        fields=[
            QualificationField(field_id="h1", label="Full name", field_type="text", required=True),
            QualificationField(field_id="h2", label="Monthly household income", field_type="number", required=True),
            QualificationField(field_id="h3", label="Number of household members", field_type="number", required=True),
            QualificationField(field_id="h4", label="Current housing situation", field_type="choice", required=True, options=["Renting", "Homeless", "Staying with family", "Other"]),
            QualificationField(field_id="h5", label="Are you a US citizen or permanent resident?", field_type="choice", required=True, options=["Yes", "No"]),
            QualificationField(field_id="h6", label="Have you received housing assistance before?", field_type="choice", required=False, options=["Yes", "No"]),
        ],
    ),
    QualificationTemplate(
        template_id="tmpl-benefits",
        category="benefits",
        name="Benefits Eligibility Screening",
        description="Screen for government benefits eligibility",
        fields=[
            QualificationField(field_id="b1", label="Full name", field_type="text", required=True),
            QualificationField(field_id="b2", label="Date of birth", field_type="date", required=True),
            QualificationField(field_id="b3", label="Annual household income", field_type="number", required=True),
            QualificationField(field_id="b4", label="Employment status", field_type="choice", required=True, options=["Employed", "Unemployed", "Part-time", "Retired", "Disabled"]),
        ],
    ),
    QualificationTemplate(
        template_id="tmpl-general",
        category="general",
        name="General Inquiry Intake",
        description="General service inquiry and routing",
        fields=[
            QualificationField(field_id="g1", label="Full name", field_type="text", required=True),
            QualificationField(field_id="g2", label="Contact phone", field_type="text", required=True),
            QualificationField(field_id="g3", label="Reason for inquiry", field_type="text", required=True),
            QualificationField(field_id="g4", label="Preferred contact method", field_type="choice", required=False, options=["Phone", "Email", "Text"]),
        ],
    ),
]


class SQLiteSchedulerAdapter(SchedulerAdapter):
    """SQLite-backed scheduler for development and demo."""

    def __init__(self, db_path: str | Path = "data/scheduler.db") -> None:
        self.db_path = str(db_path)
        self._initialized = False

    async def _ensure_init(self) -> None:
        if self._initialized:
            return
        async with aiosqlite.connect(self.db_path) as db:
            await db.executescript(CREATE_TABLES)
            cursor = await db.execute("SELECT COUNT(*) FROM time_slots")
            row = await cursor.fetchone()
            if row[0] == 0:
                await self._seed_demo_data(db)
            await db.commit()
        self._initialized = True
        logger.info("Scheduler initialized (db=%s)", self.db_path)

    async def _seed_demo_data(self, db: aiosqlite.Connection) -> None:
        # Seed slots
        for slot in _generate_demo_slots():
            await db.execute(
                "INSERT INTO time_slots (slot_id, date, start_time, end_time, available, category) VALUES (?, ?, ?, ?, ?, ?)",
                (slot.slot_id, slot.date, slot.start_time, slot.end_time, 1, slot.category),
            )

        # Seed templates and fields
        for tmpl in DEMO_TEMPLATES:
            await db.execute(
                "INSERT INTO qualification_templates (template_id, category, name, description) VALUES (?, ?, ?, ?)",
                (tmpl.template_id, tmpl.category, tmpl.name, tmpl.description),
            )
            for idx, f in enumerate(tmpl.fields):
                await db.execute(
                    "INSERT INTO qualification_fields (field_id, template_id, label, field_type, required, options, validation, sort_order) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (f.field_id, tmpl.template_id, f.label, f.field_type, int(f.required), json.dumps(f.options), f.validation, idx),
                )

        logger.info("Seeded demo scheduler data (20 slots, 3 templates)")

    async def get_available_slots(
        self, category: str = "", date: str = "", limit: int = 10
    ) -> list[TimeSlot]:
        await self._ensure_init()
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            query = "SELECT * FROM time_slots WHERE available = 1"
            params: list = []
            if category:
                query += " AND (category = ? OR category = '')"
                params.append(category)
            if date:
                query += " AND date = ?"
                params.append(date)
            query += " ORDER BY date, start_time LIMIT ?"
            params.append(limit)
            cursor = await db.execute(query, params)
            rows = await cursor.fetchall()
            return [_row_to_slot(r) for r in rows]

    async def create_appointment(self, appointment: Appointment) -> Appointment:
        await self._ensure_init()
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "INSERT INTO appointments (appointment_id, slot_id, session_id, contact_name, contact_phone, contact_email, category, status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (appointment.appointment_id, appointment.slot_id, appointment.session_id, appointment.contact_name, appointment.contact_phone, appointment.contact_email, appointment.category, appointment.status, appointment.created_at),
            )
            # Mark slot as unavailable
            await db.execute(
                "UPDATE time_slots SET available = 0 WHERE slot_id = ?",
                (appointment.slot_id,),
            )
            await db.commit()
        return appointment

    async def cancel_appointment(self, appointment_id: str) -> bool:
        await self._ensure_init()
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "SELECT slot_id FROM appointments WHERE appointment_id = ?",
                (appointment_id,),
            )
            row = await cursor.fetchone()
            if not row:
                return False
            slot_id = row[0]
            await db.execute(
                "UPDATE appointments SET status = 'cancelled' WHERE appointment_id = ?",
                (appointment_id,),
            )
            await db.execute(
                "UPDATE time_slots SET available = 1 WHERE slot_id = ?",
                (slot_id,),
            )
            await db.commit()
        return True

    async def get_appointment(self, appointment_id: str) -> Appointment | None:
        await self._ensure_init()
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                "SELECT * FROM appointments WHERE appointment_id = ?",
                (appointment_id,),
            )
            row = await cursor.fetchone()
            return _row_to_appointment(row) if row else None

    async def list_appointments(
        self, session_id: str = "", limit: int = 20
    ) -> list[Appointment]:
        await self._ensure_init()
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            if session_id:
                cursor = await db.execute(
                    "SELECT * FROM appointments WHERE session_id = ? ORDER BY created_at DESC LIMIT ?",
                    (session_id, limit),
                )
            else:
                cursor = await db.execute(
                    "SELECT * FROM appointments ORDER BY created_at DESC LIMIT ?",
                    (limit,),
                )
            rows = await cursor.fetchall()
            return [_row_to_appointment(r) for r in rows]

    async def get_template_by_category(
        self, category: str
    ) -> QualificationTemplate | None:
        await self._ensure_init()
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                "SELECT * FROM qualification_templates WHERE category = ?",
                (category,),
            )
            tmpl_row = await cursor.fetchone()
            if not tmpl_row:
                return None

            cursor = await db.execute(
                "SELECT * FROM qualification_fields WHERE template_id = ? ORDER BY sort_order",
                (tmpl_row["template_id"],),
            )
            field_rows = await cursor.fetchall()

            return QualificationTemplate(
                template_id=tmpl_row["template_id"],
                category=tmpl_row["category"],
                name=tmpl_row["name"],
                description=tmpl_row["description"] or "",
                fields=[
                    QualificationField(
                        field_id=r["field_id"],
                        label=r["label"],
                        field_type=r["field_type"] or "text",
                        required=bool(r["required"]),
                        options=json.loads(r["options"]) if r["options"] else [],
                        validation=r["validation"] or "",
                    )
                    for r in field_rows
                ],
            )

    async def close(self) -> None:
        pass


def _row_to_slot(row) -> TimeSlot:
    return TimeSlot(
        slot_id=row["slot_id"],
        date=row["date"],
        start_time=row["start_time"],
        end_time=row["end_time"],
        available=bool(row["available"]),
        category=row["category"] or "",
    )


def _row_to_appointment(row) -> Appointment:
    return Appointment(
        appointment_id=row["appointment_id"],
        slot_id=row["slot_id"],
        session_id=row["session_id"] or "",
        contact_name=row["contact_name"] or "",
        contact_phone=row["contact_phone"] or "",
        contact_email=row["contact_email"] or "",
        category=row["category"] or "",
        status=row["status"] or "confirmed",
        created_at=row["created_at"] or "",
    )
