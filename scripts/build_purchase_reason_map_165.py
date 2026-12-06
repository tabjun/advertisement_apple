"""#165 구매 이유 지도: 검색 의도 -> 카드 비교 조건 -> 클릭 후 확인 -> 구매 동기.

보유 자료만 사용한다. 네이버 화면 직접 조회 없음, 설정 변경 없음.
입력
  result/juice_keyword_cells_2026-10-28.json, result/juice_keyword_expanded_2026-10-27.json (키워드도구 월간 검색수)
  result/ads_search_term_clicks_2025-11-01_2026-01-31.csv (과거 클릭 검색어)
  result/juice_analysis_2026-11-16/monthly_observed.csv (월별 귀속 전환)
  result/juice_competitors_2026-10-27.json (120ml 50포 경쟁 8개)
출력
  result/juice_purchase_reason_165/purchase_reason_map.json, intent_demand.csv,
  fig_intent_demand.png, fig_card_compare.png
"""
import csv
import json
import math
import re
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "result"
OUT = RES / "juice_purchase_reason_165"
OUT.mkdir(exist_ok=True)
plt.rcParams["font.family"] = "Malgun Gothic"
plt.rcParams["axes.unicode_minus"] = False


def num(s):
    s = str(s).replace(",", "").strip()
    if s.startswith("<"):
        return 5, True  # '< 10' 구간은 5로 두고 표시
    try:
        return float(s), False
    except ValueError:
        return 0.0, False


# ---------- 1. 검색 의도별 월간 수요 ----------
kw = {}
for f in ["juice_keyword_cells_2026-10-28.json", "juice_keyword_expanded_2026-10-27.json"]:
    for b in json.load(open(RES / f, encoding="utf-8"))["batches"]:
        for r in b["rows"]:
            name = r[1].upper() if r[1].isascii() else r[1]
            if name in kw:
                continue
            pc, f1 = num(r[2])
            mo, f2 = num(r[3])
            kw[name] = {"pc": pc, "mobile": mo, "lt10": f1 or f2}

# 의도 묶음. narrow=사과즙·사과주스를 직접 말하는 검색어만. broad=사과즙 외 상품이 섞이는 넓은 검색어.
INTENTS = [
    ("이름·산지를 아는 검색", "산지 신뢰, 아는 제품 재구매",
     ["청송사과즙", "청송얼음골사과즙", "얼음골사과즙", "청송꿀사과즙"], []),
    ("다른 산지 사과즙", "산지 비교",
     [k for k in kw if re.fullmatch(r"(문경|영주|안동|봉화|무주|장수)사과즙", k)], []),
    ("일반 탐색·비교", "가격·구성 비교, 무엇을 살지 탐색",
     ["사과즙", "사과주스", "사과쥬스", "애플주스", "사과즙추천", "사과즙가격", "사과착즙", "사과착즙주스",
      "착즙사과", "사과과즙"], []),
    ("구성·양", "포수·용량 대비 가격",
     ["사과즙50포", "사과즙100포", "사과즙30포", "사과즙120ML"], []),
    ("원료·제조 확인", "무엇이 들었나, 어떻게 만들었나",
     ["100%사과즙", "사과즙100%", "사과주스100%", "100%사과주스", "NFC사과즙", "무설탕사과즙",
      "노슈가사과즙", "무농약사과즙", "유기농사과즙", "유기농사과쥬스", "착즙사과즙", "생사과즙",
      "사과생즙", "명품사과즙"], []),
    ("아이·가족", "아이에게 먹여도 되나",
     ["어린이사과주스", "아기사과주스", "아기사과즙", "유아사과즙"],
     ["어린이음료", "어린이음료추천", "키즈음료", "아이음료", "유아음료", "아기음료수"]),
    ("선물", "받는 사람이 만족할까",
     ["사과즙선물"], ["사과선물세트", "즙선물", "음료선물세트"]),
    ("효능·건강 정보", "몸에 좋은가(정보 탐색)",
     ["사과즙효능"], []),
    ("다른 브랜드 지명", "이미 정한 브랜드",
     ["아임사과즙", "산지애사과즙", "산지애사과하나", "다농이네", "나는사과에오", "아내의사과즙",
      "시골농부사과즙", "자연을담은사과즙", "올댓애플", "가바사과즙"], []),
]

