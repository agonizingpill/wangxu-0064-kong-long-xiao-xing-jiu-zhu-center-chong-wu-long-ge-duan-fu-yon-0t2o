"""Register held boards drawn into direct/rinse arms and record their retests."""
from core.errors import DomainError
from domain.cage_stock import divider


def enroll(conn, body, actor):
    panel = divider(conn, body.divider)
    taken = conn.execute("SELECT 1 FROM hold_lottery_boards WHERE divider=%s LIMIT 1", (body.divider,)).fetchone()
    if taken:
        raise DomainError(409, "Divider already entered the held-board lottery")
    return conn.execute(
        """
        INSERT INTO hold_lottery_boards(code,divider,rail_family,arm,drawn_by)
        VALUES (%s,%s,%s,%s,%s) RETURNING *
        """, (body.code, body.divider, panel["rail_family"], body.arm, actor),
    ).fetchone()


def get(conn, code, lock=False):
    query = "SELECT * FROM hold_lottery_boards WHERE code=%s"
    if lock:
        query += " FOR UPDATE"
    result = conn.execute(query, (code,)).fetchone()
    if not result:
        raise DomainError(404, "Held board lottery record not found")
    return result


def first_retest(conn, code):
    return conn.execute(
        "SELECT * FROM hold_retests WHERE board=%s ORDER BY occurred_at, id LIMIT 1", (code,),
    ).fetchone()


def record_retest(conn, code, body, actor):
    board = get(conn, code, lock=True)
    retest = conn.execute(
        """
        INSERT INTO hold_retests(board,shift_code,passed,occurred_at,recorded_by)
        VALUES (%s,%s,%s,COALESCE(%s, now()),%s) RETURNING *
        """, (code, body.shift_code, body.passed, body.occurred_at, actor),
    ).fetchone()
    water = None
    if board["arm"] == "rinse":
        planned = conn.execute(
            "SELECT 1 FROM rinse_shift_plans WHERE shift_code=%s AND rail_family=%s",
            (body.shift_code, board["rail_family"]),
        ).fetchone()
        if planned:
            granted = conn.execute(
                """
                INSERT INTO rinse_water_grants(shift_code,board) VALUES (%s,%s)
                ON CONFLICT(shift_code,board) DO NOTHING RETURNING shift_code
                """, (body.shift_code, code),
            ).fetchone()
            water = {"shift_code": body.shift_code, "newly_granted": bool(granted)}
    first = first_retest(conn, code)
    return {"retest": retest, "counts_as_first_retest": first["id"] == retest["id"], "water": water}


def detail(conn, code):
    board = get(conn, code)
    retests = conn.execute(
        "SELECT * FROM hold_retests WHERE board=%s ORDER BY occurred_at, id", (code,),
    ).fetchall()
    grants = conn.execute(
        "SELECT shift_code,granted_at FROM rinse_water_grants WHERE board=%s ORDER BY shift_code", (code,),
    ).fetchall()
    return {"board": board, "first_retest": retests[0] if retests else None, "retests": retests,
            "water_grants": grants, "rescued": any(row["passed"] for row in retests)}
