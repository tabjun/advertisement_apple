from pathlib import Path
import sys,json
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'.venv-report'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
font=FontProperties(fname='C:/Windows/Fonts/malgun.ttf')
plt.rcParams.update({'font.family':font.get_name(),'axes.unicode_minus':False,'svg.fonttype':'none'})
d=json.loads((ROOT/'result/juice_eda_decisions_2026-10-28.json').read_text(encoding='utf-8'))
mi=d['devices']['모바일']['impressions'];mc=d['devices']['모바일']['clicks']
ti=d['total']['impressions'];tc=d['total']['clicks']
assert mi+d['devices']['PC']['impressions']==ti
assert mc+d['devices']['PC']['clicks']==tc
shares=[mi/ti*100,mc/tc*100]
assert [round(v,1) for v in shares]==[95.8,92.9]
fig,ax=plt.subplots(figsize=(13.5,6),facecolor='white')
fig.subplots_adjust(left=.19,right=.84,top=.72,bottom=.20)
navy='#203D60';blue='#2F6FA9';grey='#DEE4EB'
for y,value in zip([1,0],shares):
 ax.barh(y,value,height=.43,color=blue)
 ax.barh(y,100-value,left=value,height=.43,color=grey)
 ax.text(value/2,y,f'모바일 {value:.1f}%',ha='center',va='center',fontsize=26,fontweight='bold',color='white')
 ax.text(103,y,f'PC {100-value:.1f}%',ha='left',va='center',fontsize=22,color=navy,clip_on=False)
ax.set_yticks([1,0],labels=[f'노출\n{ti:,}회',f'클릭\n{tc:,}회'],fontsize=23,color=navy)
ax.tick_params(axis='y',length=0,pad=22)
ax.set_xlim(0,100);ax.set_ylim(-.55,1.55);ax.set_xticks([])
for spine in ax.spines.values():spine.set_visible(False)
fig.text(.045,.91,'광고 접점의 대부분이 모바일에 집중',fontsize=30,fontweight='bold',color=navy)
fig.text(.045,.815,'전체 광고 노출·클릭에서 모바일이 차지하는 비중',fontsize=20,color='#536170')
fig.text(.045,.105,'전략: 모바일 노출 화면의 제품·규격 식별, 상품명·SEO, 상세 첫 화면을 우선 설계',fontsize=19,fontweight='bold',color=navy)
fig.text(.045,.035,'2025.11–2026.01 · 광고그룹 매체 리포트 51행 재집계 · 각 막대 전체=100% · 구매자 기기 비중이 아님',fontsize=13,color='#687586')
out=ROOT/'result/portfolio_mobile_priority_2026-11-22'
out.mkdir(parents=True,exist_ok=True)
for ext in ['png','svg']:fig.savefig(out/f'mobile_priority.{ext}',dpi=220,facecolor='white')
svg=out/'mobile_priority.svg'
svg.write_text('\n'.join(line.rstrip() for line in svg.read_text(encoding='utf-8').splitlines())+'\n',encoding='utf-8')
plt.close(fig)
(out/'chart_data.json').write_text(json.dumps({'source':'result/juice_eda_decisions_2026-10-28.json','period':['2025-11-01','2026-01-31'],'scope':'historical ad group; not all customers or buyer device share','impressions':{'total':ti,'mobile':mi,'pc':ti-mi,'mobile_share_pct':shares[0]},'clicks':{'total':tc,'mobile':mc,'pc':tc-mc,'mobile_share_pct':shares[1]},'interpretation':'Mobile exposure scale prioritizes mobile-facing ad, SEO and detail-page design. This is a strategy and production output, not a measured sales lift.'},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(str(out/'mobile_priority.png'))