intent_rows = []
for name, motive, narrow, broad in INTENTS:
    def agg(keys):
        ks = [k for k in keys if k in kw]
        mo = sum(kw[k]["mobile"] for k in ks)
        pc = sum(kw[k]["pc"] for k in ks)
        return ks, mo, pc
    nk, nmo, npc = agg(narrow)
    bk, bmo, bpc = agg(broad)
    top = sorted(nk, key=lambda k: -(kw[k]["mobile"] + kw[k]["pc"]))[:4]
    intent_rows.append({
        "intent": name, "motive": motive,
        "narrow_keywords": len(nk), "narrow_mobile": nmo, "narrow_pc": npc,
        "narrow_total": nmo + npc,
        "broad_keywords": len(bk), "broad_total": bmo + bpc,
        "top_keywords": [f"{k} {int(kw[k]['pc']+kw[k]['mobile']):,}" + ("*" if kw[k]["lt10"] else "") for k in top],
        "missing": [k for k in narrow + broad if k not in kw],
    })

narrow_sum = sum(r["narrow_total"] for r in intent_rows)
for r in intent_rows:
    r["narrow_share_pct"] = round(100 * r["narrow_total"] / narrow_sum, 1)

with open(OUT / "intent_demand.csv", "w", encoding="utf-8-sig", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["intent", "motive", "narrow_keywords", "narrow_pc", "narrow_mobile", "narrow_total",
                "narrow_share_pct", "broad_keywords", "broad_total", "top_keywords"])
    for r in intent_rows:
        w.writerow([r["intent"], r["motive"], r["narrow_keywords"], int(r["narrow_pc"]), int(r["narrow_mobile"]),
                    int(r["narrow_total"]), r["narrow_share_pct"], r["broad_keywords"], int(r["broad_total"]),
                    " / ".join(r["top_keywords"])])

# ---------- 2. 과거 클릭이 나온 검색어의 의도 (2025-11-01~2026-01-31) ----------
clicks = list(csv.DictReader(open(RES / "ads_search_term_clicks_2025-11-01_2026-01-31.csv", encoding="utf-8-sig")))
total_imp = sum(float(r["노출"]) for r in clicks)
total_clk = sum(float(r["클릭"]) for r in clicks)
assert total_clk == 104, total_clk


def click_intent(q):
    if re.search(r"삼형제|형제|농원|농장", q):
        return "농원 이름 검색"
    if re.search(r"얼음골", q) and not re.search(r"밀양", q):
        return "제품 이름(얼음골) 검색"
    if re.search(r"밀양|청도|문경|영주|안동", q):
        return "다른 산지·다른 농가"
    if re.search(r"청송", q):
        return "산지(청송) 검색"
    return "기타"


ci = {}
for r in clicks:
    k = click_intent(r["검색어"])
    d = ci.setdefault(k, {"queries": 0, "impressions": 0.0, "clicks": 0.0, "conversions": 0.0})
    d["queries"] += 1
    d["impressions"] += float(r["노출"])
    d["clicks"] += float(r["클릭"])
    d["conversions"] += float(r["전체전환"])
for k, d in ci.items():
    d["ctr_pct"] = round(100 * d["clicks"] / d["impressions"], 2) if d["impressions"] else None
    d["click_share_pct"] = round(100 * d["clicks"] / total_clk, 1)

# 형제농원 3,896회 노출·1클릭은 다른 농가 이름과 겹치는 오매칭 성격이라 따로 표시
brothers = next(r for r in clicks if r["검색어"] == "형제농원")
known = [r for r in clicks if click_intent(r["검색어"]) in ("농원 이름 검색", "제품 이름(얼음골) 검색")
         and r["검색어"] != "형제농원"]
known_imp = sum(float(r["노출"]) for r in known)
known_clk = sum(float(r["클릭"]) for r in known)
cs = next(r for r in clicks if r["검색어"] == "청송사과즙")
generic_clicked = [r["검색어"] for r in clicks if not re.search(r"청송|얼음골|형제|농원|농장|밀양|청도|문경|영주|안동", r["검색어"])]

# ---------- 3. 월별 귀속 전환(시기) ----------
mon = list(csv.DictReader(open(RES / "juice_analysis_2026-11-16/monthly_observed.csv", encoding="utf-8-sig")))
def period(rows, months):
    rs = [r for r in rows if r["month"] in months]
    return {"months": months, "clicks": sum(float(r["clicks"]) for r in rs),
            "events": sum(float(r["events"]) for r in rs),
            "value": sum(float(r["attributed_value_krw"]) for r in rs)}
