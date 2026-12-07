CREATE TABLE hold_lottery_boards (
    code text PRIMARY KEY,
    divider text NOT NULL REFERENCES stock_dividers(code),
    rail_family text NOT NULL CHECK(rail_family IN ('hook','slide')),
    arm text NOT NULL CHECK(arm IN ('direct','rinse')),
    drawn_by text NOT NULL REFERENCES users(username),
    drawn_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE hold_retests (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    board text NOT NULL REFERENCES hold_lottery_boards(code),
    shift_code text NOT NULL,
    passed boolean NOT NULL,
    occurred_at timestamptz NOT NULL DEFAULT now(),
    recorded_by text NOT NULL REFERENCES users(username),
    recorded_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX board_retests ON hold_retests(board,occurred_at,id);
CREATE TABLE rinse_shift_plans (
    shift_code text PRIMARY KEY,
    rail_family text NOT NULL CHECK(rail_family IN ('hook','slide')),
    rationale jsonb NOT NULL,
    planned_by text NOT NULL REFERENCES users(username),
    planned_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE rinse_water_grants (
    shift_code text NOT NULL REFERENCES rinse_shift_plans(shift_code),
    board text NOT NULL REFERENCES hold_lottery_boards(code),
    granted_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (shift_code,board)
);
