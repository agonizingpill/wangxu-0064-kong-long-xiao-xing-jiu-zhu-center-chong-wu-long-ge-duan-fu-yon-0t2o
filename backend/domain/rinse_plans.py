"""Compute per-family rinse forecasts and commit one rail family's water per shift."""
from psycopg.types.json import Jsonb

from core.errors import DomainError
from domain.rinse_lift import forecast

STATS_SQL = """
WITH first_retests AS (
    SELECT DISTINCT ON (board) board, passed
    FROM hold_retests
    ORDER BY board, occurred_at, id
),
arm_stats AS (
    SELECT b.rail_family, b.arm,
           count(f.board) AS tested,
           count(f.board) FILTER (WHERE f.passed) AS passed
    FROM hold_lottery_boards b
    LEFT JOIN first_retests f ON f.board = b.code
    GROUP BY b.rail_family, b.arm
),
held AS (
    SELECT b.rail_family,
           count(*) AS held_total,
           count(*) FILTER (WHERE b.arm='rinse') AS rinse_arm_held
    FROM hold_lottery_boards b
    WHERE NOT EXISTS (SELECT 1 FROM hold_retests r WHERE r.board=b.code AND r.passed)
    GROUP BY b.rail_family
)
SELECT f.rail_family,
       coalesce(h.held_total,0) AS held_total,
       coalesce(h.rinse_arm_held,0) AS rinse_arm_held,
       coalesce(d.tested,0) AS direct_tested,
       coalesce(d.passed,0) AS direct_passed,
       coalesce(r.tested,0) AS rinse_tested,
       coalesce(r.passed,0) AS rinse_passed
FROM (SELECT DISTINCT rail_family FROM hold_lottery_boards) f
LEFT JOIN held h ON h.rail_family=f.rail_family
LEFT JOIN arm_stats d ON d.rail_family=f.rail_family AND d.arm='direct'
LEFT JOIN arm_stats r ON r.rail_family=f.rail_family AND r.arm='rinse'
ORDER BY f.rail_family
"""


def preview(conn):
    return forecast(conn.execute(STATS_SQL).fetchall())


def commit(conn, body, actor):
    analysis = preview(conn)
    if not analysis["recommendation"]:
        raise DomainError(409, analysis["reason"])
    family = analysis["recommendation"]["rail_family"]
    plan = conn.execute(
        """
        INSERT INTO rinse_shift_plans(shift_code,rail_family,rationale,planned_by)
        VALUES (%s,%s,%s,%s) RETURNING *
        """, (body.shift_code, family, Jsonb(analysis), actor),
    ).fetchone()
    grants = conn.execute(
        """
        INSERT INTO rinse_water_grants(shift_code,board)
        SELECT %s, b.code FROM hold_lottery_boards b
        WHERE b.rail_family=%s AND b.arm='rinse'
          AND NOT EXISTS (SELECT 1 FROM hold_retests r WHERE r.board=b.code AND r.passed)
        ON CONFLICT(shift_code,board) DO NOTHING RETURNING board
        """, (body.shift_code, family),
    ).fetchall()
    return {"plan": plan, "water_boards": [grant["board"] for grant in grants], "forecast": analysis}


def read(conn, shift_code):
    plan = conn.execute("SELECT * FROM rinse_shift_plans WHERE shift_code=%s", (shift_code,)).fetchone()
    if not plan:
        raise DomainError(404, "Rinse shift plan not found")
    grants = conn.execute(
        "SELECT board,granted_at FROM rinse_water_grants WHERE shift_code=%s ORDER BY board", (shift_code,),
    ).fetchall()
    return {"plan": plan, "water_boards": grants}
