import json
import sqlite3
import threading
from datetime import datetime


_lock = threading.Lock()
_conn: sqlite3.Connection | None = None

COOLDOWN_MINUTES_MIN = 120
COOLDOWN_MINUTES_MAX = 240


def init_db(db_path: str) -> None:
    global _conn
    _conn = sqlite3.connect(db_path, check_same_thread=False)
    _conn.execute("PRAGMA journal_mode=WAL;")
    _conn.execute(
        "CREATE TABLE IF NOT EXISTS state (key TEXT PRIMARY KEY, value TEXT)"
    )
    _conn.execute(
        """CREATE TABLE IF NOT EXISTS feed_log (
               id INTEGER PRIMARY KEY AUTOINCREMENT,
               fed_at TEXT NOT NULL,
               ip TEXT,
               amount INTEGER
           )"""
    )
    _conn.execute(
        """CREATE TABLE IF NOT EXISTS announcement_log (
               id INTEGER PRIMARY KEY AUTOINCREMENT,
               text TEXT NOT NULL,
               created_at TEXT NOT NULL
           )"""
    )
    # backs the public two-phase activity feed: one row per real dispense
    # (any trigger — site/app/physical/auto), written the moment the feed is
    # detected (clip still NULL), then updated once its clip finishes
    # rendering ~1 min later. keyed by fed_at because that's the recorder's
    # own detection timestamp, shared between insert and later update.
    _conn.execute(
        """CREATE TABLE IF NOT EXISTS feed_event (
               id INTEGER PRIMARY KEY AUTOINCREMENT,
               fed_at TEXT NOT NULL,
               clip TEXT,
               clip_ready_at TEXT,
               source TEXT,
               note TEXT
           )"""
    )
    _conn.execute(
        """CREATE TABLE IF NOT EXISTS wet_food_reservation (
               id INTEGER PRIMARY KEY AUTOINCREMENT,
               meal_date TEXT NOT NULL,
               starts_at TEXT NOT NULL,
               ends_at TEXT NOT NULL,
               status TEXT NOT NULL DEFAULT 'scheduled',
               reason TEXT,
               created_at TEXT NOT NULL,
               updated_at TEXT NOT NULL,
               notify_pending INTEGER NOT NULL DEFAULT 0
           )"""
    )
    reservation_cols = {r[1] for r in _conn.execute("PRAGMA table_info(wet_food_reservation)").fetchall()}
    if "pet_id" not in reservation_cols:
        _conn.execute("ALTER TABLE wet_food_reservation ADD COLUMN pet_id TEXT NOT NULL DEFAULT 'roll_roll'")
    _conn.execute("DROP INDEX IF EXISTS wet_food_one_active_day")
    _conn.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS wet_food_one_active_day "
        "ON wet_food_reservation(meal_date, pet_id) WHERE status = 'scheduled'"
    )
    _conn.execute(
        """CREATE TABLE IF NOT EXISTS auto_feed_skip_log (
               id INTEGER PRIMARY KEY AUTOINCREMENT,
               meal_date TEXT NOT NULL,
               window TEXT NOT NULL,
               reservation_id INTEGER NOT NULL,
               reason TEXT NOT NULL,
               created_at TEXT NOT NULL,
               UNIQUE(meal_date, window, reservation_id)
           )"""
    )
    # migrate feed_event tables created before source/note existed
    cols = {r[1] for r in _conn.execute("PRAGMA table_info(feed_event)").fetchall()}
    if "source" not in cols:
        _conn.execute("ALTER TABLE feed_event ADD COLUMN source TEXT")
    if "note" not in cols:
        _conn.execute("ALTER TABLE feed_event ADD COLUMN note TEXT")
    if "pet_id" not in cols:
        _conn.execute("ALTER TABLE feed_event ADD COLUMN pet_id TEXT NOT NULL DEFAULT 'roll_roll'")
    if "eater_mode" not in cols:
        _conn.execute("ALTER TABLE feed_event ADD COLUMN eater_mode TEXT NOT NULL DEFAULT 'source'")
    if "eater_updated_at" not in cols:
        _conn.execute("ALTER TABLE feed_event ADD COLUMN eater_updated_at TEXT")
    _conn.execute(
        """CREATE TABLE IF NOT EXISTS feed_event_eater_audit (
               id INTEGER PRIMARY KEY AUTOINCREMENT,
               feed_event_id INTEGER NOT NULL,
               old_mode TEXT NOT NULL,
               new_mode TEXT NOT NULL,
               changed_at TEXT NOT NULL,
               admin_ip TEXT
           )"""
    )
    _conn.execute(
        """CREATE TABLE IF NOT EXISTS feed_event_eater (
               feed_event_id INTEGER NOT NULL,
               pet_id TEXT NOT NULL,
               basis TEXT NOT NULL CHECK (basis IN ('default', 'admin')),
               PRIMARY KEY (feed_event_id, pet_id)
           )"""
    )
    _conn.execute("CREATE INDEX IF NOT EXISTS feed_event_eater_pet_idx ON feed_event_eater(pet_id)")
    _conn.execute(
        """CREATE TABLE IF NOT EXISTS feed_event_eater_change (
               id INTEGER PRIMARY KEY AUTOINCREMENT,
               feed_event_id INTEGER NOT NULL,
               old_eater_ids TEXT NOT NULL,
               new_eater_ids TEXT NOT NULL,
               changed_at TEXT NOT NULL,
               admin_ip TEXT
           )"""
    )
    # Existing two-cat modes are translated once. The anti-join makes startup
    # migration safe to repeat without overwriting later admin corrections.
    for event_id, pet_id, mode, updated_at in _conn.execute(
        "SELECT id, pet_id, eater_mode, eater_updated_at FROM feed_event "
        "WHERE NOT EXISTS (SELECT 1 FROM feed_event_eater WHERE feed_event_id = feed_event.id)"
    ).fetchall():
        other = "peanut" if pet_id == "roll_roll" else "roll_roll"
        ids = [pet_id] if mode == "source" else [other] if mode == "other" else [pet_id, other]
        _conn.executemany(
            "INSERT INTO feed_event_eater (feed_event_id, pet_id, basis) VALUES (?, ?, ?)",
            [(event_id, eater, "default" if mode == "source" else "admin") for eater in ids],
        )
    # A legacy "restore source" left eater_updated_at set. Repair only rows
    # without a new-format change, so a later explicit admin choice is kept.
    _conn.execute(
        "UPDATE feed_event_eater SET basis = 'default' WHERE basis = 'admin' "
        "AND feed_event_id IN (SELECT id FROM feed_event WHERE eater_mode = 'source') "
        "AND NOT EXISTS (SELECT 1 FROM feed_event_eater_change c "
        "WHERE c.feed_event_id = feed_event_eater.feed_event_id)"
    )
    _conn.execute("CREATE INDEX IF NOT EXISTS feed_event_pet_id_idx ON feed_event(pet_id, id DESC)")
    log_cols = {r[1] for r in _conn.execute("PRAGMA table_info(feed_log)").fetchall()}
    if "pet_id" not in log_cols:
        _conn.execute("ALTER TABLE feed_log ADD COLUMN pet_id TEXT NOT NULL DEFAULT 'roll_roll'")
    _conn.commit()