p_winter = period(mon, ["2025-11", "2025-12"])
p_spring = period(mon, ["2026-01", "2026-02", "2026-03", "2026-04", "2026-05"])
p_fall = period(mon, ["2026-09", "2026-10"])


def fisher_one_sided_zero(n0, k1, n1):
    """첫 그룹 0/n0, 둘째 그룹 k1/n1일 때, 같은 비율이면 첫 그룹이 0건일 초기하 확률."""
    K = k1
    N = n0 + n1
    return math.comb(N - K, n0) / math.comb(N, n0)


timing = {
    "winter_2025": p_winter, "spring_2026": p_spring, "fall_2026": p_fall,
    "spring_events_per_click_pct": round(100 * p_spring["events"] / p_spring["clicks"], 2),
    "p_zero_winter_if_same_rate": round(fisher_one_sided_zero(int(p_winter["clicks"]), int(p_spring["events"]), int(p_spring["clicks"])), 3),
    "p_zero_fall_if_same_rate": round(fisher_one_sided_zero(int(p_fall["clicks"]), int(p_spring["events"]), int(p_spring["clicks"])), 3),
    "note": "귀속 전환은 15일 귀속 이벤트이며 순주문 아님. 2026-01-12 카드 표시가 39,900원인 날 귀속 결제액 28,900원: 할인·다른 옵션·다른 상품 귀속 가능, 미확인.",
}

