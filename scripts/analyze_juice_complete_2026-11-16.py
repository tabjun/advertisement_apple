"""Recompute apple-juice evidence; preserve missingness and current-price provenance.

Run: py -3.12 -X utf8 scripts/analyze_juice_complete_2026-11-16.py
No external writes, credentials, buyer data, or fabricated daily visits.
"""
from pathlib import Path
from collections import defaultdict, Counter
from datetime import datetime, timedelta, date
from statistics import NormalDist, median
import csv
import hashlib
import json
import math
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / 'result'
OUT = R / 'juice_analysis_2026-11-16'
OUT.mkdir(exist_ok=True)
sys.path.insert(0, str(ROOT / '.venv-report'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

plt.rcParams.update({'font.family': 'Malgun Gothic', 'axes.unicode_minus': False,
                     'font.size': 11, 'axes.spines.top': False, 'axes.spines.right': False,
                     'figure.facecolor': 'white', 'axes.facecolor': 'white'})
BLUE, GRAY, ORANGE = '#235a85', '#9ba6b0', '#b76d16'
PRODUCT = '11659930652'
SOURCES = []

def load(name):
    p = R / name
    SOURCES.append(p)
    return json.loads(p.read_text(encoding='utf-8-sig'))

def csvload(name):
    p = R / name
    SOURCES.append(p)
    with p.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))

def n(x):
    return float(re.sub(r'[^0-9.\-]', '', str(x)) or 0)

FIELDS = ['impressions', 'clicks', 'cost_krw', 'events', 'attributed_value_krw']

def agg(rows):
    ans = {k: sum(x[k] for x in rows) for k in FIELDS}
    ans['ctr_pct'] = 100 * ans['clicks'] / ans['impressions'] if ans['impressions'] else None
    ans['cpc_krw'] = ans['cost_krw'] / ans['clicks'] if ans['clicks'] else None
    return ans

def wilson(k, total):
    if not total:
        return [None, None]
    z = NormalDist().inv_cdf(.975)
    p = k / total
    center = (p + z*z/(2*total))/(1+z*z/total)
    half = z * math.sqrt(p*(1-p)/total+z*z/(4*total*total))/(1+z*z/total)
    return [100*(center-half), 100*(center+half)]

def table(headers, rows):
    return '\n'.join(['| ' + ' | '.join(headers) + ' |', '| ' + ' | '.join(['---']*len(headers)) + ' |'] +
                     ['| ' + ' | '.join(map(str, row)) + ' |' for row in rows])

def num(x):
    return f'{x:,.0f}'

def pct(x):
    return '미확인' if x is None else f'{x:.2f}%'

def writecsv(name, rows):
    if not rows:
        return
    with (OUT / name).open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def figsave(fig, name):
    fig.savefig(OUT / name, dpi=155, bbox_inches='tight', facecolor='white')
    plt.close(fig)

# The current offer comes from the user's explicit instruction, not an old export label.
current_offer = dict(price_krw=29900, shipping_krw=0, source='user request #118, 2026-11-16',
                     live_ui_reverified=False, effective_start=None)
raw = load('ads_history_expanded_2026-10-20.json')
history = []
for row in raw['rows']:
    assert f'몰상품 ID: {PRODUCT}' in row[2]
    history.append(dict(date=datetime.strptime(row[4], '%Y.%m.%d.').date().isoformat(),
                        impressions=n(row[5]), clicks=n(row[6]), cost_krw=n(row[9]),
                        events=n(row[10]), attributed_value_krw=n(row[14])))
assert len(history) == 322 and len({x['date'] for x in history}) == 322
assert all(x['clicks'] <= x['impressions'] for x in history)
histtotal = agg(history)
assert [histtotal[k] for k in FIELDS] == [86025, 348, 26664, 10, 318300]
monthly = []
for month in sorted({x['date'][:7] for x in history}):
    part = [x for x in history if x['date'].startswith(month)]
    monthly.append(dict(month=month, observed_rows=len(part), first_date=min(x['date'] for x in part),
                        last_date=max(x['date'] for x in part), **agg(part)))
gaps = []
ordered = sorted(history, key=lambda x: x['date'])
for a, b in zip(ordered, ordered[1:]):
    days = (date.fromisoformat(b['date'])-date.fromisoformat(a['date'])).days-1
    if days:
        gaps.append(dict(after=a['date'], before=b['date'], missing_rows_days=days))

daily_raw = csvload('ads_daily_product_2025-11-01_2026-01-31.csv')
assert len(daily_raw) == 92
assert {x['store_product_id'] for x in daily_raw} == {PRODUCT}
csv_repairs = []
history_by_date = {x['date']: x for x in history}
for row in daily_raw:
    if None not in row:
        continue
    day = datetime.strptime(row['date'], '%Y.%m.%d.').date().isoformat()
    # Repair only the demonstrated malformed line, using separately captured JSON.
    assert day == '2025-12-27' and row['impressions'] == '1' and row['clicks'] == '015' and row[None] == ['0']
    actual = history_by_date[day]
    assert actual['impressions'] == 1015 and actual['clicks'] == 0
    csv_repairs.append(dict(date=day, issue='unquoted thousands separator shifted CSV fields',
                            csv_parsed_impressions=1,csv_parsed_clicks=15,
                            verified_impressions=1015,verified_clicks=0,
                            recovery_source='ads_history_expanded_2026-10-20.json',
                            raw_file_modified=False))
    for csvkey, key in [('impressions','impressions'),('clicks','clicks'),('ad_cost_won','cost_krw'),
                        ('total_conversions','events'),('total_conversion_revenue_won','attributed_value_krw')]:
        row[csvkey] = str(actual[key])
