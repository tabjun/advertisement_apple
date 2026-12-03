"""#154 search-card entry analysis.

Inputs
- result/juice_analysis_2026-11-16/latest_media_daily.csv, latest_queries_daily.csv (raw, 11/9~15)
- Weekly aggregates read off the Naver Ads screens and recorded in history.md #147~#152
  (no raw export exists locally for 11/14~12/2). They are typed in below with their source request.
Outputs
- result/juice_search_card_154/analysis.json
- result/juice_search_card_154/fig_mix_vs_rate.png
No ad or store settings are touched.
"""
import csv, json, math, os, sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'result' / 'juice_search_card_154'
OUT.mkdir(exist_ok=True)
sys.path.insert(0, str(ROOT / '.venv-report'))

# ---------- 1. raw 11/9~15 recheck ----------
media = list(csv.DictReader(open(ROOT / 'result/juice_analysis_2026-11-16/latest_media_daily.csv', encoding='utf-8-sig')))
f = lambda r, k: float(r[k] or 0)
raw = defaultdict(lambda: [0.0, 0.0]); raw_day = defaultdict(float)
for r in media:
    raw[(r['channel'], r['device'])][0] += f(r, 'impressions'); raw[(r['channel'], r['device'])][1] += f(r, 'clicks')
    raw_day[r['date']] += f(r, 'impressions')
raw_total = [sum(v[0] for v in raw.values()), sum(v[1] for v in raw.values())]
raw_search = [sum(v[0] for k, v in raw.items() if k[0] == '검색'), sum(v[1] for k, v in raw.items() if k[0] == '검색')]
assert raw_total == [489.0, 0.0] and raw_search == [417.0, 0.0]
queries = list(csv.DictReader(open(ROOT / 'result/juice_analysis_2026-11-16/latest_queries_daily.csv', encoding='utf-8-sig')))
qagg = defaultdict(float)
for r in queries: qagg[r['query']] += float(r['impressions'] or 0)
assert sum(qagg.values()) == 417.0

# ---------- 2. weekly media table (history #151/#152, Naver Ads media report) ----------
# (impressions, clicks): prev 11/19~25, recent 11/26~12/2
M = {
    'naver_integrated_m': ((120, 4), (218, 1)),     # 네이버 모바일 통합검색
    'naver_shop_plus_m':  ((109, 0), (141, 0)),     # 네이버 쇼핑·플러스스토어 모바일 합
    'carrot_m':           ((707, 3), (1130, 5)),    # 당근마켓 모바일
}
naver_self_m = ((282, 6), (401, 1)); mobile_search = ((1022, 9), (1557, 7)); search = ((1080, 9), (1614, 7)); total = ((1122, 9), (1747, 9))
M['naver_other_m'] = ((282 - 120 - 109, 6 - 4 - 0), (401 - 218 - 141, 1 - 1 - 0))      # 네이버 자체 모바일 중 나머지(추천 등)
M['external_other_m'] = ((1022 - 282 - 707, 9 - 6 - 3), (1557 - 401 - 1130, 7 - 1 - 5))
M['pc_search'] = ((1080 - 1022, 0), (1614 - 1557, 0))
assert sum(v[0][0] for v in M.values()) == 1080 and sum(v[1][0] for v in M.values()) == 1614
assert sum(v[0][1] for v in M.values()) == 9 and sum(v[1][1] for v in M.values()) == 7
labels = {'naver_integrated_m': '네이버 모바일 통합검색', 'naver_shop_plus_m': '네이버 쇼핑·플러스 모바일', 'naver_other_m': '네이버 모바일 기타',
          'carrot_m': '당근마켓 모바일', 'external_other_m': '기타 외부 모바일', 'pc_search': 'PC 검색'}
mix = []
for k, ((pi, pc), (ri, rc)) in M.items():
    prev_ctr = pc / pi if pi else 0.0
    exp = prev_ctr * ri
    mix.append(dict(key=k, label=labels[k], prev_imp=pi, prev_clk=pc, prev_ctr_pct=round(prev_ctr * 100, 2),
                    recent_imp=ri, recent_clk=rc, recent_ctr_pct=round(rc / ri * 100, 2) if ri else None,
                    prev_share_pct=round(pi / 1080 * 100, 1), recent_share_pct=round(ri / 1614 * 100, 1),
                    expected_clicks_at_prev_ctr=round(exp, 2), gap=round(rc - exp, 2)))
