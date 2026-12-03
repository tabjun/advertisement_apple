"""#163 Naver mobile: exposure size/position vs click, from the #160/#161 daily exports.

Inputs: result/juice_search_card_154/daily_media_1124_1203.csv (149 rows),
        result/juice_search_card_154/query_by_media_1124_1203.csv (62 rows, exact query 청송사과즙 only)
Output: result/juice_search_card_154/naver_exposure_163.json, fig_naver_exposure_163.png
No ad/store settings are touched.
"""
import csv, json, math, sys
from collections import defaultdict
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; R = ROOT / 'result' / 'juice_search_card_154'
sys.path.insert(0, str(ROOT / '.venv-report'))

D = list(csv.DictReader(open(R / 'daily_media_1124_1203.csv', encoding='utf-8-sig')))
Q = list(csv.DictReader(open(R / 'query_by_media_1124_1203.csv', encoding='utf-8-sig')))
fl = lambda r, k: float(r[k] or 0)
assert len(D) == 149 and len(Q) == 62
assert sum(fl(r, 'impressions') for r in D) == 2456 and sum(fl(r, 'clicks') for r in D) == 11
assert {r['search_term'] for r in Q} == {'청송사과즙'}

def agg(rows, key):
    out = defaultdict(lambda: [0.0, 0.0, 0.0])
    for r in rows:
        i = fl(r, 'impressions'); a = out[key(r)]; a[0] += i; a[1] += fl(r, 'clicks'); a[2] += i * fl(r, 'avg_impression_rank')
    return {k: dict(impressions=int(v[0]), clicks=int(v[1]), ctr_pct=round(v[1] / v[0] * 100, 2) if v[0] else None,
                    rank_w=round(v[2] / v[0], 2) if v[0] else None) for k, v in out.items()}

mob_search = [r for r in D if r['device'] == '모바일' and r['placement_type'] == '검색']
media_all = agg(mob_search, lambda r: r['media_name'])
media_q = agg([r for r in Q if r['device'] == '모바일'], lambda r: r['media_name'])
naver = lambda n: n.startswith('네이버')
def sumset(d, pred):
    imp = sum(v['impressions'] for k, v in d.items() if pred(k)); clk = sum(v['clicks'] for k, v in d.items() if pred(k))
    rk = sum(v['impressions'] * (v['rank_w'] or 0) for k, v in d.items() if pred(k))
    return dict(impressions=imp, clicks=clk, ctr_pct=round(clk / imp * 100, 2) if imp else None, rank_w=round(rk / imp, 2) if imp else None)

INT = '네이버 통합검색 - 모바일'; CARROT = '당근마켓-모바일'
split = {}
for name, pred in [('naver_integrated_m', lambda k: k == INT), ('naver_self_mobile_search', naver), ('carrot_m', lambda k: k == CARROT)]:
    a = sumset(media_all, pred); q = sumset(media_q, pred)
    rest_imp = a['impressions'] - q['impressions']; rest_clk = a['clicks'] - q['clicks']
    rest_rank = round((a['impressions'] * a['rank_w'] - q['impressions'] * q['rank_w']) / rest_imp, 2) if rest_imp else None
    split[name] = dict(all_queries=a, query_청송사과즙=q, other_queries=dict(impressions=rest_imp, clicks=rest_clk,
                       ctr_pct=round(rest_clk / rest_imp * 100, 2) if rest_imp else None, rank_w=rest_rank),
                       share_청송사과즙_pct=round(q['impressions'] / a['impressions'] * 100, 1) if a['impressions'] else None)

# daily, Naver integrated: all queries vs 청송사과즙
days = sorted({r['date'] for r in D})
dall = agg([r for r in mob_search if r['media_name'] == INT], lambda r: r['date'])
dq = agg([r for r in Q if r['media_name'] == INT], lambda r: r['date'])
daily = [dict(date=d, all=dall.get(d), q=dq.get(d)) for d in days]

def upper95_zero(n):   # exact one-sided 95% upper bound for p when 0 successes in n
    return round((1 - 0.05 ** (1 / n)) * 100, 1)
def p_zero(n, p): return round((1 - p) ** n, 3)
def wilson(k, n, z=1.96):
    p = k / n; d = 1 + z * z / n; c = (p + z * z / 2 / n) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / 4 / n / n) / d
    return [round(max(0, c - h) * 100, 2), round((c + h) * 100, 2)]
sample = dict(
    q_integrated_35=dict(upper95_ctr_pct=upper95_zero(35), p_zero_if_ctr_1pct=p_zero(35, .01), p_zero_if_ctr_3pct=p_zero(35, .03),
                         p_zero_if_ctr_4_08pct=p_zero(35, .0408)),
    q_naver_self_131=dict(upper95_ctr_pct=upper95_zero(131), p_zero_if_ctr_2_86pct=p_zero(131, .0286)),
    integrated_all_282_1=dict(wilson95_pct=wilson(1, 282)),
    naver_self_all=dict(impressions=split['naver_self_mobile_search']['all_queries']['impressions'], clicks=split['naver_self_mobile_search']['all_queries']['clicks']),
    note='0클릭 35회는 CTR 8%대까지도 배제하지 못해 카드 성능 판단에 쓸 수 없다.')