def _db() -> sqlite3.Connection:
    if _conn is None:
        raise RuntimeError("DB not initialised — call init_db() first")
    return _conn


def get_last_fed_at(pet_id: str = "roll_roll") -> datetime | None:
    key = "last_fed_at" if pet_id == "roll_roll" else f"last_fed_at_{pet_id}"
    with _lock:
        row = _db().execute(
            "SELECT value FROM state WHERE key = ?", (key,)
        ).fetchone()
    if not row or not row[0]:
        return None
    return datetime.fromisoformat(row[0])


def set_last_fed_at(fed_at: datetime, pet_id: str = "roll_roll") -> None:
    """Advance the shared cooldown without creating a website feed_log row.

    PetKit App, physical-button and PetKit schedule dispenses are detected by
    the device counter rather than a CatCam endpoint. They are real meals, so
    they reset the public cooldown, but remain outside feed_log by design.
    """
    key = "last_fed_at" if pet_id == "roll_roll" else f"last_fed_at_{pet_id}"
    _set_state(key, fed_at.isoformat())


def get_cooldown_minutes(default: int) -> int:
    """Return the persisted Admin value, falling back to server config."""
    raw = _get_state("cooldown_minutes", "")
    try:
        value = int(raw)
    except (TypeError, ValueError):
        return default
    if not COOLDOWN_MINUTES_MIN <= value <= COOLDOWN_MINUTES_MAX:
        return default
    return value