exp_total = sum(m['expected_clicks_at_prev_ctr'] for m in mix)
# Kitagawa-style split of the CTR change into mix and within-media rate
prev_ctr_all = 9 / 1080; rec_ctr_all = 7 / 1614; mix_only_ctr = exp_total / 1614
decomp = dict(prev_ctr_pct=round(prev_ctr_all * 100, 3), recent_ctr_pct=round(rec_ctr_all * 100, 3),
              ctr_if_only_mix_changed_pct=round(mix_only_ctr * 100, 3),
              mix_effect_pp=round((mix_only_ctr - prev_ctr_all) * 100, 3),
              within_media_effect_pp=round((rec_ctr_all - mix_only_ctr) * 100, 3),
              expected_search_clicks=round(exp_total, 2), actual_search_clicks=7)

def poisson_cdf(k, lam):
    return sum(math.exp(-lam) * lam ** i / math.factorial(i) for i in range(k + 1))
def fisher_two_sided(a, n1, c, n2):
    # a clicks of n1 vs c clicks of n2
    from math import comb
    K = a + c; N = n1 + n2
    p = lambda x: comb(n1, x) * comb(n2, K - x) / comb(N, K)
    p0 = p(a)
    return sum(p(x) for x in range(max(0, K - n2), min(K, n1) + 1) if p(x) <= p0 + 1e-12)
integ = M['naver_integrated_m']
tests = dict(
    integrated_poisson_P_le_1_if_prev_ctr=round(poisson_cdf(1, 4 / 120 * 218), 4),
    integrated_fisher_two_sided=round(fisher_two_sided(4, 120, 1, 218), 3),
    naver_self_fisher_two_sided=round(fisher_two_sided(6, 282, 1, 401), 3),
    carrot_fisher_two_sided=round(fisher_two_sided(3, 707, 5, 1130), 3),
    note='이전 주 CTR 자체가 클릭 4~6건에서 나온 값이라 기준도 불확실. Fisher 검정은 두 주를 같은 무게로 비교한 참고치.')

# ---------- 3. phase bounds from overlapping total-ad windows (history #147/#150, 11/28 기록) ----------
# total ad (all media), (imp, clk). F,E,C,A,B,D are overlapping 7-day windows on the same single ad.
F = (484, 1)    # 11/14~20  (11/28 광고주센터 기록)
E = (689, 7)    # 11/17~23  (#147)
C = (1122, 9)   # 11/19~25  (#150)
A = (1868, 14)  # 11/21~27  (11/28 광고주센터 기록) ※ #149의 '11/24~30 검색 1,868회'와 숫자가 같아 확인 필요
B = (1966, 9)   # 11/24~30  (#147)
D = (1747, 9)   # 11/26~12/2 (#150)
search_dec1_2 = (125 + 172, 1 + 0)   # #150
i1415 = raw_day['2026-11-14'] + raw_day['2026-11-15']   # 160, raw
# unknowns: a=clk(17,18), b=clk(19,20); a',b' impressions of the same days
phase = []
for a in range(0, 2):
    for b in range(0, 2 - a):
        phase.append(dict(a=a, b=b, clk_11_26_27=A[1] - (E[1] - a - b) - (2 + a), clk_11_28_30=B[1] - (2 + a) - (A[1] - (E[1] - a - b) - (2 + a)),
                          clk_12_1_2=D[1] - (A[1] - (E[1] - a - b) - (2 + a)) - (B[1] - (2 + a) - (A[1] - (E[1] - a - b) - (2 + a)))))
# impressions: i(26,27)=746+b', i(28..30)=787-a'-b', i(12/1..2)=214+a'; constraints a'>=83 (search 12/1~2 297 <= total), a'+b' <= 484 - i(14,15) - i(16)
ab_max = F[0] - i1415   # minus i(16) unknown -> upper bound
imp_bounds = dict(i_11_26_27=[746, 746 + ab_max], i_11_28_30=[max(0, 787 - ab_max), 787 - 83], i_12_1_2=[214 + 83, 214 + ab_max],
                  a_prime_min=83, a_plus_b_prime_max=ab_max)
def rng(cl, im):
    lo = min(cl) / im[1] * 100; hi = max(cl) / im[0] * 100 if im[0] else None
    return [round(lo, 2), round(hi, 2) if hi else None]
