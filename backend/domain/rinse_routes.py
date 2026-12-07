"""Schedule the single rail family that receives extra-rinse water each shift."""
from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain import hold_boards, rinse_plans
from domain.contracts import HoldBoardInput, RetestInput, ShiftPlanInput

router = APIRouter(tags=["暂扣板加冲排班"])


@router.post("/hold-boards", status_code=201)
def hold(body: HoldBoardInput, actor=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return hold_boards.enroll(conn, body, actor["username"])


@router.get("/hold-boards/{code}")
def board(code: str, _actor=Depends(allow())):
    with transaction() as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        return hold_boards.detail(conn, code)


@router.post("/hold-boards/{code}/retests", status_code=201)
def retest(code: str, body: RetestInput, actor=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return hold_boards.record_retest(conn, code, body, actor["username"])


@router.get("/hold-rinse-forecast")
def preview(_actor=Depends(allow())):
    with transaction() as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        return rinse_plans.preview(conn)


@router.post("/rinse-shift-plans", status_code=201)
def plan(body: ShiftPlanInput, actor=Depends(allow("admin"))):
    with transaction() as conn:
        return rinse_plans.commit(conn, body, actor["username"])


@router.get("/rinse-shift-plans/{shift_code}")
def planned(shift_code: str, _actor=Depends(allow())):
    with transaction() as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        return rinse_plans.read(conn, shift_code)
