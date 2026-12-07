"""Estimate the extra-rinse rescue lift per rail family and rank shift water plans."""
from scipy.stats import norm

FAMILY_LABELS = {"hook": "挂钩", "slide": "滑轨"}


def wilson_interval(passed, tested, z):
    rate = passed / tested
    z2 = z * z
    denom = 1 + z2 / tested
    center = (rate + z2 / (2 * tested)) / denom
    margin = z * ((rate * (1 - rate) / tested + z2 / (4 * tested * tested)) ** .5) / denom
    return center - margin, center + margin


def lift_interval(rinse_passed, rinse_tested, direct_passed, direct_tested, z):
    """Newcombe hybrid score interval for rinse-arm minus direct-arm pass rate."""
    p_rinse, p_direct = rinse_passed / rinse_tested, direct_passed / direct_tested
    rinse_low, rinse_high = wilson_interval(rinse_passed, rinse_tested, z)
    direct_low, direct_high = wilson_interval(direct_passed, direct_tested, z)
    point = p_rinse - p_direct
    lower = point - ((p_rinse - rinse_low) ** 2 + (direct_high - p_direct) ** 2) ** .5
    upper = point + ((rinse_high - p_rinse) ** 2 + (p_direct - direct_low) ** 2) ** .5
    return {"point": round(point, 4), "lower": round(max(lower, -1), 4), "upper": round(min(upper, 1), 4)}


def family_outlook(row, z):
    direct_tested, rinse_tested = row["direct_tested"], row["rinse_tested"]
    outlook = {
        "rail_family": row["rail_family"],
        "family_label": FAMILY_LABELS.get(row["rail_family"], row["rail_family"]),
        "direct": {"tested": direct_tested, "passed": row["direct_passed"],
                   "pass_rate": round(row["direct_passed"] / direct_tested, 4) if direct_tested else None},
        "rinse": {"tested": rinse_tested, "passed": row["rinse_passed"],
                  "pass_rate": round(row["rinse_passed"] / rinse_tested, 4) if rinse_tested else None},
        "held_total": row["held_total"],
        "rinse_arm_held": row["rinse_arm_held"],
    }
    lift = None
    if direct_tested and rinse_tested:
        lift = lift_interval(row["rinse_passed"], rinse_tested, row["direct_passed"], direct_tested, z)
    outlook["lift"] = lift
    if lift:
        outlook["expected_extra_rescued"] = {
            "point": round(lift["point"] * row["rinse_arm_held"], 2),
            "lower": round(lift["lower"] * row["rinse_arm_held"], 2),
            "upper": round(lift["upper"] * row["rinse_arm_held"], 2),
        }
    else:
        outlook["expected_extra_rescued"] = None
    upper_bound = lift["upper"] if lift else 1.0
    outlook["score"] = round(upper_bound * row["rinse_arm_held"], 4) if row["rinse_arm_held"] else None
    return outlook


def recommend(families):
    eligible = [f for f in families if f["rinse_arm_held"] > 0]
    if not eligible:
        return None, "各栏型当前都没有可加冲的暂扣板，本班不派水"
    ranked = sorted(
        eligible,
        key=lambda f: (-f["score"], f["direct"]["tested"] + f["rinse"]["tested"], f["rail_family"]),
    )
    chosen = ranked[0]
    notes = []
    for family in ranked:
        label, held = family["family_label"], family["rinse_arm_held"]
        if family["lift"] is None:
            notes.append(f"{label}首测数据不足（直接 {family['direct']['tested']} 块、加冲 "
                         f"{family['rinse']['tested']} 块），按最宽区间估计，上限多救 {family['score']:.1f} 块")
        else:
            lift = family["lift"]
            notes.append(f"{label}合格率差 {lift['point']:+.1%}（95% 区间 {lift['lower']:+.1%}~{lift['upper']:+.1%}），"
                         f"本班可加冲 {held} 块，上限多救 {family['expected_extra_rescued']['upper']:.1f} 块")
    reason = f"选{chosen['family_label']}（{chosen['rail_family']}）：上限多救块数最高。" + "；".join(notes)
    if chosen["lift"] is None or chosen["direct"]["tested"] + chosen["rinse"]["tested"] < 24:
        reason += "。该栏型首测样本少，本班加冲同时用于摸清加冲是否有效"
    return {"rail_family": chosen["rail_family"], "family_label": chosen["family_label"],
            "score": chosen["score"]}, reason


def forecast(rows, confidence=.95):
    z = float(norm.ppf(1 - (1 - confidence) / 2))
    families = [family_outlook(row, z) for row in rows]
    choice, reason = recommend(families)
    return {"confidence": confidence, "families": families,
            "recommendation": choice, "reason": reason}