phase_summary = dict(
    clicks_11_26_27=sorted({p['clk_11_26_27'] for p in phase}), clicks_11_28_30=sorted({p['clk_11_28_30'] for p in phase}),
    clicks_12_1_2=sorted({p['clk_12_1_2'] for p in phase}), impression_bounds=imp_bounds,
    ctr_range_pct=dict(old_photo_11_26_27=rng([p['clk_11_26_27'] for p in phase], imp_bounds['i_11_26_27']),
                       new_photo_11_28_30=rng([p['clk_11_28_30'] for p in phase], imp_bounds['i_11_28_30']),
                       new_photo_title_12_1_2=rng([p['clk_12_1_2'] for p in phase], imp_bounds['i_12_1_2'])),
    reference_prev_weeks=dict(w_11_19_25=round(9 / 1122 * 100, 2), w_11_21_27=round(14 / 1868 * 100, 2)),
    caveat='화면 기록의 7일 합계를 겹쳐 푼 범위이며 전 매체 합계다. A(11/21~27 1,868회)가 #149의 다른 기간 값과 같은 숫자라 원 화면 재확인 전에는 가설로만 쓴다.')

result = dict(request=154, generated='2026-12-03',
              raw_11_9_15=dict(total=raw_total, search=raw_search, by_channel_device={f'{k[0]}|{k[1]}': v for k, v in raw.items()},
                               top_queries=sorted(qagg.items(), key=lambda x: -x[1])[:8]),
              weekly_media=mix, decomposition=decomp, tests=tests, phase_from_overlaps=phase_summary,
              change_log=[dict(date='2026-11-28', change='스토어 대표사진: 여러 포 겹친 컷 → 흰 배경 실물 한 포 (광고 전용 이미지 칸 비어 있어 광고도 같은 사진)', source='#144/#147'),
                          dict(date='2026-12-01', change='광고 노출용 상품명: 청송사과즙 얼음골 사과하나 120ml 50포 → 청송 얼음골 사과즙 50포', source='#149'),
                          dict(date='unchanged', change='가격 39,900원 무료배송, 입찰 100원, 확장문구', source='#147/#149')],
              sources=['history.md #147 #149 #150 #151 #152', 'result/juice_search_card_review_2026-11-28.md', 'result/juice_analysis_2026-11-16/*.csv'])
(OUT / 'analysis.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

# ---------- figure ----------
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams.update({'font.family': 'Malgun Gothic', 'axes.unicode_minus': False, 'font.size': 11, 'axes.spines.top': False, 'axes.spines.right': False})
order = ['naver_integrated_m', 'naver_other_m', 'naver_shop_plus_m', 'carrot_m', 'external_other_m', 'pc_search']
mm = {m['key']: m for m in mix}
fig, ax = plt.subplots(figsize=(10.5, 5.2)); fig.subplots_adjust(left=.25, right=.97, top=.80, bottom=.24)
ys = list(range(len(order)))[::-1]
for y, k in zip(ys, order):
    m = mm[k]
    ax.barh(y + .18, m['expected_clicks_at_prev_ctr'], height=.34, color='#b4bdc5', label='직전 주 CTR이 유지됐다면' if y == ys[0] else None)
    ax.barh(y - .18, m['recent_clk'], height=.34, color='#286491', label='실제 클릭' if y == ys[0] else None)
    ax.text(max(m['expected_clicks_at_prev_ctr'], m['recent_clk']) + .15, y, f"예상 {m['expected_clicks_at_prev_ctr']:.1f} / 실제 {m['recent_clk']}  (최근 노출 {m['recent_imp']:,})", va='center', fontsize=10)
ax.set_yticks(ys, [mm[k]['label'] for k in order]); ax.set_xlim(0, 11); ax.set_xlabel('클릭 수 (11/26~12/2)')
ax.legend(loc='upper left', bbox_to_anchor=(0, 1.2), ncol=2, frameon=False)
fig.suptitle('클릭이 줄어든 곳은 당근이 아니라 네이버 모바일 통합검색입니다', x=.03, ha='left', fontsize=15, fontweight='bold')
fig.text(.03, .10, f"검색 지면 전체: 직전 CTR 유지 시 {exp_total:.1f}클릭 예상 → 실제 7클릭. 지면 구성 변화만으로는 CTR {decomp['prev_ctr_pct']}% → {decomp['ctr_if_only_mix_changed_pct']}%.", fontsize=10)
fig.text(.03, .04, '출처: 네이버애즈 매체 보고서(#151·#152 기록). 직전 11/19~25, 최근 11/26~12/2. 클릭 4건 이하 지면은 우연 변동이 큼.', fontsize=10)
fig.savefig(OUT / 'fig_mix_vs_rate.png', dpi=150); plt.close(fig)
print(json.dumps(dict(decomp=decomp, tests=tests, phase=phase_summary), ensure_ascii=False, indent=1))