def set_cooldown_minutes(value: int) -> None:
    if (
        isinstance(value, bool)
        or not isinstance(value, int)
        or not COOLDOWN_MINUTES_MIN <= value <= COOLDOWN_MINUTES_MAX
    ):
        raise ValueError("cooldown_minutes must be an integer from 120 to 240")
    _set_state("cooldown_minutes", str(value))


def record_feed(
    fed_at: datetime,
    ip: str | None,
    amount: int | None,
    source: str = "public",
    pet_id: str = "roll_roll",
) -> None:
    with _lock:
        conn = _db()
        if source != "admin_test":
            # Every real feed starts a fresh public cooldown, including an
            # owner force-feed. The simulated admin test is the sole exception:
            # it exercises the hardware/recording pipeline without changing
            # the countdown visitors see.
            key = "last_fed_at" if pet_id == "roll_roll" else f"last_fed_at_{pet_id}"
            conn.execute(
                "INSERT INTO state (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, fed_at.isoformat()),
            )
        conn.execute(
            "INSERT INTO feed_log (fed_at, ip, amount, pet_id) VALUES (?, ?, ?, ?)",
            (fed_at.isoformat(), ip, amount, pet_id),
        )
        conn.commit()


def get_announcement() -> str:
    with _lock:
        row = _db().execute(
            "SELECT value FROM state WHERE key = 'announcement'"
        ).fetchone()
    return row[0] if row and row[0] else ""


def set_announcement(text: str, created_at: datetime) -> None:
    with _lock:
        conn = _db()
        conn.execute(
            "INSERT INTO state (key, value) VALUES ('announcement', ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (text,),
        )
        # append-only — every save lands a new row here, even if the text is
        # unchanged, so "幾時改過公告" has a real answer instead of only
        # knowing what's currently live in `state`
        conn.execute(
            "INSERT INTO announcement_log (text, created_at) VALUES (?, ?)",
            (text, created_at.isoformat()),
        )
        conn.commit()


def _pet_state_key(key: str, pet_id: str) -> str:
    if pet_id not in ("roll_roll", "peanut"):
        raise ValueError("invalid pet_id")
    return key if pet_id == "roll_roll" else f"{key}_{pet_id}"


def cats_away(pet_id: str) -> bool:
    return _get_state(_pet_state_key("cats_away", pet_id), "0") == "1"


def set_cats_away(pet_id: str, active: bool) -> None:
    _set_state(_pet_state_key("cats_away", pet_id), "1" if active else "0")


def get_fasting(pet_id: str = "roll_roll") -> dict:
    try:
        data = json.loads(_get_state(_pet_state_key("fasting", pet_id), '{"active": false, "reason": ""}'))
    except ValueError:
        return {"active": False, "reason": ""}
    return {"active": bool(data.get("active")), "reason": str(data.get("reason") or "")}


def set_fasting(active: bool, reason: str = "", pet_id: str = "roll_roll") -> None:
    _set_state(_pet_state_key("fasting", pet_id), json.dumps({"active": active, "reason": reason}))


