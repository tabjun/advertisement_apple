"""#168 노출 부족 vs 클릭 부진 재집계 (#166 검색어x매체x기기x일자 보고서).

입력 (모두 result/ 아래, 재조회 없음)
  juice_purchase_reason_165/ad_queries_2026-11-19_2026-12-03.csv  (454행)
  juice_purchase_reason_165/ad_queries_2026-01_05.csv             (3,952행)
  juice_search_card_154/daily_media_1124_1203.csv                 (#161 상품 일별 매체, 대조용)
  juice_analysis_2026-11-16/monthly_observed.csv                  (#165 월별 253클릭, 대조용)
출력
  result/juice_query_exposure_168/{analysis_168.json, intent_media.csv, period_media.csv, query_intent_map.csv,
                                    fig_intent_media_168.png, fig_period_168.png}
"""
import csv
import json
import math
import re
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "result"
SRC = RES / "juice_purchase_reason_165"
OUT = RES / "juice_query_exposure_168"
OUT.mkdir(exist_ok=True)
plt.rcParams["font.family"] = "Malgun Gothic"
plt.rcParams["axes.unicode_minus"] = False


def load(name):
    rows = list(csv.DictReader(open(SRC / name, encoding="utf-8-sig")))
    for r in rows:
        r["imp"] = int(r["impressions"])
        r["clk"] = int(r["clicks"])
        r["conv"] = float(r["total_conversions"])
        r["buy"] = float(r["purchase_conversions"])
        r["cost"] = float(r["cost_krw"])
        r["rank"] = float(r["avg_impression_rank"]) if r["avg_impression_rank"] not in ("", "-") else None
    return rows


recent = load("ad_queries_2026-11-19_2026-12-03.csv")
past = load("ad_queries_2026-01_05.csv")

# ---------- 0. 원본 검산 (#166 표와 대조) ----------
def tot(rows):
    return {"rows": len(rows), "zero_click_rows": sum(1 for r in rows if r["clk"] == 0),
            "imp": sum(r["imp"] for r in rows), "clk": sum(r["clk"] for r in rows),
            "conv": sum(r["conv"] for r in rows), "buy": sum(r["buy"] for r in rows),
            "cost": sum(r["cost"] for r in rows)}

T_recent, T_past = tot(recent), tot(past)
assert (T_recent["rows"], T_recent["zero_click_rows"], T_recent["imp"], T_recent["clk"]) == (454, 442, 2811, 16)
assert (T_past["rows"], T_past["zero_click_rows"], T_past["imp"], T_past["clk"]) == (3952, 3756, 46463, 235)
assert (T_recent["conv"], T_recent["buy"], T_past["conv"], T_past["buy"]) == (0, 0, 8, 5)

# ---------- 1. 매체 묶음 ----------
NAVER_MOBILE = {"네이버 통합검색 - 모바일", "네이버플러스 스토어 - 모바일", "네이버 쇼핑 - 모바일", "네이버 검색탭 - 모바일",
                "네이버 통합검색 추천-모바일", "네이버 통합검색 네이버플러스 스토어 - 모바일", "네이버 쇼핑 추천 - 모바일"}


def media_group(r):
    m = r["media_name"]
    if r["device"] == "PC":
        return "PC 전체"
    if m in NAVER_MOBILE:
        return "네이버 자체 모바일"
    if m.startswith("당근"):
        return "당근 모바일"
    return "기타 제휴 모바일"


for r in recent + past:
    r["mg"] = media_group(r)
    r["is_nv_integrated"] = r["media_name"] == "네이버 통합검색 - 모바일"

