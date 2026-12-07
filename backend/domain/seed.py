"""Prepare Luhua's vacated (or held) fixtures and reference divider measurements."""
from random import Random


def seed(conn):
    conn.execute(
        """
        INSERT INTO cage_positions(code,room,rail_width_mm,rail_family,empty_confirmed) VALUES
          ('LH-CAGE-01','芦花救助站后区空位',390,'hook',true),
          ('LH-CAGE-02','芦花救助站后区空位',398,'slide',true),
          ('LH-CAGE-HOLD','芦花救助站暂缓区',390,'hook',false) ON CONFLICT(code) DO NOTHING
        """
    )
    conn.execute(
        """
        INSERT INTO stock_dividers(code,divider_width_mm,rail_family,mounting_clips,stock_ref) VALUES
          ('DIV-A390',390,'hook',4,'DIV-RACK-48'),('DIV-B398',398,'slide',6,'DIV-RACK-55'),
          ('DIV-W410',410,'hook',4,'DIV-RACK-62') ON CONFLICT(code) DO NOTHING
        """
    )
    rng = Random(6403)
    with conn.cursor() as cursor:
        cursor.executemany(
            """
            INSERT INTO clean_load_references(reference,rail_family,fixture_n,deflection_mm,sanitation_batch)
            VALUES(%s,%s,30,%s,%s) ON CONFLICT(reference) DO NOTHING
            """,
            [
                (f"{rail.upper()}-REF-{ix:02}", rail, round(1.15 + shift + rng.lognormvariate(-.17, .24), 3),
                 f"WIPE-B{ix % 3}")
                for rail, shift in (("hook", 0), ("slide", .3)) for ix in range(36)
            ],
        )
    seed_hold_lottery(conn)


def seed_hold_lottery(conn):
    with conn.cursor() as cursor:
        cursor.executemany(
            """
            INSERT INTO stock_dividers(code,divider_width_mm,rail_family,mounting_clips,stock_ref)
            VALUES(%s,%s,%s,%s,%s) ON CONFLICT(code) DO NOTHING
            """,
            [
                (f"DIV-HOLD-{tag}{ix:02}", width, rail, clips, f"DIV-HOLD-RACK-{tag}{ix:02}")
                for rail, tag, width, clips in (("hook", "H", 390, 4), ("slide", "S", 398, 6))
                for ix in range(1, 13)
            ],
        )
        boards = [
            (f"HELD-{tag}{ix:02}", f"DIV-HOLD-{tag}{ix:02}", rail, "rinse" if ix % 2 else "direct")
            for rail, tag in (("hook", "H"), ("slide", "S")) for ix in range(1, 13)
        ]
        cursor.executemany(
            """
            INSERT INTO hold_lottery_boards(code,divider,rail_family,arm,drawn_by)
            VALUES(%s,%s,%s,%s,'operator') ON CONFLICT(code) DO NOTHING
            """,
            boards,
        )
        rng = Random(4177)
        rates = {"hook": {"direct": .55, "rinse": .85}, "slide": {"direct": .5, "rinse": .7}}
        retests = []
        for code, _, rail, arm in boards:
            ix = int(code[-2:])
            arm_seq = ix // 2 if arm == "direct" else (ix + 1) // 2
            if arm_seq > (5 if rail == "hook" else 3):
                continue
            retests.append((code, f"SEED-SHIFT-{1 + ix % 3}", rng.random() < rates[rail][arm]))
        cursor.executemany(
            """
            INSERT INTO hold_retests(board,shift_code,passed,recorded_by)
            SELECT %s,%s,%s,'operator'
            WHERE NOT EXISTS (SELECT 1 FROM hold_retests WHERE board=%s)
            """,
            [(code, shift, passed, code) for code, shift, passed in retests],
        )