def get_announcement_log(limit: int = 20) -> list[dict]:
    with _lock:
        rows = _db().execute(
            "SELECT text, created_at FROM announcement_log ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [{"text": r[0], "created_at": r[1]} for r in rows]


def add_feed_event(fed_at: datetime, source: str = "visitor", note: str | None = None,
                   pet_id: str = "roll_roll") -> None:
    with _lock:
        conn = _db()
        cursor = conn.execute(
            "INSERT INTO feed_event (fed_at, clip, clip_ready_at, source, note, pet_id) "
            "VALUES (?, NULL, NULL, ?, ?, ?)",
            (fed_at.isoformat(), source, note, pet_id),
        )
        conn.execute(
            "INSERT INTO feed_event_eater (feed_event_id, pet_id, basis) VALUES (?, ?, 'default')",
            (cursor.lastrowid, pet_id),
        )
        conn.commit()


def set_feed_event_clip(fed_at: datetime, clip: str, clip_ready_at: datetime,
                        pet_id: str = "roll_roll") -> None:
    with _lock:
        conn = _db()
        conn.execute(
            "UPDATE feed_event SET clip = ?, clip_ready_at = ? WHERE fed_at = ? AND pet_id = ?",
            (clip, clip_ready_at.isoformat(), fed_at.isoformat(), pet_id),
        )
        conn.commit()


def get_feed_events(since: datetime, pet_id: str | None = None) -> list[dict]:
    with _lock:
        rows = _db().execute(
            "SELECT id, fed_at, clip, clip_ready_at, source, note, pet_id, eater_mode, eater_updated_at FROM feed_event "
            "WHERE fed_at >= ? AND (? IS NULL OR pet_id = ?) ORDER BY id DESC",
            (since.isoformat(), pet_id, pet_id),
        ).fetchall()
        return [_feed_event_dict(r) for r in rows]


def _feed_event_dict(row: tuple) -> dict:
    event_id, fed_at, clip, clip_ready_at, source, note, pet_id, mode, updated_at = row
    eater_rows = _db().execute(
        "SELECT pet_id, basis FROM feed_event_eater WHERE feed_event_id = ? "
        "ORDER BY CASE WHEN pet_id = ? THEN 0 ELSE 1 END, pet_id",
        (event_id, pet_id),
    ).fetchall()
    eaters = [r[0] for r in eater_rows]
    basis = eater_rows[0][1] if eater_rows else "default"
    return {"id": event_id, "fed_at": fed_at, "clip": clip,
            "clip_ready_at": clip_ready_at, "source": source or "visitor",
            "note": note, "pet_id": pet_id, "eater_mode": mode,
            "eaters": eaters, "eater_basis": basis, "eater_updated_at": updated_at}


def list_feed_events_for_admin(pet_id: str, limit: int = 20, offset: int = 0) -> list[dict]:
    if pet_id not in ("roll_roll", "peanut") or not 1 <= limit <= 100 or offset < 0:
        raise ValueError("invalid feed event query")
    with _lock:
        rows = _db().execute(
            "SELECT id, fed_at, clip, clip_ready_at, source, note, pet_id, eater_mode, eater_updated_at "
            "FROM feed_event WHERE pet_id = ? ORDER BY id DESC LIMIT ? OFFSET ?",
            (pet_id, limit, offset),
        ).fetchall()
        return [_feed_event_dict(r) for r in rows]


def set_feed_event_eaters(event_id: int, eater_ids: list[str], changed_at: datetime,
                          admin_ip: str | None, restore_default: bool = False) -> dict | None:
    if (type(event_id) is not int or event_id < 1 or not isinstance(eater_ids, list)
            or not eater_ids or any(not isinstance(eater, str) or not eater for eater in eater_ids)
            or len(set(eater_ids)) != len(eater_ids) or type(restore_default) is not bool):
        raise ValueError("invalid feed event or eater IDs")
    with _lock:
        conn = _db()
        row = conn.execute(
            "SELECT id, fed_at, clip, clip_ready_at, source, note, pet_id, eater_mode, eater_updated_at "
            "FROM feed_event WHERE id = ?", (event_id,),
        ).fetchone()
        if row is None:
            return None
        known = {"roll_roll", "peanut"}
        known.update(r[0] for r in conn.execute("SELECT DISTINCT pet_id FROM feed_event"))
        if any(eater not in known for eater in eater_ids) or (restore_default and eater_ids != [row[6]]):
            raise ValueError("unknown pet or invalid default")
        old = _feed_event_dict(row)
        new_ids = sorted(eater_ids)
        basis = "default" if restore_default else "admin"
        if sorted(old["eaters"]) != new_ids or old["eater_basis"] != basis:
            stamp = changed_at.isoformat()
            conn.execute("DELETE FROM feed_event_eater WHERE feed_event_id = ?", (event_id,))
            conn.executemany(
                "INSERT INTO feed_event_eater (feed_event_id, pet_id, basis) VALUES (?, ?, ?)",
                [(event_id, eater, basis) for eater in new_ids],
            )
            legacy_mode = ("source" if new_ids == [row[6]] else
                           "other" if len(new_ids) == 1 else "both")
            conn.execute("UPDATE feed_event SET eater_mode = ?, eater_updated_at = ? WHERE id = ?",
                         (legacy_mode, stamp, event_id))
            conn.execute(
                "INSERT INTO feed_event_eater_change "
                "(feed_event_id, old_eater_ids, new_eater_ids, changed_at, admin_ip) "
                "VALUES (?, ?, ?, ?, ?)",
                (event_id, json.dumps(old["eaters"]), json.dumps(new_ids), stamp, admin_ip),
            )
            conn.commit()
            row = conn.execute(
                "SELECT id, fed_at, clip, clip_ready_at, source, note, pet_id, eater_mode, eater_updated_at "
                "FROM feed_event WHERE id = ?", (event_id,),
            ).fetchone()
        return _feed_event_dict(row)


def set_feed_event_eater_mode(event_id: int, mode: str, changed_at: datetime,
                              admin_ip: str | None) -> dict | None:
    if type(event_id) is not int or event_id < 1 or mode not in ("source", "both", "other"):
        raise ValueError("invalid feed event or eater mode")
    with _lock:
        row = _db().execute("SELECT pet_id, eater_mode FROM feed_event WHERE id = ?", (event_id,)).fetchone()
    if row is None:
        return None
    other = "peanut" if row[0] == "roll_roll" else "roll_roll"
    ids = [row[0]] if mode == "source" else [other] if mode == "other" else [row[0], other]
    updated = set_feed_event_eaters(event_id, ids, changed_at, admin_ip, restore_default=mode == "source")
    if row[1] != mode:
        with _lock:
            _db().execute(
                "INSERT INTO feed_event_eater_audit (feed_event_id, old_mode, new_mode, changed_at, admin_ip) "
                "VALUES (?, ?, ?, ?, ?)", (event_id, row[1], mode, changed_at.isoformat(), admin_ip),
            )
            _db().commit()
    return updated


def get_latest_feed_event(pet_id: str = "roll_roll") -> dict | None:
    """Return this pet's newest activity event, regardless of source or time."""
    with _lock:
        row = _db().execute(
            "SELECT id, fed_at, source, note FROM feed_event "
            "WHERE pet_id = ? ORDER BY fed_at DESC, id DESC LIMIT 1", (pet_id,)
        ).fetchone()
    if not row:
        return None
    return {
        "id": row[0],
        "fed_at": row[1],
        "source": row[2] or "visitor",
        "note": row[3],
    }


def has_feed_in_window(start: datetime, end: datetime,
                       pet_id: str = "roll_roll") -> bool:
    with _lock:
        row = _db().execute(
            "SELECT COUNT(*) FROM feed_event WHERE fed_at >= ? AND fed_at <= ? AND pet_id = ?",
            (start.isoformat(), end.isoformat(), pet_id),
        ).fetchone()
    return bool(row and row[0])


def _reservation_row(row: tuple | None) -> dict | None:
    if row is None:
        return None
    return dict(zip(
        ("id", "meal_date", "starts_at", "ends_at", "status", "reason",
         "created_at", "updated_at", "notify_pending", "pet_id"), row,
    ))


def get_wet_reservation(meal_date: str, pet_id: str = "roll_roll") -> dict | None:
    if _conn is None:
        return None
    with _lock:
        row = _db().execute(
            "SELECT id, meal_date, starts_at, ends_at, status, reason, created_at, "
            "updated_at, notify_pending, pet_id FROM wet_food_reservation "
            "WHERE meal_date = ? AND pet_id = ? AND status = 'scheduled' ORDER BY id DESC LIMIT 1",
            (meal_date, pet_id),
        ).fetchone()
    return _reservation_row(row)


def get_wet_reservations_for_guard(meal_date: str, pet_id: str = "roll_roll") -> list[dict]:
    if _conn is None:
        return []
    with _lock:
        rows = _db().execute(
            "SELECT id, meal_date, starts_at, ends_at, status, reason, created_at, "
            "updated_at, notify_pending, pet_id FROM wet_food_reservation "
            "WHERE meal_date = ? AND pet_id = ? AND status IN ('scheduled', 'completed', 'expired', 'cancelled_feed')",
            (meal_date, pet_id),
        ).fetchall()
    return [_reservation_row(row) for row in rows]


def get_due_wet_reservations(at: datetime) -> list[dict]:
    with _lock:
        rows = _db().execute(
            "SELECT id, meal_date, starts_at, ends_at, status, reason, created_at, "
            "updated_at, notify_pending, pet_id FROM wet_food_reservation "
            "WHERE status='scheduled' AND ends_at<=?",
            (at.isoformat(),),
        ).fetchall()
    return [_reservation_row(row) for row in rows]


def list_wet_reservations(at: datetime, pet_id: str = "roll_roll") -> list[dict]:
    with _lock:
        rows = _db().execute(
            "SELECT id, meal_date, starts_at, ends_at, status, reason, created_at, "
            "updated_at, notify_pending, pet_id FROM wet_food_reservation "
            "WHERE status='scheduled' AND pet_id=? AND ends_at>? ORDER BY starts_at LIMIT 30",
            (pet_id, at.isoformat()),
        ).fetchall()
    return [_reservation_row(row) for row in rows]


def save_wet_reservation(meal_date: str, starts_at: datetime, ends_at: datetime, at: datetime,
                         pet_id: str = "roll_roll") -> dict:
    with _lock:
        conn = _db()
        row = conn.execute(
            "SELECT id FROM wet_food_reservation WHERE meal_date = ? AND pet_id = ? AND status = 'scheduled'",
            (meal_date, pet_id),
        ).fetchone()
        if row:
            conn.execute(
                "UPDATE wet_food_reservation SET starts_at=?, ends_at=?, updated_at=? WHERE id=?",
                (starts_at.isoformat(), ends_at.isoformat(), at.isoformat(), row[0]),
            )
        else:
            conn.execute(
                "INSERT INTO wet_food_reservation "
                "(meal_date, starts_at, ends_at, created_at, updated_at, pet_id) VALUES (?, ?, ?, ?, ?, ?)",
                (meal_date, starts_at.isoformat(), ends_at.isoformat(), at.isoformat(), at.isoformat(), pet_id),
            )
        conn.commit()
    return get_wet_reservation(meal_date, pet_id)


def transition_wet_reservation(reservation_id: int, status: str, reason: str, at: datetime,
                               notify: bool = False) -> bool:
    with _lock:
        conn = _db()
        result = conn.execute(
            "UPDATE wet_food_reservation SET status=?, reason=?, updated_at=?, notify_pending=? "
            "WHERE id=? AND status='scheduled'",
            (status, reason, at.isoformat(), int(notify), reservation_id),
        )
        conn.commit()
    return result.rowcount > 0


def pending_wet_reservation_notifications() -> list[dict]:
    with _lock:
        rows = _db().execute(
            "SELECT id, meal_date, starts_at, ends_at, status, reason, created_at, "
            "updated_at, notify_pending, pet_id FROM wet_food_reservation WHERE notify_pending=1"
        ).fetchall()
    return [_reservation_row(row) for row in rows]


def clear_wet_reservation_notification(reservation_id: int) -> None:
    with _lock:
        conn = _db()
        conn.execute("UPDATE wet_food_reservation SET notify_pending=0 WHERE id=?", (reservation_id,))
        conn.commit()


def log_auto_feed_skip(meal_date: str, window: str, reservation_id: int, at: datetime) -> None:
    with _lock:
        conn = _db()
        conn.execute(
            "INSERT OR IGNORE INTO auto_feed_skip_log "
            "(meal_date, window, reservation_id, reason, created_at) VALUES (?, ?, ?, ?, ?)",
            (meal_date, window, reservation_id, "因罐頭預約而跳過", at.isoformat()),
        )
        conn.commit()


def _get_state(key: str, default: str = "") -> str:
    with _lock:
        row = _db().execute(
            "SELECT value FROM state WHERE key = ?", (key,)
        ).fetchone()
    return row[0] if row and row[0] is not None else default


def _set_state(key: str, value: str) -> None:
    with _lock:
        conn = _db()
        conn.execute(
            "INSERT INTO state (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )
        conn.commit()


def get_auto_feed_windows(pet_id: str = "roll_roll") -> list[str]:
    try:
        return json.loads(_get_state(_pet_state_key("auto_feed_windows", pet_id), "[]"))
    except ValueError:
        return []


def set_auto_feed_windows(windows: list[str], pet_id: str = "roll_roll") -> None:
    _set_state(_pet_state_key("auto_feed_windows", pet_id), json.dumps(windows))


def get_auto_feed_handled(pet_id: str = "roll_roll") -> dict:
    try:
        return json.loads(_get_state(_pet_state_key("auto_feed_handled", pet_id), "{}"))
    except ValueError:
        return {}


def set_auto_feed_handled(handled: dict, pet_id: str = "roll_roll") -> None:
    _set_state(_pet_state_key("auto_feed_handled", pet_id), json.dumps(handled))


def get_feed_inactivity_alert_key(pet_id: str = "roll_roll") -> str:
    return _get_state(_pet_state_key("feed_inactivity_alert_key", pet_id), "")


def set_feed_inactivity_alert_key(key: str, pet_id: str = "roll_roll") -> None:
    _set_state(_pet_state_key("feed_inactivity_alert_key", pet_id), key)


def set_auto_feed_pending(window: str, at: datetime, pet_id: str = "roll_roll") -> None:
    _set_state(_pet_state_key("auto_feed_pending", pet_id), json.dumps({"window": window, "at": at.isoformat()}))


def pop_auto_feed_pending(now: datetime, within_seconds: int, pet_id: str = "roll_roll") -> str | None:
    """Return (and clear) the pending auto-feed window if it was set within the
    last `within_seconds`, so the recorder can tag the matching feed_event as an
    auto-feed. Stale markers are cleared and ignored."""
    key = _pet_state_key("auto_feed_pending", pet_id)
    raw = _get_state(key, "")
    if not raw:
        return None
    try:
        data = json.loads(raw)
        at = datetime.fromisoformat(data["at"])
        window = data["window"]
    except (ValueError, KeyError):
        _set_state(key, "")
        return None
    _set_state(key, "")
    if (now - at).total_seconds() <= within_seconds:
        return window
    return None


def set_admin_feed_pending(at: datetime, pet_id: str = "roll_roll") -> None:
    """Mark a successful owner force-feed so the recorder can tag the
    matching PetKit dispense as ``source=admin`` instead of falling back to
    ``visitor``."""
    _set_state(_pet_state_key("admin_feed_pending", pet_id), at.isoformat())


def pop_admin_feed_pending(now: datetime, within_seconds: int, pet_id: str = "roll_roll") -> bool:
    """Consume a fresh owner force-feed marker.

    The recorder observes the PetKit counter asynchronously, so the marker is
    kept in ``state`` across process restarts and accepted only for a short
    window. Stale or invalid values are cleared rather than being allowed to
    mislabel a later dispense.
    """
    key = _pet_state_key("admin_feed_pending", pet_id)
    raw = _get_state(key, "")
    if not raw:
        return False
    try:
        at = datetime.fromisoformat(raw)
    except ValueError:
        _set_state(key, "")
        return False
    _set_state(key, "")
    return (now - at).total_seconds() <= within_seconds


def set_admin_test_pending(at: datetime, pet_id: str = "roll_roll") -> None:
    """Mark a simulated dispense so recorder does not reset cooldown."""
    _set_state(_pet_state_key("admin_test_pending", pet_id), at.isoformat())


def clear_admin_test_pending(pet_id: str = "roll_roll") -> None:
    _set_state(_pet_state_key("admin_test_pending", pet_id), "")


def pop_admin_test_pending(now: datetime, within_seconds: int, pet_id: str = "roll_roll") -> bool:
    """Consume one fresh simulated-dispense marker and clear stale values."""
    key = _pet_state_key("admin_test_pending", pet_id)
    raw = _get_state(key, "")
    if not raw:
        return False
    try:
        at = datetime.fromisoformat(raw)
    except ValueError:
        clear_admin_test_pending(pet_id)
        return False
    clear_admin_test_pending(pet_id)
    age = (now - at).total_seconds()
    return 0 <= age <= within_seconds


def set_visitor_feed_pending(ip: str | None, country: str | None, at: datetime,
                             pet_id: str = "roll_roll") -> None:
    """Stash a web visitor's IP + country at /feed time so the recorder can
    attach them to the matching dispense (and push a Telegram alert). Only the
    site's /feed sets this, so app/physical-button/admin feeds — which have no
    IP — never match and never get pushed."""
    key = "visitor_feed_pending" if pet_id == "roll_roll" else f"visitor_feed_pending_{pet_id}"
    _set_state(key, json.dumps(
        {"ip": ip, "country": country, "at": at.isoformat()}))


def pop_visitor_feed_pending(now: datetime, within_seconds: int,
                             pet_id: str = "roll_roll") -> dict | None:
    """Return (and clear) the pending web-visitor info if it was set within the
    last `within_seconds`. Stale/invalid markers are cleared and ignored."""
    key = "visitor_feed_pending" if pet_id == "roll_roll" else f"visitor_feed_pending_{pet_id}"
    raw = _get_state(key, "")
    if not raw:
        return None
    try:
        data = json.loads(raw)
        at = datetime.fromisoformat(data["at"])
    except (ValueError, KeyError):
        _set_state(key, "")
        return None
    _set_state(key, "")
    if (now - at).total_seconds() <= within_seconds:
        return {"ip": data.get("ip"), "country": data.get("country")}
    return None


def prune_feed_events(cutoff: datetime) -> None:
    with _lock:
        conn = _db()
        # Keep the meal and its later eater corrections for long-term statistics.
        # Video files follow the short retention period; clear stale links only.
        conn.execute("UPDATE feed_event SET clip = NULL, clip_ready_at = NULL "
                     "WHERE fed_at < ? AND clip IS NOT NULL", (cutoff.isoformat(),))
        conn.commit()


def count_feeds_today(day_start: datetime, pet_id: str = "roll_roll") -> int:
    # public (visitor) feeds only — admin/secret-channel feeds (including
    # the admin_test simulated-visitor button) are excluded, matching the
    # "訪客餵食咗" label this backs
    with _lock:
        row = _db().execute(
            "SELECT COUNT(*) FROM feed_log WHERE fed_at >= ? AND pet_id = ? "
            "AND (ip IS NULL OR (ip NOT LIKE 'admin:%' AND ip NOT LIKE 'admin_test:%' "
            "AND ip NOT LIKE 'admin_wet_food:%' AND ip NOT LIKE 'auto:%'))",
            (day_start.isoformat(), pet_id),
        ).fetchone()
    return row[0] if row else 0