assert len(csv_repairs) == 1
daily = [dict(date=datetime.strptime(x['date'], '%Y.%m.%d.').date().isoformat(),
              impressions=n(x['impressions']), clicks=n(x['clicks']), cost_krw=n(x['ad_cost_won']),
              events=n(x['total_conversions']), attributed_value_krw=n(x['total_conversion_revenue_won'])) for x in daily_raw]
dates = sorted(x['date'] for x in daily)
assert len(set(dates)) == 92 and dates[0] == '2025-11-01' and dates[-1] == '2026-01-31'
assert all((date.fromisoformat(b)-date.fromisoformat(a)).days == 1 for a,b in zip(dates, dates[1:]))
season = agg(daily)
assert [season[k] for k in FIELDS] == [26783, 112, 8481, 1, 28900]
histmap = {x['date']: x for x in history}
assert all(histmap[x['date']] == x for x in daily)
monthly_raw = csvload('ads_product_monthly_2025-11-01_2026-01-31.csv')
seasonmonths = []
for monthrow in monthly_raw:
    month = monthrow['월']
    part = [x for x in daily if x['date'].startswith(month)]
    a = agg(part)
    assert [a[k] for k in FIELDS] == [n(monthrow[c]) for c in ['노출','클릭','광고비(원)','전체전환','전체전환매출(원)']]
    seasonmonths.append(dict(month=month, calendar_days=len(part), impressions_per_day=a['impressions']/len(part),
                             clicks_per_day=a['clicks']/len(part), **a))
writecsv('daily_product.csv', sorted(daily, key=lambda x:x['date']))
writecsv('monthly_observed.csv', monthly)

media_raw = load('ads_media_2025-11-01_2026-01-31.json')
assert len(media_raw['rows']) == 51
assert len({tuple(x[:4]) for x in media_raw['rows']}) == 51
media = []
for row in media_raw['rows']:
    channel = '콘텐츠' if row[3] == '콘텐츠' else ('네이버 검색' if '네이버' in row[1] else '외부 검색')
    media.append(dict(name=row[1], device=row[2], channel=channel, impressions=n(row[4]), clicks=n(row[5]),
                      cost_krw=n(row[8]), events=n(row[10]), attributed_value_krw=n(row[12]), rank=n(row[9])))
assert all(agg(media)[k] == season[k] for k in FIELDS)
devices = {k: agg([x for x in media if x['device']==k]) for k in ['모바일','PC']}
channels = {k: agg([x for x in media if x['channel']==k]) for k in ['네이버 검색','외부 검색','콘텐츠']}
cross = [dict(device=device,channel=ch,**agg([x for x in media if x['device']==device and x['channel']==ch]))
         for device in devices for ch in channels]
for k, v in devices.items():
    v['impression_share_pct'] = 100*v['impressions']/season['impressions']
    v['click_share_pct'] = 100*v['clicks']/season['clicks']
    v['ctr_wilson_95_pct'] = wilson(v['clicks'],v['impressions'])

def surface(x):
    if x['channel']=='콘텐츠': return '네이버 콘텐츠·추천'
    if '네이버 통합검색 네이버플러스' in x['name']: return '통합검색 내 플러스스토어'
    if '네이버 통합검색' in x['name']: return '네이버 통합검색'
    if '당근' in x['name']: return '당근마켓 검색'
    if x['channel']=='네이버 검색': return '쇼핑·플러스스토어 탭'
    return '기타 외부 검색'
surfaces=[]
for device in devices:
    for name in ['네이버 통합검색','당근마켓 검색','쇼핑·플러스스토어 탭','네이버 콘텐츠·추천','통합검색 내 플러스스토어','기타 외부 검색']:
        part=[x for x in media if x['device']==device and surface(x)==name]
        a=agg(part)
        if not a['impressions']: continue
        surfaces.append(dict(device=device,surface=name,**a,
                             rank_impression_weighted=sum(x['rank']*x['impressions'] for x in part)/a['impressions'],
                             ctr_wilson_95_low=wilson(a['clicks'],a['impressions'])[0],
                             ctr_wilson_95_high=wilson(a['clicks'],a['impressions'])[1]))
assert all(sum(x[k] for x in surfaces)==season[k] for k in FIELDS)
writecsv('device_channel.csv',cross)
writecsv('device_surface.csv',surfaces)

queries=[]
for x in csvload('ads_search_term_clicks_2025-11-01_2026-01-31.csv'):
    queries.append(dict(query=x['검색어'],impressions=n(x['노출']),clicks=n(x['클릭']),cost_krw=n(x['광고비(원)']),
                        events=n(x['전체전환']),attributed_value_krw=n(x['전체전환매출(원)'])))
assert len(queries)==23 and all(x['clicks']>0 for x in queries)
qtotal=agg(queries)
search=agg([x for x in media if x['channel']!='콘텐츠'])
assert qtotal['clicks']==search['clicks']==104
assert qtotal['cost_krw']==search['cost_krw']==7678
assert qtotal['impressions']==15283 < search['impressions']==21216
assert all(qtotal[k]==search[k] for k in ['events','attributed_value_krw'])
top3=agg(sorted(queries,key=lambda x:x['clicks'],reverse=True)[:3])
for x in queries:
    x['ctr_pct']=100*x['clicks']/x['impressions']
writecsv('clicked_queries.csv',queries)
mix_bound=qtotal['impressions']-channels['네이버 검색']['impressions']

weekday=[]
for i in range(7):
    part=[x for x in daily if date.fromisoformat(x['date']).weekday()==i]
    a=agg(part)
    weekday.append(dict(weekday=['월','화','수','목','금','토','일'][i],days=len(part),**a))