# ---------- 2. 검색 의도 분류 (#165 9묶음을 실제 검색어에 적용) ----------
OUR_FARM = r"^(청송)?(잘생긴)?삼형제농원"
OTHER_REGION = r"밀양|문경|영주|안동|봉화|무주|장수|예산|충주|거창|의성|영천|포항|제주|대구|경북|홍천|정선|동래|산성"
NAME_ORIGIN = r"청송|얼음골|사과하나"
SPEC = r"\d+포|\d+개|\d+팩|\d+봉|\d+ML|\d+ml|박스"
FAMILY = r"아기|유아|어린이|키즈|아이|임산부|선물|명절|부모님|설날|추석"
INFO = r"효능|효과|칼로리|당뇨|다이어트|만들기|만드는|보관|NFC|100%|무첨가|무설탕|생사과|생즙|착즙|유기농|무농약|저온|원액|비교|추천|가격|최저가|가성비|후기"
GENERIC = r"^(사과즙|사과주스|사과쥬스|애플주스|사과음료|사과즙주스|사과)$"
OTHER_BRAND_OR_FARM = r"농원|농장|농수산|형제|식품|마을|팜|하이크린|엉겅퀴|산들내음|그린다|꿀맛|꿀"
APPLE_JUICE = r"사과즙|사과주스|사과쥬스|애플|사과생즙|사과"


def intent(q):
    """우선순위 규칙. 반환: (의도, 규칙 설명)"""
    if re.search(OUR_FARM, q):
        return "우리 농원명"
    if q == "얼음골":
        return "얼음골 단독(지명 모호)"
    if re.search(OTHER_REGION, q):
        return "다른 산지"
    has_origin = re.search(NAME_ORIGIN, q)
    if has_origin and re.search(OTHER_BRAND_OR_FARM, q) and not re.search(r"^청송(얼음골)?사과(즙|주스)?$", q):
        return "다른 브랜드·상호"
    if has_origin:
        if re.search(FAMILY, q):
            return "가족·용도"
        if re.search(SPEC, q, re.I):
            return "이름·산지+규격"
        return "이름·산지"
    if re.search(OTHER_BRAND_OR_FARM, q):
        return "다른 브랜드·상호"
    if re.search(FAMILY, q):
        return "가족·용도"
    if re.search(SPEC, q, re.I) and re.search(APPLE_JUICE, q):
        return "구성·양"
    if re.search(INFO, q, re.I) and re.search(APPLE_JUICE, q):
        return "정보 탐색(원료·효능·추천)"
    if re.search(GENERIC, q):
        return "일반 비교"
    if re.search(APPLE_JUICE, q):
        return "일반 비교"
    return "미분류"


INTENT_ORDER = ["일반 비교", "구성·양", "정보 탐색(원료·효능·추천)", "가족·용도", "이름·산지", "이름·산지+규격",
                "얼음골 단독(지명 모호)", "우리 농원명", "다른 브랜드·상호", "다른 산지", "미분류"]
GENERIC_GROUP = {"일반 비교", "구성·양", "정보 탐색(원료·효능·추천)", "가족·용도"}  # 우리 이름을 모르는 비교 검색
for r in recent + past:
    r["intent"] = intent(r["search_term"])

qmap = defaultdict(lambda: {"recent_imp": 0, "recent_clk": 0, "past_imp": 0, "past_clk": 0, "past_buy": 0})
for r in recent:
    qmap[r["search_term"]]["recent_imp"] += r["imp"]; qmap[r["search_term"]]["recent_clk"] += r["clk"]
for r in past:
    qmap[r["search_term"]]["past_imp"] += r["imp"]; qmap[r["search_term"]]["past_clk"] += r["clk"]
    qmap[r["search_term"]]["past_buy"] += r["buy"]
with open(OUT / "query_intent_map.csv", "w", encoding="utf-8-sig", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["search_term", "intent", "recent_imp", "recent_clk", "past_imp", "past_clk", "past_purchase"])
    for q, v in sorted(qmap.items(), key=lambda x: -(x[1]["recent_imp"] + x[1]["past_imp"])):
        w.writerow([q, intent(q), v["recent_imp"], v["recent_clk"], v["past_imp"], v["past_clk"], v["past_buy"]])