# ---------- 4. 카드에서 비교되는 조건 ----------
comp = json.load(open(RES / "juice_competitors_2026-10-27.json", encoding="utf-8"))["products"]
SIGNALS = {
    "100포 등 큰 구성": r"100포",
    "원료·제조 표시(100%·NFC·착즙·무설탕·무색소·99.9%)": r"100%|NFC|착즙|무설탕|무색소|무방부제|99\.9",
    "인증(HACCP)": r"HACCP",
    "용도(선물·어린이)": r"선물|어린이",
    "시즌(햇·연도)": r"햇|20\d\d",
    "용량 120ml": r"120ml",
}
sig = {k: sum(1 for p in comp if re.search(v, p["title"])) for k, v in SIGNALS.items()}
prices = sorted(p["price"] for p in comp)
reviews = sorted(p["reviews"] for p in comp)
med = lambda xs: (xs[len(xs)//2 - 1] + xs[len(xs)//2]) / 2 if len(xs) % 2 == 0 else xs[len(xs)//2]
card = {
    "competitor_n": len(comp),
    "price_median": med(prices), "price_per_pouch_median": med(prices) / 50,
    "review_median": med(reviews), "review_ge100": sum(1 for x in reviews if x >= 100),
    "ours_now": {"price": 39900, "per_pouch": 798, "reviews": 1},
    "ours_planned": {"price": 29900, "per_pouch": 598, "note": "판매자 결정 #93, 미적용"},
    "title_signals_in_competitors": sig,
    "our_ad_title": "청송 얼음골 사과즙 50포",
    "our_store_name_S0": "청송 얼음골 사과주스 사과즙 생과 착즙 무첨가 삼형제농원",
}
card["ours_premium_pct"] = round(100 * (39900 / card["price_median"] - 1), 1)

# ---------- 저장 ----------
result = {
    "request": 165,
    "intent_demand": intent_rows,
    "intent_demand_note": "키워드도구 월간 통합검색수(PC+모바일), 파워링크 기준·쇼핑 노출 아님. '< 10'은 5로 합산(*표시). broad는 사과즙 외 상품(생과 선물세트·다른 음료)이 섞인 검색어라 따로 둠.",
    "past_click_intent": {"period": "2025-11-01~2026-01-31", "total_impressions": total_imp, "total_clicks": total_clk,
                           "by_intent": ci,
                           "known_name_excl_형제농원": {"impressions": known_imp, "clicks": known_clk,
                                                     "ctr_pct": round(100 * known_clk / known_imp, 2)},
                           "청송사과즙": {"impressions": float(cs["노출"]), "clicks": float(cs["클릭"]),
                                     "ctr_pct": round(100 * float(cs["클릭"]) / float(cs["노출"]), 2)},
                           "형제농원": {"impressions": float(brothers["노출"]), "clicks": float(brothers["클릭"])},
                           "generic_clicked_queries": generic_clicked,
                           "note": "클릭이 1회 이상인 검색어 23개만 들어 있는 내보내기. 클릭 0 검색어는 이 파일에 없음."},
    "timing": timing,
    "card_compare": card,
}
json.dump(result, open(OUT / "purchase_reason_map.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

# ---------- 그림 1: 의도별 월간 수요 ----------
rows = sorted(intent_rows, key=lambda r: r["narrow_total"])
fig, ax = plt.subplots(figsize=(9, 5.2), dpi=150)
fig.patch.set_facecolor("white")
y = range(len(rows))
ax.barh(y, [r["narrow_total"] for r in rows], color="#3b6ea5", label="사과즙을 직접 말하는 검색어")
ax.barh(y, [r["broad_total"] for r in rows], left=[r["narrow_total"] for r in rows], color="#c9d6e6",
        label="넓은 검색어(생과·다른 음료 섞임)")
ax.set_yticks(list(y), [r["intent"] for r in rows])
for i, r in enumerate(rows):
    tot = r["narrow_total"] + r["broad_total"]
    ax.text(tot + 120, i, f"{int(r['narrow_total']):,}" + (f" (+{int(r['broad_total']):,})" if r["broad_total"] else ""),
            va="center", fontsize=9)
ax.set_xlabel("월간 검색수 (PC+모바일, 회)")
ax.set_xlim(0, max(r["narrow_total"] + r["broad_total"] for r in rows) * 1.25)
ax.spines[["top", "right"]].set_visible(False)
ax.legend(loc="lower right", frameon=False, fontsize=9)
ax.set_title("검색 의도별 월간 검색수", loc="left", fontsize=13)
fig.text(0.01, 0.01, "자료: 네이버 검색광고 키워드도구(2026-10-27·28 조회). 파워링크 기준 통합검색수이며 쇼핑 노출수가 아님.\n'< 10' 검색어는 5회로 합산. 넓은 검색어는 사과즙 외 수요가 섞여 따로 표시.",
         fontsize=8, color="#555")
fig.tight_layout(rect=(0, 0.06, 1, 1))
fig.savefig(OUT / "fig_intent_demand.png")
plt.close(fig)

# ---------- 그림 2: 카드 비교 조건(포당 가격 x 리뷰 수) ----------
fig, ax = plt.subplots(figsize=(9, 5.2), dpi=150)
fig.patch.set_facecolor("white")
for p in comp:
    ax.scatter(p["price"] / 50, max(p["reviews"], 0.8), color="#8a8a8a", s=40, zorder=3)
    off = (-52, -12) if p["seller"] == "지웨이리빙" else (6, 3)
    ax.annotate(p["seller"], (p["price"] / 50, max(p["reviews"], 0.8)), textcoords="offset points",
                xytext=off, fontsize=8, color="#555")
ax.scatter(798, 1, color="#c0392b", s=80, zorder=4)
ax.annotate("우리 현재 39,900원 · 리뷰 1", (798, 1), textcoords="offset points", xytext=(-150, 10),
            fontsize=9, color="#c0392b")
ax.scatter(598, 1, facecolors="white", edgecolors="#c0392b", s=80, zorder=4)
ax.annotate("결정만 된 29,900원(미적용)", (598, 1), textcoords="offset points", xytext=(8, 8),
            fontsize=9, color="#c0392b")
ax.set_yscale("log")
ax.set_yticks([1, 10, 100, 1000], ["1", "10", "100", "1,000"])
ax.set_xlabel("한 포 가격 (원, 판매가÷50)")
ax.set_ylabel("누적 리뷰 수 (건, 로그 눈금)")
ax.set_xlim(540, 840)
ax.spines[["top", "right"]].set_visible(False)
ax.set_title("같은 120ml·50포 카드에서 비교되는 가격과 리뷰", loc="left", fontsize=13)
fig.text(0.01, 0.01, "자료: '청송사과즙 120ml 50포' 네이버 랭킹순 PC 관찰 8개(2026-10-27), 무료배송·조건부 쿠폰 제외. 리뷰 0건은 0.8에 표시.\n편의 표본이며 시장 전체가 아님. 리뷰는 누적 수로 현재 판매량이 아님.",
         fontsize=8, color="#555")
fig.tight_layout(rect=(0, 0.06, 1, 1))
fig.savefig(OUT / "fig_card_compare.png")
plt.close(fig)

print(json.dumps({"intent": [(r["intent"], int(r["narrow_total"]), r["narrow_share_pct"], int(r["broad_total"]), r["top_keywords"], r["missing"]) for r in intent_rows],
                  "click_intent": ci, "known": result["past_click_intent"]["known_name_excl_형제농원"],
                  "청송사과즙": result["past_click_intent"]["청송사과즙"], "timing": timing, "card": card}, ensure_ascii=False, indent=1))