writecsv('weekday_92days.csv',weekday)
peak=sorted(daily,key=lambda x:x['clicks'],reverse=True)
concentration={str(k):sum(x['clicks'] for x in peak[:k])/season['clicks']*100 for k in [1,5,10]}

keywords_raw=load('juice_keyword_cells_2026-10-28.json')
volumes=defaultdict(set)
for batch in keywords_raw['batches']:
    for row in batch['rows']:
        # UI cells append badges such as S / 일부노출 / 적은검색량 on later lines.
        if len(row)>=4: volumes[row[1].splitlines()[0].strip()].add((row[2],row[3]))
keyword_priority=csvload('juice_keyword_priority_2026-10-28.csv')
assert len(keyword_priority)==len(volumes)==364
assert all(len(v)==1 for v in volumes.values())
assert len({x['keyword'] for x in keyword_priority})==364
for x in keyword_priority:
    assert (x['pc'],x['mobile']) in volumes[x['keyword']]
core=[x for x in keyword_priority if x['group'].startswith('P1') or x['group'].startswith('P2')]
writecsv('keyword_core.csv',core)

trial=load('juice_title_trial_2026-10-28.json')
copytrial=load('juice_trial_2026-10-27.json')
firstchange=load('apple_juice_execution_2026-10-26.json')
follow=load('juice_access_data_followup_2026-11-08.json')['ads']
before=dict(period=trial['baseline']['period'],impressions=trial['baseline']['impressions'],clicks=trial['baseline']['clicks'])
after=dict(period=follow['period'],impressions=follow['impressions'],clicks=follow['clicks'])
for x in [before,after]:
    x['ctr_pct']=100*x['clicks']/x['impressions']
    x['ctr_wilson_95_pct']=wilson(x['clicks'],x['impressions'])
trial_delta=after['ctr_pct']-before['ctr_pct']

def sample_size(p1,p2):
    z=NormalDist().inv_cdf(.975);zb=NormalDist().inv_cdf(.8);p=(p1+p2)/2
    return math.ceil((z*math.sqrt(2*p*(1-p))+zb*math.sqrt(p1*(1-p1)+p2*(1-p2)))**2/(p2-p1)**2)
scenarios=[dict(metric='구매율 가정',control=.02,treatment=.03,per_arm=sample_size(.02,.03)),
           dict(metric='CTR 가정',control=.0042,treatment=.0063,per_arm=sample_size(.0042,.0063))]
zero42_upper=100*(1-.05**(1/42))
zero42_prob_if2=(1-.02)**42
latest=load('juice_access_recheck_2026-11-16.json')
assert latest['visit_report']['visits']+sum(latest['visit_report']['other_product_visits'])==latest['visit_report']['store_visits']
sales=load('juice_followup_summary_2026-11-08.json')['sales_windows']
assert sum(x['payments'] for x in sales)==6 and sum(x['refunds'] for x in sales)==2
for a,b in zip(sales,sales[1:]):
    assert date.fromisoformat(a['period'][1])+timedelta(days=1)==date.fromisoformat(b['period'][0])
competitors=load('juice_competitors_2026-10-27.json')
prices=[x['price'] for x in competitors['products']]
assert len(prices)==8
market=load('juice_market_reviewed_2026-10-28.json')

# Static figures are native to the existing Markdown report, with table/data companions.
fig,axs=plt.subplots(2,1,figsize=(11,6.5),sharex=True)
axs[0].plot([x['month'][2:] for x in seasonmonths],[x['impressions_per_day'] for x in seasonmonths],marker='o',color=BLUE)
axs[0].set_ylabel('일평균 광고 노출 (회)');axs[0].set_title('노출 증가와 CTR 변화는 구분해서 확인')
axs[1].bar([x['month'][2:] for x in seasonmonths],[x['ctr_pct'] for x in seasonmonths],color=BLUE)
axs[1].set_ylabel('CTR (%)');axs[1].set_ylim(0,.7)
for i,x in enumerate(seasonmonths):axs[1].text(i,x['ctr_pct']+.025,f"{x['ctr_pct']:.2f}% · {num(x['clicks'])}/{num(x['impressions'])}",ha='center')
fig.text(.07,.01,'2025.11~2026.01 상품 일보 92일. 월 길이는 일평균으로 보정, CTR은 합산 클릭/노출.',fontsize=10)
fig.tight_layout(rect=[0,.04,1,1]);figsave(fig,'01_monthly.png')

mobile=[x for x in surfaces if x['device']=='모바일']
fig,ax=plt.subplots(figsize=(11,5.7));fig.subplots_adjust(left=.28,bottom=.22,right=.87,top=.85)
y=list(range(len(mobile)))
ax.barh(y,[x['ctr_pct'] for x in mobile],color=BLUE)
ax.set_yticks(y,[x['surface'] for x in mobile]);ax.invert_yaxis();ax.set_xlim(0,1.6);ax.set_xlabel('CTR (%)')
for i,x in enumerate(mobile):ax.text(x['ctr_pct']+.025,i,f"{x['ctr_pct']:.2f}% ({num(x['clicks'])}/{num(x['impressions'])})",va='center',fontsize=10)
ax.set_title('모바일 평균 안에도 지면별 차이가 있음')
fig.text(.03,.07,'2025.11~2026.01 광고그룹 매체 51행. 같은 기간 상품 일보 합계와 대조.',fontsize=10)
fig.text(.03,.02,'순위·검색의도·형식이 달라 지면의 인과효과로 해석하지 않음. 평균순위는 본문 표에 별도 표시.',fontsize=10)
figsave(fig,'02_mobile_surface.png')