def agg(rows):
    imp = sum(r["imp"] for r in rows)
    clk = sum(r["clk"] for r in rows)
    rk = [(r["rank"], r["imp"]) for r in rows if r["rank"] is not None and r["imp"] > 0]
    rimp = sum(i for _, i in rk)
    return {"imp": imp, "clk": clk, "ctr_pct": round(100 * clk / imp, 2) if imp else None,
            "buy": sum(r["buy"] for r in rows), "conv": sum(r["conv"] for r in rows),
            "cost": round(sum(r["cost"] for r in rows)),
            "rank_w": round(sum(a * i for a, i in rk) / rimp, 2) if rimp else None,
            "rank_cover_pct": round(100 * rimp / imp, 1) if imp else None,
            "rows": len(rows)}


def upper95_zero(n):
    return round(100 * (1 - 0.05 ** (1 / n)), 2) if n else None


MG = ["네이버 자체 모바일", "당근 모바일", "기타 제휴 모바일", "PC 전체"]
intent_media = []
for label, rows in (("2026-01~05", past), ("2026-11-19~12-03", recent)):
    for it in INTENT_ORDER:
        for mg in MG + ["(네이버 모바일 통합검색)"]:
            if mg == "(네이버 모바일 통합검색)":
                sub = [r for r in rows if r["intent"] == it and r["is_nv_integrated"]]
            else:
                sub = [r for r in rows if r["intent"] == it and r["mg"] == mg]
            a = agg(sub)
            a.update({"period": label, "intent": it, "media": mg,
                      "status": "보고서 행 없음" if not sub else ("전환 0" if a["buy"] == 0 else "")})
            intent_media.append(a)
with open(OUT / "intent_media.csv", "w", encoding="utf-8-sig", newline="") as fh:
    keys = ["period", "intent", "media", "rows", "imp", "clk", "ctr_pct", "buy", "conv", "cost", "rank_w", "rank_cover_pct", "status"]
    w = csv.DictWriter(fh, fieldnames=keys, extrasaction="ignore")
    w.writeheader()
    w.writerows(intent_media)


def im(period, it, mg):
    return next(x for x in intent_media if x["period"] == period and x["intent"] == it and x["media"] == mg)


# 의도별 합계(매체 전체)와 비교 묶음 합계
intent_total = {}
for label, rows in (("2026-01~05", past), ("2026-11-19~12-03", recent)):
    total_imp = sum(r["imp"] for r in rows)
    intent_total[label] = {}
    for it in INTENT_ORDER:
        a = agg([r for r in rows if r["intent"] == it])
        a["imp_share_pct"] = round(100 * a["imp"] / total_imp, 1)
        intent_total[label][it] = a
    for name, cond in (("비교 검색 묶음(이름 모름)", lambda r: r["intent"] in GENERIC_GROUP),
                       ("이름·산지 묶음(규격 포함)", lambda r: r["intent"] in ("이름·산지", "이름·산지+규격"))):
        for mg in MG:
            a = agg([r for r in rows if cond(r) and r["mg"] == mg])
            intent_total[label][f"{name}|{mg}"] = a
        intent_total[label][f"{name}|전체"] = agg([r for r in rows if cond(r)])

# 정확 검색어 검산표
EXACT = ["사과즙", "청송사과즙", "사과즙50포", "아기사과즙", "사과즙효능"]
exact = {}
for q in EXACT:
    exact[q] = {}
    for label, rows in (("recent", recent), ("past", past)):
        allq = [r for r in rows if r["search_term"] == q]
        nv = [r for r in allq if r["mg"] == "네이버 자체 모바일"]
        exact[q][label] = {"all": agg(allq) if allq else "행 없음", "naver_mobile": agg(nv) if nv else "행 없음",
                           "by_media": {m: sum(r["imp"] for r in allq if r["media_name"] == m) for m in {r["media_name"] for r in allq}}}
assert exact["사과즙"]["recent"]["all"]["imp"] == 9 and exact["사과즙"]["past"]["all"]["imp"] == 4019
assert exact["청송사과즙"]["recent"]["naver_mobile"]["imp"] == 205 and exact["청송사과즙"]["past"]["naver_mobile"]["clk"] == 20