# demand reference (keyword tool, 2026-10 lookup) vs ad impressions
kw = json.load(open(ROOT / 'result/juice_keyword_cells_2026-10-28.json', encoding='utf-8-sig'))
tool = {}
for b in kw['batches']:
    for r in b['rows']: tool.setdefault(r[1], (r[2], r[3]))
mobile_month = int(tool['청송사과즙'][1].replace(',', ''))
demand = dict(keyword_tool_청송사과즙_mobile_month=mobile_month, approx_10day_mobile=round(mobile_month * 10 / 30),
              integrated_q_impressions_10day=split['naver_integrated_m']['query_청송사과즙']['impressions'],
              approx_share_of_mobile_searches_pct=round(split['naver_integrated_m']['query_청송사과즙']['impressions'] / (mobile_month * 10 / 30) * 100),
              caveat='키워드도구 값은 10월 조회·월간 통합검색 기준, 광고 노출은 11/24~12/3. 같은 검색에서 광고가 여러 번 표시될 수 있어 비율은 규모 감각용')

prev = dict(source='#161 재조회 기록(별도 기간 조회, 원자료 CSV 없음)', naver_self_11_19_23=[210, 6], naver_integrated_11_19_23=[98, 4],
            weekly_integrated_rank_11_19_25=6.59, weekly_integrated_rank_11_26_12_2=5.55)

result = dict(request=163, period='2026-11-24~2026-12-03', mobile_search_by_media=media_all, mobile_청송사과즙_by_media=media_q,
              split=split, daily_naver_integrated=daily, sample=sample, demand_reference=demand, previous_records=prev,
              query_history_gap='11/19~23 검색어×매체 원자료 없음 → 당시 6클릭이 어떤 검색어·순위였는지 미확인')
(R / 'naver_exposure_163.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams.update({'font.family': 'Malgun Gothic', 'axes.unicode_minus': False, 'font.size': 11, 'axes.spines.top': False, 'axes.spines.right': False})
fig, axes = plt.subplots(1, 2, figsize=(12, 4.9)); fig.subplots_adjust(left=.07, right=.98, top=.78, bottom=.22, wspace=.35)
ax = axes[0]
labels = ['당근 모바일', '네이버 통합검색\n모바일', '네이버 자체\n모바일 합계']
keys = ['carrot_m', 'naver_integrated_m', 'naver_self_mobile_search']
q = [split[k]['query_청송사과즙']['impressions'] for k in keys]; o = [split[k]['other_queries']['impressions'] for k in keys]
ax.bar(labels, q, color='#286491', label='청송사과즙'); ax.bar(labels, o, bottom=q, color='#b4bdc5', label='다른 검색어')
for i, k in enumerate(keys):
    s = split[k]
    ax.text(i, q[i] + o[i] + 25, f"청송사과즙 {s['query_청송사과즙']['impressions']}회·{s['query_청송사과즙']['clicks']}클릭 · {s['query_청송사과즙']['rank_w']}위\n다른 검색어 {s['other_queries']['impressions']}회·{s['other_queries']['clicks']}클릭 · {s['other_queries']['rank_w']}위", ha='center', fontsize=9)
ax.set_ylim(0, 2050); ax.set_ylabel('노출 (11/24~12/3)'); ax.legend(frameon=False, loc='upper right'); ax.set_title('어디서, 어떤 검색어로 보였나', loc='left', fontsize=12)
ax = axes[1]
xs = [d['date'][5:] for d in daily]
ax.plot(xs, [d['all']['rank_w'] if d['all'] else None for d in daily], marker='o', color='#b4bdc5', label='통합검색 모바일 전체 검색어')
ax.plot(xs, [d['q']['rank_w'] if d['q'] else None for d in daily], marker='o', color='#286491', label='그중 청송사과즙')
ax.invert_yaxis(); ax.set_ylabel('노출 가중 평균순위 (위가 상단)'); ax.tick_params(axis='x', rotation=45, labelsize=9)
ax.legend(frameon=False, loc='lower left', fontsize=9); ax.set_title('네이버 통합검색 모바일 일별 순위', loc='left', fontsize=12)
fig.suptitle('청송사과즙은 당근에서 3위대로 많이 보였고, 네이버에서는 적게·10위 안팎으로 보였습니다', x=.03, ha='left', fontsize=14, fontweight='bold')
fig.text(.03, .07, '출처: #160·#161 네이버애즈 매체 보고서 149행·검색어 보고서(청송사과즙) 62행, 2026-11-24~12-03. 11/25 청송사과즙 통합검색 행 없음.', fontsize=9.5)
fig.text(.03, .025, '다른 검색어 값 = 매체 전체 - 청송사과즙. 어떤 검색어인지는 전체 검색어×매체 보고서가 있어야 확인 가능.', fontsize=9.5)
fig.savefig(R / 'fig_naver_exposure_163.png', dpi=150); plt.close(fig)
print(json.dumps(dict(split=split, sample=sample, demand=demand), ensure_ascii=False, indent=1))