qs=sorted(queries,key=lambda x:x['clicks'],reverse=True)[:6]
fig,ax=plt.subplots(figsize=(11,5));fig.subplots_adjust(left=.27,right=.87,bottom=.24)
ax.barh(range(len(qs)),[x['clicks'] for x in qs],color=BLUE);ax.invert_yaxis();ax.set_yticks(range(len(qs)),[x['query'] for x in qs]);ax.set_xlim(0,53);ax.set_xlabel('광고 클릭 (회)')
for i,x in enumerate(qs):ax.text(x['clicks']+.5,i,f"{num(x['clicks'])}회 · CTR {x['ctr_pct']:.2f}%",va='center')
ax.set_title('상위 3개 검색어가 검색 클릭 대부분을 차지')
fig.text(.03,.07,'2025.11~2026.01 클릭 발생 검색어 23개만 포함. 0클릭 검색어와 지면 교차자료 없음.',fontsize=10)
fig.text(.03,.02,'같은 검색어에도 외부 지면이 혼합됨. 높은 CTR을 키워드 구매의도 효과로 단정하지 않음.',fontsize=10)
figsave(fig,'03_queries.png')

fig,ax=plt.subplots(figsize=(9,4.7));fig.subplots_adjust(bottom=.25)
for i,x in enumerate([before,after]):
    lo,hi=x['ctr_wilson_95_pct'];ax.errorbar(i,x['ctr_pct'],yerr=[[x['ctr_pct']-lo],[hi-x['ctr_pct']]],fmt='o',capsize=7,color=BLUE)
    ax.text(i+.07,x['ctr_pct'],f"{x['ctr_pct']:.2f}% · {x['clicks']}/{x['impressions']}",va='center')
ax.set_xticks([0,1],['10/21~10/27','10/28~11/07']);ax.set_xlim(-.4,1.7);ax.set_ylim(0,max(after['ctr_wilson_95_pct'][1],before['ctr_wilson_95_pct'][1])*1.15);ax.set_ylabel('CTR (%)');ax.set_title('순차 관찰: 작은 클릭 표본과 여러 변경이 겹침')
fig.text(.04,.07,'2026년. 선은 독립 이항 가정 Wilson 95% 구간이며 A/B 효과의 신뢰구간이 아님.',fontsize=10)
fig.text(.04,.02,'10/26 제목·10/27 홍보문구·10/28 제목 변경. 변경 전 구간도 미개입 기준선이 아님.',fontsize=10)
figsave(fig,'04_sequential.png')

summary=dict(request_id=118,computed_on='2026-11-16',product_id=PRODUCT,current_offer=current_offer,
             csv_repairs=csv_repairs,
             historical_total=histtotal,monthly_observed=monthly,missing_history_rows=gaps,
             complete_92day_total=season,complete_92day_monthly=seasonmonths,devices=devices,channels=channels,
             surfaces=surfaces,weekday=weekday,click_day_concentration_pct=concentration,
             clicked_query_total=qtotal,clicked_query_top3=top3,min_external_query_impressions=mix_bound,
             keyword_groups=dict(Counter(x['group'] for x in keyword_priority)),
             sequential_before=before,sequential_after=after,sequential_ctr_delta_pp=trial_delta,
             sample_size_scenarios=scenarios,zero_42_conditional=dict(one_sided_95_upper_pct=zero42_upper,prob_zero_if_rate_2pct=zero42_prob_if2),
             competitor_sample=dict(observed_on=competitors['date'],size=8,min=min(prices),median=median(prices),max=max(prices)),
             latest_store_report=latest,unavailable=['latest ad daily/media/query exports','current price effective timestamp','order-level reconciliation','random assignment','page scroll/first-screen bounce','query x surface x device joint table'])