# ---------- 3. 기간 분해 (11/19~23, 11/24~27, 11/28~30, 12/1~3) ----------
PERIODS = [("11/19~23", "2026-11-19", "2026-11-23"), ("11/24~27", "2026-11-24", "2026-11-27"),
           ("11/28~30", "2026-11-28", "2026-11-30"), ("12/1~3", "2026-12-01", "2026-12-03")]
period_rows = []
base = {}
for mg in ["네이버 자체 모바일", "당근 모바일"]:
    for pname, s, e in PERIODS:
        sub = [r for r in recent if r["mg"] == mg and s <= r["date"] <= e]
        a = agg(sub)
        name_origin = [r for r in sub if r["intent"] in ("이름·산지", "이름·산지+규격")]
        cs = [r for r in sub if r["search_term"] == "청송사과즙"]
        generic = [r for r in sub if r["intent"] in GENERIC_GROUP]
        other = [r for r in sub if r["intent"] in ("다른 브랜드·상호", "다른 산지", "우리 농원명", "얼음골 단독(지명 모호)", "미분류")]
        a.update({"media": mg, "period": pname, "days": (int(e[-2:]) - int(s[-2:]) + 1) if s[5:7] == e[5:7] else None,
                  "imp_per_day": None,
                  "청송사과즙_imp": sum(r["imp"] for r in cs), "청송사과즙_clk": sum(r["clk"] for r in cs),
                  "청송사과즙_rank_w": agg(cs)["rank_w"] if cs else None,
                  "name_origin_share_pct": round(100 * sum(r["imp"] for r in name_origin) / a["imp"], 1) if a["imp"] else None,
                  "generic_imp": sum(r["imp"] for r in generic),
                  "other_share_pct": round(100 * sum(r["imp"] for r in other) / a["imp"], 1) if a["imp"] else None,
                  "upper95_ctr_if_zero": upper95_zero(a["imp"]) if a["clk"] == 0 else None})
        a["imp_per_day"] = round(a["imp"] / a["days"], 1) if a["days"] else None
        period_rows.append(a)
    # 기준 구간(11/19~23) 대비, 검색어 묶음 구성을 고정했을 때의 기대 클릭
    first = [r for r in recent if r["mg"] == mg and PERIODS[0][1] <= r["date"] <= PERIODS[0][2]]
    grp_ctr = {}
    for g in ("이름·산지", "이름·산지+규격", "기타"):
        sub = [r for r in first if (r["intent"] == g if g != "기타" else r["intent"] not in ("이름·산지", "이름·산지+규격"))]
        grp_ctr[g] = (sum(r["clk"] for r in sub) / sum(r["imp"] for r in sub)) if sum(r["imp"] for r in sub) else 0
    base[mg] = grp_ctr
    for pr in period_rows:
        if pr["media"] != mg or pr["period"] == PERIODS[0][0]:
            continue
        s, e = next((p[1], p[2]) for p in PERIODS if p[0] == pr["period"])
        sub = [r for r in recent if r["mg"] == mg and s <= r["date"] <= e]
        exp = 0.0
        for r in sub:
            g = r["intent"] if r["intent"] in ("이름·산지", "이름·산지+규격") else "기타"
            exp += r["imp"] * grp_ctr[g]
        pr["expected_clk_at_1119_23_ctr_by_group"] = round(exp, 2)
        pr["p_le_observed_if_expected"] = round(sum(math.exp(-exp) * exp ** k / math.factorial(k) for k in range(pr["clk"] + 1)), 3)

with open(OUT / "period_media.csv", "w", encoding="utf-8-sig", newline="") as fh:
    keys = ["media", "period", "days", "imp", "imp_per_day", "clk", "ctr_pct", "upper95_ctr_if_zero", "rank_w", "rank_cover_pct",
            "청송사과즙_imp", "청송사과즙_clk", "청송사과즙_rank_w", "name_origin_share_pct", "generic_imp", "other_share_pct",
            "expected_clk_at_1119_23_ctr_by_group", "p_le_observed_if_expected", "buy", "cost"]
    w = csv.DictWriter(fh, fieldnames=keys, extrasaction="ignore")
    w.writeheader()
    w.writerows(period_rows)

# ---------- 4. 다른 보고서와의 대조 ----------
dm = list(csv.DictReader(open(RES / "juice_search_card_154/daily_media_1124_1203.csv", encoding="utf-8-sig")))
dm_imp = sum(int(r["impressions"]) for r in dm)
dm_clk = sum(int(r["clicks"]) for r in dm)
q_1124 = [r for r in recent if r["date"] >= "2026-11-24"]
mon = list(csv.DictReader(open(RES / "juice_analysis_2026-11-16/monthly_observed.csv", encoding="utf-8-sig")))
mon_by = {r["month"]: (float(r["clicks"]), float(r["events"])) for r in mon}
q_by_month = defaultdict(lambda: [0, 0, 0.0])
for r in past:
    q_by_month[r["date"][:7]][0] += r["imp"]; q_by_month[r["date"][:7]][1] += r["clk"]; q_by_month[r["date"][:7]][2] += r["conv"]
reconcile = {
    "daily_media_1124_1203(상품 일별 매체 보고서)": {"imp": dm_imp, "clk": dm_clk},
    "query_report_1124_1203(검색어 보고서)": {"imp": sum(r["imp"] for r in q_1124), "clk": sum(r["clk"] for r in q_1124)},
    "monthly_observed_vs_query_2026": {m: {"monthly_report_clk": mon_by.get(m, (None,))[0], "query_report_clk": q_by_month[m][1],
                                           "monthly_events": mon_by.get(m, (None, None))[1], "query_conv": q_by_month[m][2],
                                           "query_imp": q_by_month[m][0]}
                                       for m in ["2026-01", "2026-02", "2026-03", "2026-04", "2026-05"]},
}

# 구매완료가 나온 검색어
buyers = defaultdict(lambda: {"buy": 0.0, "conv": 0.0, "media": set()})
for r in past:
    if r["conv"] > 0:
        buyers[r["search_term"]]["buy"] += r["buy"]; buyers[r["search_term"]]["conv"] += r["conv"]
        buyers[r["search_term"]]["media"].add(r["media_name"])
buyers = {k: {"buy": v["buy"], "conv": v["conv"], "media": sorted(v["media"]), "intent": intent(k)} for k, v in buyers.items()}


# ---------- 5. 추가 분해: 매체 묶음 합계, 이름·산지 하위(제품명 vs 산지 일반), 규격 검색 12/1 전후 ----------
def sub_name(q):
    return "제품명(얼음골·사과하나)" if re.search(r"얼음골|사과하나", q) else "산지 일반(청송)"


media_total = {}
for label, rows in (("2026-01~05", past), ("2026-11-19~12-03", recent)):
    total = agg(rows)
    media_total[label] = {}
    for mg in MG + ["(네이버 모바일 통합검색)"]:
        rs = [r for r in rows if (r["is_nv_integrated"] if mg.startswith("(") else r["mg"] == mg)]
        a = agg(rs)
        a["imp_share_pct"] = round(100 * a["imp"] / total["imp"], 1)
        a["clk_share_pct"] = round(100 * a["clk"] / total["clk"], 1) if total["clk"] else None
        media_total[label][mg] = a
name_split = {}
for label, rows in (("2026-01~05", past), ("2026-11-19~12-03", recent), ("2026-11-24~12-03", [r for r in recent if r["date"] >= "2026-11-24"])):
    name_split[label] = {}
    for mg in MG:
        for sn in ("제품명(얼음골·사과하나)", "산지 일반(청송)"):
            rs = [r for r in rows if r["intent"] in ("이름·산지", "이름·산지+규격") and r["mg"] == mg and sub_name(r["search_term"]) == sn]
            name_split[label][f"{mg}|{sn}"] = agg(rs)