sources=[dict(path=str(p.relative_to(ROOT)),sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in dict.fromkeys(SOURCES)]
summary['sources']=sources
(OUT/'analysis.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

report_path=R/'juice_followup_report_2026-11-16.md'
old=report_path.read_text(encoding='utf-8')
marker='<!-- original-117-start -->'
original=old.split(marker,1)[1].split('<!-- original-117-end -->',1)[0] if marker in old else old
checks=['322 unique historical dates','92 complete dates after independently evidenced one-row CSV recovery','history = recovered daily = monthly = media totals','search clicks/cost/events reconciled','364 keyword identities and volumes reconciled','store product visits sum reconciled']
summary['validation_checks']=checks
(OUT/'analysis.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
source_lines='\n'.join(f"{i}. [{x['path'].split('/')[-1]}](../{x['path']})" for i,x in enumerate(sources,1))
source_lines='\n'.join(f"{i}. [{p.name}]({p.name})" for i,p in enumerate(dict.fromkeys(SOURCES),1))
monthly_table=table(['월','노출/일','클릭/일','총 클릭/노출','CTR','광고비'],[
    [x['month'],f"{x['impressions_per_day']:.1f}",f"{x['clicks_per_day']:.2f}",f"{num(x['clicks'])}/{num(x['impressions'])}",pct(x['ctr_pct']),num(x['cost_krw'])+'원'] for x in seasonmonths])
device_table=table(['기기','노출','클릭','노출 비중','클릭 비중','CTR'],[
    [k,num(v['impressions']),num(v['clicks']),f"{v['impression_share_pct']:.1f}%",f"{v['click_share_pct']:.1f}%",pct(v['ctr_pct'])] for k,v in devices.items()])
surface_table=table(['모바일 지면','클릭/노출','CTR','노출가중 평균순위'],[
    [x['surface'],f"{num(x['clicks'])}/{num(x['impressions'])}",pct(x['ctr_pct']),f"{x['rank_impression_weighted']:.1f}"] for x in mobile])
query_table=table(['검색어','클릭/노출','CTR','광고비','전체전환 이벤트'],[
    [x['query'],f"{num(x['clicks'])}/{num(x['impressions'])}",pct(x['ctr_pct']),num(x['cost_krw'])+'원',num(x['events'])] for x in sorted(queries,key=lambda x:x['clicks'],reverse=True)[:5]])
keyword_table=table(['키워드','PC 월간','모바일 월간','분석상 사용'],[
    [x['keyword'],x['pc'],x['mobile'],'실제 제품·검색 매칭 확인 대상' if x['group'].startswith('P1') else '명칭 혼동 확인 후 보조 검토'] for x in core])
history_table=table(['월','지표행이 있는 날','노출','클릭','CTR','전체전환 이벤트'],[
    [x['month'],x['observed_rows'],num(x['impressions']),num(x['clicks']),pct(x['ctr_pct']),num(x['events'])] for x in monthly])
weekday_table=table(['요일','일수','클릭/노출','CTR'],[[x['weekday'],x['days'],f"{num(x['clicks'])}/{num(x['impressions'])}",pct(x['ctr_pct'])] for x in weekday])
md=f'''# 청송사과즙 종합 분석: 유입·클릭 반응과 구매 집계의 구분

2026-11-16 · 요청 #118 · 상품 {PRODUCT} · 기존 #116/#117 결과 확장

**현재 판매 조건: 29,900원·무료배송.** 사용자 #118의 확정값이다. 과거 리포트의 결제액·광고 귀속매출은 당시 관측값으로 보존하며 현재 가격으로 바꾸어 계산하지 않는다. 가격 적용 시작 시각은 미확인이다. 아래 과거 경쟁가격도 현재 가격조사로 표현하지 않는다.

## 핵심 결과

1. 모바일 클릭 92.9%는 효율 우위를 뜻하지 않았다. 모바일 노출도 95.8%였고, 기기 안의 지면별 CTR·평균순위가 달랐다. 모바일은 접점 규모를 근거로 화면 점검을 우선하되, 소재·지면·위치 문제를 분리한다.
2. 검색 클릭 상위 3개 검색어에 {100*top3['clicks']/qtotal['clicks']:.1f}%의 검색 클릭이 집중됐지만 전체전환 이벤트는 0건이었다. 높은 검색어 CTR을 곧바로 구매 의도나 유망 키워드의 증거로 쓰지 않는다. 외부 지면 혼합·클릭 발생 검색어만 있는 선택 편향을 먼저 확인했다.
3. 10/17~11/15 사과즙 판매 리포트는 결제 1건, 방문 리포트는 방문 42건·연결 결제 0건이었다. 두 수치를 합쳐 구매율을 만들지 않는다. 현재 29,900원 제안의 구매 효과·가격 효과는 아직 판정할 수 없다.
4. 제목 변경 전후 CTR은 {before['ctr_pct']:.2f}%→{after['ctr_pct']:.2f}%였으나 클릭은 1회→3회다. 기준기간 안의 제목·홍보문구 변경, 다른 기간의 지면 구성·순위 차이로 인해 무작위 A/B 결과도 단일 변경의 인과효과도 아니다.

## 1. 데이터 범위와 사용 가능한 분석

| 자료 | 기간·크기 | 이번에 수행한 작업 | 범위 제한 |
|---|---|---|---|
| 상품 일별 광고 | 2025.11.01~2026.01.31, 92일 | 일별·월별·요일·클릭 집중도 | 현재 29,900원 조건의 실적 아님 |
| 장기 광고 원행 | 2025.05.08~2026.10.19, 322행 | 월별·누락일·전환 이벤트 재집계 | 공백일은 광고 미집행·0실적이라고 단정 불가 |
| 기기·매체 | 같은 92일, 51행 | 기기×지면 CTR·CPC·평균순위 | 사용자 수준·검색어 교차 미확보 |
| 클릭 발생 검색어 | 같은 92일, 23개 | 클릭·비용 집중 및 범위 대조 | 미클릭 검색어와 지면별 검색어 미확보 |
| 키워드 도구 원셀 | 2026.10.28, 중복제거 364개 | 중복·검색량 대조, 제품 적합성 분류 | 통합검색 월간값, 쇼핑 검색량·유저수 아님 |
| 상품별 판매·방문 | 2026.10.17~11.15 | 생과 제외, 분모·집계 차이 검증 | 주문 원장 미대조, 행동로그 없음 |
| 제목·문구 변경/후속 광고 | 2026.10.26~11.07 | 개입 일정·CTR 구간·표본 점검 | 순차 관찰, 가격 변경일 미확인 |

**데이터 품질 수정:** 상품일보 CSV의 2025.12.27행은 노출 `1,015`의 쉼표가 인용되지 않아 노출 `1`, 클릭 `015`로 잘못 분리됐고 열 하나가 초과됐다. 그대로 읽은 합계는 노출 25,769회·클릭 127회였다. 해당 날짜의 별도 조회 JSON에서 노출 1,015회·클릭 0회를 확인해 분석용 정제표만 복구했다. 원본 CSV는 보존했다.

복구 후 상품번호와 92일을 확인했고, 일별·월별·장기원행의 동일기간 및 매체 리포트의 노출 26,783회·클릭 112회·광고비 8,481원·전체전환 1건·귀속값 28,900원이 모두 일치했다. 합계 대조가 광고 클릭과 주문의 개인별 연결을 입증하는 것은 아니다. 정확한 재계산·복구 근거·해시·조건은 [분석 JSON](juice_analysis_2026-11-16/analysis.json)에 보존했다.

## 2. 노출 증가만으로 클릭 효율이 좋아지지는 않았다

{monthly_table}

![월별 일평균 노출과 CTR](juice_analysis_2026-11-16/01_monthly.png)

12월은 11월보다 일평균 노출이 크게 늘었지만 CTR은 낮아졌다. 1월에는 클릭과 CTR이 다시 늘었다. 월별 지면·순위·수요가 같은 조건은 아니므로 원인을 가격이나 소재로 특정하지 않는다. **노출 확대와 클릭 반응을 별도 지표로 관리해야 한다**는 관찰이다.

같은 92일 중 클릭 상위 5일에 전체 클릭의 {concentration['5']:.1f}%, 상위 10일에 {concentration['10']:.1f}%가 모였다. 며칠의 변화만으로 개선을 주장하면 특정 날짜에 영향을 크게 받을 수 있다. 일별 원자료를 남기고 지면·순위·개입 시각과 함께 읽는다.

## 3. 모바일은 주요 접점이지만 효율 우위는 미확인

{device_table}

**관찰→판단:** 모바일이 클릭 대부분을 차지하므로 모바일 화면은 점검 우선순위가 높다. 그러나 노출도 대부분 모바일이고 PC 클릭은 8회뿐이므로 ‘모바일 반응이 더 좋다’ 또는 ‘PC가 더 좋으니 PC로 예산 이동’으로 해석하지 않는다.

### 기기×지면으로 다시 나눈 결과

{surface_table}

![모바일 지면별 CTR](juice_analysis_2026-11-16/02_mobile_surface.png)

당근 검색은 모바일 노출의 48.9%지만 클릭의 32.7%다. 네이버 통합검색은 모바일 노출의 17.7%에서 클릭의 45.2%가 발생했다. 다만 평균순위가 약 3.4위 대 7.6위여서 지면 차이를 소재의 품질·검색 의도 차이로 곧바로 해석할 수 없다. **기기 전체를 고치는 계획에서, 지면별 노출조건을 확인하고 소재를 점검하는 계획으로 구체화한다.**

수행한 교차 분석은 기기×지면이다. 검색어×지면×기기를 분석 완료했다고 쓰지 않는다.

## 4. 검색어 분석: 클릭 집중과 지면 혼합을 함께 확인

{query_table}

![검색어별 클릭](juice_analysis_2026-11-16/03_queries.png)

상위 3개 검색어는 클릭 {num(top3['clicks'])}/{num(qtotal['clicks'])}회, 검색 광고비 {num(top3['cost_krw'])}/{num(qtotal['cost_krw'])}원({100*top3['cost_krw']/qtotal['cost_krw']:.1f}%)이다. 선택한 23개 검색어의 클릭·비용은 모든 검색 지면 합계와 맞지만, 노출은 15,283회로 모든 검색 지면 21,216회보다 작다. **클릭 없는 검색어가 빠진 표**이므로 전체 키워드의 CTR 분포를 설명하지 못한다.

네이버 검색 지면의 전체 노출은 {num(channels['네이버 검색']['impressions'])}회인데 검색어 표의 노출은 15,283회다. 따라서 적어도 {num(mix_bound)}회는 외부 검색 지면에 속한다. 검색어×지면 교차표가 없으므로 어떤 검색어의 어느 클릭이 외부에서 왔는지는 배분하지 않는다.

‘청송얼음골사과즙’의 높은 CTR과 ‘얼음골사과하나즙’의 1노출·1클릭·1전환 사례는 탐색 신호다. 인지도·구매 의도·반복 가능성을 입증하지 않는다. ‘사과하나’는 다른 업체명과 겹치는 검색이 확인된 기록이 있으므로 새 상품명 추천에서 자동 채택하지 않는다.

## 5. 검색 수요: 큰 키워드보다 제품 적합성과 실제 매칭을 먼저 확인

{keyword_table}

10/28 키워드 도구 원셀과 우선순위 CSV를 대조해 고유 364개·월간값의 일치 및 중복 검색량 충돌 없음까지 검증했다. 분류는 구매 의도 핵심 5개, 포장명 연결 2개, 증빙 선행 9개, 다른 구성·산지 8개, 카테고리 진단 불가 2개, 사과 관련 추가검토 59개, 정보형 2개, 주력 대상 아님 277개다. 분류는 기존 분석 판단이며 실제 전환으로 학습한 점수가 아니다.

사용할 방향은 **청송사과즙·사과즙50포·사과즙120ml처럼 실제 규격을 전달하는 표현**이다. 기록상 ‘청송사과’와 ‘사과주스’는 카테고리 관련성 부족 진단, ‘청송얼음골사과즙’은 매칭 확인 요청이었다(10/28 조회). 이 결과를 현재 노출 보장·현재 정책으로 재사용하지 않는다. 큰 생과 키워드의 검색량을 사과즙 매출 기회로 합산하지 않는다. 쇼핑검색의 검색어 후보를 직접 입찰 키워드 목록으로 취급하지 않는다.

## 6. 판매·방문: 병목을 단정하기 전에 집계 기준 정렬

현재 29,900원·무료배송 제안과 과거 결제 기록을 구분한다. 10/17~11/15 판매 리포트의 39,900원은 과거 결제 집계액이며 현재 판매가격이 아니다.

| 같은 기간 사과즙 자료 | 값 | 이번 판단 |
|---|---:|---|
| 판매 리포트 상품결제 | 1건 | 주문·구매확정·박스 수로 바꾸어 쓰지 않음 |
| 판매 리포트 환불 | 0건 | 다른 기간의 환불·장기 반품 없음으로 확대하지 않음 |
| 방문 리포트 방문 | 42건 | 하루 평균 1.4건. 고유 방문자수·세션수로 재정의하지 않음 |
| 방문 리포트 연결 결제 | 0건 | 1/42로 결합 금지, 표시 전환율은 0.0% |

도움말은 상세페이지 방문 없는 장바구니 직접 구매·재구매 등의 결제가 두 보고서에 다르게 반영될 수 있다고 설명한다. 해당 1건의 실제 경로는 미확인이다. **‘방문 대비 구매가 낮다’는 점검 질문은 가능하지만 상세 첫 화면이 원인이라고 판정할 근거는 없다.**

42개 독립 동일확률 기회에서 구매가 0이라는 이항 가정을 두면 단측 95% 상한은 {zero42_upper:.1f}%다. 가정한 구매율 2%에서도 42번 모두 무구매일 확률은 {100*zero42_prob_if2:.1f}%다. 실제 방문은 독립 사용자 표본임이 확인되지 않아 이 값은 표본 규모의 한계를 설명하는 조건부 계산이지 실제 구매율 추정·보장이 아니다.

장기 스토어 자료는 2025.10.01~2026.11.03 연속 7구간을 상품 ID로 분리해 결제 6건·환불 2건을 확인했다. 반영일·주문 원장 확인 없이 이를 현재 순주문 4건 또는 4박스로 쓰지 않는다. 장기 광고의 전체전환 10건과도 기간·귀속·정의가 달라 직접 대조할 수 없다.

## 7. 변경 전후: CTR 상승 관찰과 인과효과는 구분

| 구간 | 기간 | 클릭/노출 | CTR | 독립 이항 가정 Wilson 95% 구간 |
|---|---|---:|---:|---:|
| 이전 관찰 | 10/21~10/27 | 1/623 | {before['ctr_pct']:.2f}% | {before['ctr_wilson_95_pct'][0]:.2f}~{before['ctr_wilson_95_pct'][1]:.2f}% |
| 이후 관찰 | 10/28~11/07 | 3/594 | {after['ctr_pct']:.2f}% | {after['ctr_wilson_95_pct'][0]:.2f}~{after['ctr_wilson_95_pct'][1]:.2f}% |

![순차 관찰 CTR과 표본 불확실성](juice_analysis_2026-11-16/04_sequential.png)

CTR 차이는 +{trial_delta:.2f}%p지만 다음 이유로 개선 성과·A/B 승자를 주장하지 않는다.

- 10/26 광고 제목 변경, 10/27 홍보문구 A→B 전환, 10/28 제목 재변경이 이어졌다. **이전 구간 자체가 단일 소재의 미개입 기준선이 아니다.**
- 기간은 7일 대 11일이고 동시 무작위 배정이 없었다. 노출·지면·순위·요일·시즌 차이와 귀속 지연을 통제하지 못했다.
- 이전 클릭 1회·이후 클릭 3회다. 구간의 폭이 넓으며 반복 노출·클릭이 독립 표본인지도 미확인이다.
- 이후 구매완료 귀속 1건을 실제 증분 구매로 볼 수 없다. 총전환 2건은 구매 2건과 다르다.
- 현재 가격의 적용 시각이 없으므로 29,900원 가격 인하 효과를 계산할 수 없다.

### 실제 A/B를 한다면

1. 대표이미지는 클릭 이전의 CTR, 상세 첫 화면은 클릭 이후의 구매 판단이라는 서로 다른 가설로 나눈다. 동시에 바꾸지 않는다.
2. 먼저 같은 지면·기기에서의 노출 배정과 사용자 연결·무작위 배정 기능을 확인한다. 기능이 없으면 순차 관찰로 명명한다.
3. 구매율 2%→3%라는 **가정**에서는 양측 5%·검정력 80%·1:1 독립 사용자 배정 시 그룹당 {scenarios[0]['per_arm']:,}명이다. 실제 기준 구매율은 미확인이다.
4. CTR 0.42%→0.63% 가정은 독립 이항 단위당 그룹 {scenarios[1]['per_arm']:,}개가 필요하다. 실제 같은 사용자의 반복 노출·군집을 고려하면 그대로 적용할 수 없다.
5. 표본·최소 검출 차이·지표·종료 기준을 사전에 정하고, 매일 유의확률을 보며 조기 승자를 고르지 않는다. 현재 유입에서 ‘2주면 검증’이라고 약속하지 않는다.

## 8. 29,900원·무료배송 조건에서 적용할 우선순위

10/27에 옵션·무료배송을 확인한 8개 편의표본의 가격은 {min(prices):,}~{max(prices):,}원, 중앙값 {median(prices):,.0f}원이었다. 현재 제안 29,900원은 **이 과거 표본 범위 안**이다. 현재 경쟁가격이나 품질 동등·가격 우월성의 증거가 아니므로 ‘가격이 높아서 안 팔린다’ 또는 ‘최저가’를 현재 분석 결론으로 내리지 않는다.

| 우선 | 확인한 근거 | 적용하려는 내용 | 확인 지표·판정 |
|---|---|---|---|
| 1 | 현재 조건은 사용자 확정이나 적용 시각 미기록 | 29,900원·무료배송의 실제 적용일과 광고/상품/영상 표시 일치 여부 기록 | 가격효과 계산은 적용 시점 확인 후, 가격만으로 성과 약속 없음 |
| 2 | 광고 접점은 모바일 중심, 지면별 조건 차이 | 광고 카드에서 파우치·청송사과즙·120ml×50포 식별 점검 | 같은 지면·기기의 CTR, 노출순위·지면 혼합 동시 관찰 |
| 3 | 날짜·출고 안내 충돌의 과거 관찰 기록 | 현재 로트·소비기한·실제 출고 및 구성 증빙을 먼저 맞추고 상세 첫 화면 반영 | 사실정보 정정 완료와 구매 효과를 구분. 스크롤/이탈은 측정 전 |
| 4 | 검색어 클릭 편중·지면 혼합 | 구매형·규격형 검색어의 현재 매칭과 실제 유입경로 재조회 | 최신 검색어×지원되는 지면/기기 교차, 기간별 동일 정의 |
| 5 | 유입·구매 표본 작음 | 상품 노출 가능 상태·검색 적합성·지면별 기회를 확인한 후 한 요소 관찰 | 예산·입찰 확대는 이 분석만으로 자동 실행하지 않음 |

원가·손익 계산은 사용자의 기존 보류 방침을 유지한다. 광고 귀속매출을 순이익으로 대체하지 않는다.

## 9. 장기 추이와 요일 보조 분석

장기 원행 322개 합계는 노출 86,025회·클릭 348회·광고비 26,664원·전체전환 이벤트 10건이다. 전환 귀속값은 318,300원이며 구매확정 순매출이 아니다. 원행의 표시가격 열은 수집 시점 상품정보이므로 과거 거래가격 이력으로 사용하지 않았다.

{history_table}

누락일 경계는 {', '.join(x['after']+' 다음~'+x['before']+' 이전 '+str(x['missing_rows_days'])+'일' for x in gaps)}이다. 계절성 모델·상시 수요·휴업 원인을 이 공백만으로 판정하지 않는다.

{weekday_table}

요일 비교는 연속 92일 자료만 사용했다. 다만 각 요일의 지면·순위·시즌 구성이 같지 않고 클릭도 적으므로 특정 요일 중단·입찰 가중치의 근거로 쓰지 않는다.

## 10. 아직 데이터가 없어 수행할 수 없는 분석

| 항목 | 빠진 근거 | 확인 전 주장하지 않을 것 |
|---|---|---|
| 가격 변경 효과 | 29,900원 적용 시각·동일기간 일별 가격/유입/주문 | 가격 인하가 구매를 늘렸다는 효과 |
| 실제 순주문·판매박스·재구매 | 비식별 주문/취소/반품/수량·구매확정 대조 | 광고 전환=순주문, 환불 차감=박스 수 |
| 최신 일별 유입·광고/자연검색 | 11월 최신 상품별 일별·경로별 집계 | 모든 유입이 광고 또는 모바일이라는 주장 |
| 최신 기기×지면×검색어 | 현재 보고서 지원범위·내보내기 | 과거 교차가 현재도 같음, 없는 교차표의 추정 결합 |
| 상세 첫 화면·스크롤·이탈 | 해당 행동 이벤트·관측 설계 | 모바일 사용자가 어디서 이탈했는지 안다는 주장 |
| 무작위 A/B·증분효과 | 독립 배정과 충분한 표본·완료기간 | 제목·이미지·가격의 인과효과 |
| 시장 수요 대비 자연검색 포착 | 같은 기간·키워드군의 수요시계열과 자연유입 | 시장점유율·놓친 매출 산출 |

## 11. 포트폴리오에 넣을 분석 문장

> 사과즙 상품 일보 92일과 매체 51행의 실적 합계를 대조하고 기기×지면별 CTR을 분석했다. 모바일 클릭 비중 92.9%를 노출 비중 95.8%와 비교해 접점 규모와 효율을 구분했으며, 지면·순위 차이를 바탕으로 모바일 카드와 상세 첫 화면의 개선 가설을 분리했다. 검색어 표의 외부 지면 혼합과 판매·방문 리포트의 결제 집계 차이를 확인하고, 변경 이력과 작은 표본 때문에 전후 CTR을 A/B 효과로 해석하지 않았다.

위 문장은 실제 수행한 EDA와 의사결정을 설명한다. 라이브 상품 개선 효과나 최신 주문 검증까지 완료했다는 뜻은 아니다.

## 근거·재현

- 실행: `py -3.12 -X utf8 scripts/analyze_juice_complete_2026-11-16.py`.
- [계산·검증·출처 해시](juice_analysis_2026-11-16/analysis.json), [상품일보](juice_analysis_2026-11-16/daily_product.csv), [기기×지면](juice_analysis_2026-11-16/device_surface.csv), [검색어](juice_analysis_2026-11-16/clicked_queries.csv), [요일](juice_analysis_2026-11-16/weekday_92days.csv), [키워드 핵심후보](juice_analysis_2026-11-16/keyword_core.csv).
- 재계산 범위는 저장된 원자료다. 새로 조회한 11월 광고 실적처럼 표시하지 않는다. 계정·상품·광고 설정은 이 스크립트에서 변경하지 않는다.

{source_lines}

## 이전 1차 조회 기록 보존

아래는 #117 당시의 기록이다. 이후 사용자는 휴대폰 초대 수락 완료를 보고했다. 본인계정 메뉴 권한은 아직 직접 검증하지 못했으며, 현재 판매 조건은 이 문서 맨 위 #118 값을 따른다.

{marker}
{original.strip()}
<!-- original-117-end -->
'''
report_path.write_text(md,encoding='utf-8')
print(json.dumps({'report':str(report_path),'files':len(list(OUT.iterdir())),'total_92days':season,
                  'top3_clicks':top3['clicks'],'top3_cost':top3['cost_krw'],'query_external_min':mix_bound,
                  'sample_size':scenarios,'validation':'passed'},ensure_ascii=False))