# 1~5월 하위 묶음 CTR로 11/24~12/3 네이버 자체 모바일 이름·산지 기대 클릭
past_ctr = {sn: (lambda a: a["clk"] / a["imp"])(name_split["2026-01~05"][f"네이버 자체 모바일|{sn}"]) for sn in ("제품명(얼음골·사과하나)", "산지 일반(청송)")}
rs = [r for r in recent if r["date"] >= "2026-11-24" and r["mg"] == "네이버 자체 모바일" and r["intent"] in ("이름·산지", "이름·산지+규격")]
exp_jm = sum(r["imp"] * past_ctr[sub_name(r["search_term"])] for r in rs)
obs_jm = sum(r["clk"] for r in rs)
vs_janmay = {"imp": sum(r["imp"] for r in rs), "observed_clk": obs_jm, "expected_clk_at_janmay_subgroup_ctr": round(exp_jm, 2),
             "p_le_observed": round(sum(math.exp(-exp_jm) * exp_jm ** k / math.factorial(k) for k in range(obs_jm + 1)), 4),
             "rank_recent": agg(rs)["rank_w"],
             "rank_janmay": agg([r for r in past if r["mg"] == "네이버 자체 모바일" and r["intent"] in ("이름·산지", "이름·산지+규격")])["rank_w"]}
cs = [r for r in rs if r["search_term"] == "청송사과즙"]
cs_n = sum(r["imp"] for r in cs)
cs_past = agg([r for r in past if r["mg"] == "네이버 자체 모바일" and r["search_term"] == "청송사과즙"])
vs_janmay["청송사과즙_only"] = {"imp": cs_n, "clk": sum(r["clk"] for r in cs), "rank": agg(cs)["rank_w"],
                               "janmay_ctr_pct": cs_past["ctr_pct"], "janmay_rank": cs_past["rank_w"],
                               "p_zero_at_janmay_ctr": round(math.exp(-cs_n * cs_past["clk"] / cs_past["imp"]), 3)}
monthly_nv = {}
for mo in ["2026-01", "2026-02", "2026-03", "2026-04", "2026-05"]:
    monthly_nv[mo] = agg([r for r in past if r["date"][:7] == mo and r["mg"] == "네이버 자체 모바일"])
spec = {}
for lab, s0, e0 in (("11/19~11/30 (광고 제목에 120ml 50포 포함)", "2026-11-19", "2026-11-30"), ("12/1~12/3 (광고 제목 '청송 얼음골 사과즙 50포')", "2026-12-01", "2026-12-03")):
    rr = [r for r in recent if r["intent"] == "이름·산지+규격" and r["mg"] == "네이버 자체 모바일" and s0 <= r["date"] <= e0]
    a = agg(rr)
    a["upper95_ctr_if_zero"] = upper95_zero(a["imp"]) if a["clk"] == 0 else None
    a["top_queries"] = sorted({r["search_term"] for r in rr}, key=lambda q: -sum(x["imp"] for x in rr if x["search_term"] == q))[:6]
    spec[lab] = a
buy_by_media = defaultdict(float)
for r in past:
    buy_by_media[r["mg"]] += r["buy"]

result = {
    "request": 168,
    "check_totals": {"recent": T_recent, "past": T_past},
    "exact_queries": exact,
    "intent_total": intent_total,
    "unclassified_share": {k: v["미분류"]["imp_share_pct"] for k, v in intent_total.items()},
    "period_media": period_rows,
    "base_ctr_1119_23_by_group": base,
    "reconcile": reconcile,
    "purchase_queries_2026_01_05": buyers,
    "media_total": media_total,
    "name_split": name_split,
    "recent_vs_janmay_naver_mobile_name": vs_janmay,
    "monthly_naver_mobile_2026": monthly_nv,
    "spec_queries_naver_mobile": spec,
    "purchase_by_media_2026_01_05": dict(buy_by_media),
    "rules": {"order": "우리 농원명 → 얼음골 단독 → 다른 산지 → (청송·얼음골·사과하나 포함 시) 다른 상호 / 가족·용도 / 이름·산지+규격 / 이름·산지 → 다른 상호 → 가족·용도 → 구성·양 → 정보 탐색 → 일반 비교 → 미분류",
              "generic_group": sorted(GENERIC_GROUP),
              "media": {"네이버 자체 모바일": sorted(NAVER_MOBILE), "PC 전체": "device=PC 모든 매체", "당근 모바일": "당근마켓-모바일",
                        "기타 제휴 모바일": "그 외 모바일(다음·쇼핑하우·에누리·폴센트·네이트 등)"}},
}
json.dump(result, open(OUT / "analysis_168.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=list)

# ---------- 그림 1: 의도 x 매체 노출 (1~5월 vs 최근) ----------
show = ["일반 비교", "구성·양", "정보 탐색(원료·효능·추천)", "가족·용도", "이름·산지", "이름·산지+규격"]
colors = {"네이버 자체 모바일": "#2f6db3", "당근 모바일": "#e07b39", "기타 제휴 모바일": "#9aa5b1", "PC 전체": "#c9d2dc"}
fig, axes = plt.subplots(1, 2, figsize=(11, 5), dpi=150, sharey=True)
fig.patch.set_facecolor("white")
for ax, label, title in ((axes[0], "2026-01~05", "2026년 1~5월"), (axes[1], "2026-11-19~12-03", "2026년 11/19~12/3")):
    nv_vals = [im(label, it, "네이버 자체 모바일")["imp"] for it in show]
    dg_vals = [im(label, it, "당근 모바일")["imp"] for it in show]
    ot_vals = [im(label, it, "기타 제휴 모바일")["imp"] + im(label, it, "PC 전체")["imp"] for it in show]
    yy = list(range(len(show)))
    ax.barh([y - 0.27 for y in yy], nv_vals, height=0.26, color=colors["네이버 자체 모바일"], label="네이버 자체 모바일")
    ax.barh(yy, dg_vals, height=0.26, color=colors["당근 모바일"], label="당근 모바일")
    ax.barh([y + 0.27 for y in yy], ot_vals, height=0.26, color=colors["기타 제휴 모바일"], label="기타 제휴 모바일+PC")
    for i, it in enumerate(show):
        nv = im(label, it, "네이버 자체 모바일")
        dg = im(label, it, "당근 모바일")
        ax.text(nv["imp"] * 1.15 + 1, i - 0.27, f"{nv['imp']:,}회·{nv['clk']}클릭", va="center", fontsize=7.5, color=colors["네이버 자체 모바일"])
        ax.text(dg["imp"] * 1.15 + 1, i, f"{dg['imp']:,}회·{dg['clk']}클릭", va="center", fontsize=7.5, color="#a0522d")
    left = [max(x, y, z) for x, y, z in zip(nv_vals, dg_vals, ot_vals)]
    ax.set_xscale("symlog", linthresh=10)
    ax.set_title(title, loc="left", fontsize=11)
    ax.set_xlabel("광고 노출 (회, 로그 눈금)")
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_xlim(0, max(left) * 30 if max(left) else 10)
axes[0].set_yticks(range(len(show)), show)
axes[0].invert_yaxis()
h, l = axes[0].get_legend_handles_labels()
fig.legend(h, l, loc="upper left", bbox_to_anchor=(0.01, 0.93), ncol=4, frameon=False, fontsize=9)
fig.suptitle("검색 의도별 광고 노출: 비교 검색은 네이버 모바일에 거의 노출되지 않음", x=0.01, ha="left", fontsize=13)
fig.text(0.01, 0.01, "자료: 네이버애즈 검색어×매체×기기×일자 보고서(광고그룹 쇼핑검색#1_광고그룹#1, #166 내보내기). 광고 노출만 포함하며 자연검색 노출은 없음.\n분류 규칙은 scripts/analyze_query_exposure_168.py. 5/28~31은 보고서 행 없음.",
         fontsize=8, color="#555")
fig.tight_layout(rect=(0, 0.07, 1, 0.88))
fig.savefig(OUT / "fig_intent_media_168.png")
plt.close(fig)

# ---------- 그림 2: 기간별 네이버 자체 모바일 vs 당근 ----------
fig, axes = plt.subplots(1, 2, figsize=(11, 4.6), dpi=150)
fig.patch.set_facecolor("white")
for ax, mg in zip(axes, ["네이버 자체 모바일", "당근 모바일"]):
    pr = [p for p in period_rows if p["media"] == mg]
    x = range(len(pr))
    ax.bar(x, [p["imp_per_day"] for p in pr], color=colors[mg])
    for i, p in enumerate(pr):
        lab = f"{p['imp']}회 · {p['clk']}클릭"
        if p["clk"] == 0:
            lab += f"\n(CTR 상한 {p['upper95_ctr_if_zero']}%)"
        else:
            lab += f"\nCTR {p['ctr_pct']}%"
        lab += f"\n순위 {p['rank_w']}"
        ax.text(i, p["imp_per_day"] * 1.02, lab, ha="center", va="bottom", fontsize=8)
    ax.set_xticks(list(x), [p["period"] for p in pr])
    ax.set_ylabel("하루 평균 노출 (회)")
    ax.set_ylim(0, max(p["imp_per_day"] for p in pr) * 1.6)
    ax.set_title(mg, loc="left", fontsize=11)
    ax.spines[["top", "right"]].set_visible(False)
fig.suptitle("구간별 노출·클릭: 11/28 사진 교체 전(11/24~27)부터 네이버 모바일 클릭 0", x=0.01, ha="left", fontsize=13)
fig.text(0.01, 0.01, "자료: #166 검색어 보고서 11/19~12/3. 순위는 순위가 있는 행을 노출로 가중한 평균노출순위. 0클릭 구간의 CTR 상한은 95% 단측(1-0.05^(1/노출)).\n11/28 대표사진 교체, 12/1 광고 노출용 제목 변경. 순차 관찰이며 무작위 비교가 아님.",
         fontsize=8, color="#555")
fig.tight_layout(rect=(0, 0.08, 1, 0.92))
fig.savefig(OUT / "fig_period_168.png")
plt.close(fig)

print(json.dumps({"media_total": {k: {m: (v["imp"], v["imp_share_pct"], v["clk"], v["clk_share_pct"], v["ctr_pct"], v["rank_w"], v["buy"], v["cost"]) for m, v in d.items()} for k, d in media_total.items()}, "vs_janmay": vs_janmay, "spec": spec, "buy_by_media": buy_by_media, "monthly_nv": {m: (v["imp"], v["clk"], v["ctr_pct"], v["rank_w"]) for m, v in monthly_nv.items()}}, ensure_ascii=False, default=list))
print(json.dumps({"check": result["check_totals"], "unclassified": result["unclassified_share"],
                  "intent_total": {k: {it: (v[it]["imp"], v[it]["clk"], v[it]["imp_share_pct"]) for it in INTENT_ORDER} for k, v in intent_total.items()},
                  "groups": {k: {kk: (vv["imp"], vv["clk"], vv["ctr_pct"], vv["rank_w"], vv["buy"]) for kk, vv in v.items() if "|" in kk} for k, v in intent_total.items()},
                  "period": [(p["media"], p["period"], p["imp"], p["clk"], p["rank_w"], p["청송사과즙_imp"], p["청송사과즙_clk"], p["청송사과즙_rank_w"], p["name_origin_share_pct"], p["generic_imp"], p["other_share_pct"], p.get("expected_clk_at_1119_23_ctr_by_group"), p.get("p_le_observed_if_expected"), p["upper95_ctr_if_zero"]) for p in period_rows],
                  "base": base, "reconcile": reconcile, "buyers": buyers,
                  "exact": {q: {l: (v[l]["all"] if isinstance(v[l]["all"], str) else (v[l]["all"]["imp"], v[l]["all"]["clk"], v[l]["all"]["rank_w"]),
                                    v[l]["naver_mobile"] if isinstance(v[l]["naver_mobile"], str) else (v[l]["naver_mobile"]["imp"], v[l]["naver_mobile"]["clk"], v[l]["naver_mobile"]["rank_w"]),
                                    v[l]["by_media"]) for l in ("recent", "past")} for q, v in exact.items()}},
                 ensure_ascii=False, indent=0, default=list))
