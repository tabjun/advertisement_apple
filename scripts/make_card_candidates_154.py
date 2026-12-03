"""#154 search-card photo and title candidates (local mock-ups, not Naver UI).

Photo: the real pouch photo (result/juice_search_ad_pouch_2026-11-28.jpg) is cut from its white
background and placed on candidate backgrounds. Measures pouch height in a 120px card and
pouch-vs-background contrast. Title: measures where each candidate wraps/cuts in two assumed
mobile card widths (Malgun Gothic). Real Naver font/width can differ; confirm on a phone.
"""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '.venv-report'))
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import numpy as np

OUT = ROOT / 'result' / 'juice_search_card_154'; OUT.mkdir(exist_ok=True)
src = Image.open(ROOT / 'result/juice_search_ad_pouch_2026-11-28.jpg').convert('RGB')
a = np.asarray(src).astype(int)
mask = (255 - a.min(axis=2)) > 18
rows = np.where(mask.sum(axis=1) > 40)[0]; cols = np.where(mask.sum(axis=0) > 40)[0]
y0, y1, x0, x1 = rows.min(), rows.max(), cols.min(), cols.max()
pouch = src.crop((x0, y0, x1 + 1, y1 + 1))
pm = Image.fromarray((mask[y0:y1 + 1, x0:x1 + 1] * 255).astype('uint8')).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(1.2))
body = np.asarray(pouch).reshape(-1, 3)[np.asarray(pm).reshape(-1) > 200].mean(axis=0)
# edge ring (outer ~2% of the pouch) is what separates the pouch from the background in a small card
_m = np.asarray(pm) > 200
_er = np.asarray(Image.fromarray((_m * 255).astype('uint8')).filter(ImageFilter.MinFilter(41))) > 200
edge = np.asarray(pouch).reshape(-1, 3)[(_m & ~_er).reshape(-1)].mean(axis=0)

def rel_lum(c):
    c = np.array(c) / 255.0
    c = np.where(c <= 0.03928, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
def contrast(c1, c2):
    l1, l2 = sorted([rel_lum(c1), rel_lum(c2)], reverse=True); return (l1 + 0.05) / (l2 + 0.05)

def compose(bg, fill, shadow):
    S = 1200; canvas = Image.new('RGB', (S, S), bg)
    h = int(S * fill); w = int(pouch.width * h / pouch.height)
    p = pouch.resize((w, h), Image.LANCZOS); m = pm.resize((w, h), Image.LANCZOS)
    x = (S - w) // 2; y = (S - h) // 2
    if shadow:
        sh = Image.new('L', (S, S), 0); sh.paste(m, (x + 14, y + 22)); sh = sh.filter(ImageFilter.GaussianBlur(26))
        dark = Image.new('RGB', (S, S), tuple(int(v * 0.72) for v in bg)); canvas = Image.composite(dark, canvas, sh.point(lambda v: int(v * 0.55)))
    canvas.paste(p, (x, y), m)
    return canvas, h / S

cands = [
    dict(id='P0', name='현재: 흰 배경 실물 한 포', bg=(255, 255, 255), fill=y1 - y0 + 1, shadow=False, current=True),
    dict(id='P1', name='흰 배경 + 아래 그림자, 위아래 여백 확보', bg=(255, 255, 255), fill=0.86, shadow=True),
    dict(id='P2', name='짙은 웜그레이 배경 + 그림자', bg=(150, 140, 128), fill=0.86, shadow=True),
]
results = []
for c in cands:
    if c.get('current'):
        img = src; frac = (y1 - y0 + 1) / src.height
    else:
        img, frac = compose(c['bg'], c['fill'], c['shadow'])
    img.save(OUT / f"photo_{c['id']}.jpg", quality=92)
    results.append(dict(id=c['id'], name=c['name'], bg=c['bg'], pouch_height_px_in_120=round(120 * frac, 1),
                        top_margin_px_in_120=round(120 * (1 - frac) / 2, 1),
                        contrast_pouch_body_vs_bg=round(contrast(body, c['bg']), 2), contrast_pouch_edge_vs_bg=round(contrast(edge, c['bg']), 2)))

# contact sheet: 1200 / 120 / 90 px
F = 'C:/Windows/Fonts/malgun.ttf'; FB = 'C:/Windows/Fonts/malgunbd.ttf'
sheet = Image.new('RGB', (1500, 640), (246, 244, 240)); d = ImageDraw.Draw(sheet)
d.text((30, 20), '검색 카드 대표사진 후보 — 같은 실물 사진, 배경·여백만 다름', font=ImageFont.truetype(FB, 28), fill=(30, 30, 30))
d.text((30, 62), '왼쪽 큰 그림 360px · 가운데 카드 크기 120px · 오른쪽 작은 카드 90px. 문구 덧씌움 없음. 로컬 시안(네이버 실제 화면 아님).', font=ImageFont.truetype(F, 17), fill=(90, 90, 90))
for i, r in enumerate(results):
    x = 30 + i * 490; img = Image.open(OUT / f"photo_{r['id']}.jpg")
    sheet.paste(img.resize((360, 360)), (x, 110))
    sheet.paste(img.resize((120, 120)), (x + 370, 110)); sheet.paste(img.resize((90, 90)), (x + 370, 250))
    d.text((x, 485), f"{r['id']}  {r['name']}", font=ImageFont.truetype(FB, 17), fill=(30, 30, 30))
    d.text((x, 515), f"120px 안 파우치 높이 {r['pouch_height_px_in_120']}px · 위아래 여백 {r['top_margin_px_in_120']}px", font=ImageFont.truetype(F, 16), fill=(70, 70, 70))
    d.text((x, 541), f"파우치 가장자리 대 배경 명도 대비 {r['contrast_pouch_edge_vs_bg']}:1", font=ImageFont.truetype(F, 16), fill=(70, 70, 70))
d.text((30, 590), '포장에 읽히는 문구: 청송얼음골 사과즙 · 얼음골 · 사과하나 · Fresh Fruit Apple · 백설공주도 다시 뒤돌아 보게 만든 바로 그 사과! · 사과 100%, 120ml(70.79kcal)', font=ImageFont.truetype(F, 15), fill=(110, 60, 50))
sheet.save(OUT / 'photo_candidates.png')

# ---------- titles ----------
titles = [
    dict(id='T0', role='광고 노출용(현재 저장값, 12/1)', text='청송 얼음골 사과즙 50포'),
    dict(id='T1', role='광고 노출용 후보(청송사과 연속)', text='청송사과즙 얼음골 50포'),
    dict(id='T2', role='광고 노출용 후보(25자 한도 확인 시)', text='청송 얼음골 사과즙 50포 120ml'),
    dict(id='S0', role='스토어 상품명(#147 확인 기본값)', text='청송 얼음골 사과주스 사과즙 생과 착즙 무첨가 삼형제농원'),
    dict(id='S1', role='스토어 상품명 후보', text='청송 얼음골 사과즙 50포 120ml 삼형제농원'),
]
widths = {'2열 격자(가정 158px·14px·2줄)': (158, 14), '목록형(가정 210px·15px·2줄)': (210, 15)}
def wrap(text, px, size, lines=2):
    """Character wrap like a Korean mobile card; returns shown lines and the hidden tail."""
    font = ImageFont.truetype(F, size); dd = ImageDraw.Draw(Image.new('RGB', (10, 10)))
    out, cur, i = [], '', 0
    while i < len(text):
        ch = text[i]
        if dd.textlength(cur + ch, font=font) > px:
            out.append(cur.rstrip())
            if len(out) == lines:
                return out, text[i:].strip()
            cur = '' if ch == ' ' else ch
        else:
            cur += ch
        i += 1
    out.append(cur.rstrip()); return out, ''
tres = []
for t in titles:
    row = dict(t, chars=len(t['text']))
    for wname, (px, size) in widths.items():
        lines, cut = wrap(t['text'], px, size)
        row[wname] = dict(lines=lines, hidden=cut)
    tres.append(row)

# title mock image
img = Image.new('RGB', (1500, 120 + 118 * len(tres)), (246, 244, 240)); d = ImageDraw.Draw(img)
d.text((30, 20), '제목 후보의 줄바꿈 위치 (가정한 모바일 카드 폭, 맑은 고딕)', font=ImageFont.truetype(FB, 26), fill=(30, 30, 30))
d.text((30, 58), '실제 네이버 글꼴·폭은 다를 수 있음. 숨는 부분은 회색 취소선으로 표시. 휴대폰 화면으로 재확인 필요.', font=ImageFont.truetype(F, 16), fill=(90, 90, 90))
for i, r in enumerate(tres):
    y = 100 + i * 118
    d.text((30, y), f"{r['id']} {r['role']}", font=ImageFont.truetype(FB, 16), fill=(40, 40, 40))
    d.text((30, y + 24), f"{r['text']} ({r['chars']}자)", font=ImageFont.truetype(F, 14), fill=(110, 110, 110))
    for j, (wname, (px, size)) in enumerate(widths.items()):
        x = 470 + j * 520; f = ImageFont.truetype(F, size)
        d.rectangle((x - 8, y - 4, x + px + 8, y + 92), outline=(210, 205, 198), fill=(255, 255, 255))
        for k, line in enumerate(r[wname]['lines']):
            d.text((x, y + 4 + k * (size + 7)), line, font=f, fill=(20, 20, 20))
        if r[wname]['hidden']:
            hy = y + 4 + 2 * (size + 7) + 4; d.text((x, hy), r[wname]['hidden'], font=ImageFont.truetype(F, 12), fill=(160, 160, 160))
            tw = d.textlength(r[wname]['hidden'], font=ImageFont.truetype(F, 12)); d.line((x, hy + 8, x + tw, hy + 8), fill=(160, 160, 160))
        d.text((x + px + 18, y + 4), wname, font=ImageFont.truetype(F, 12), fill=(120, 120, 120))
img.save(OUT / 'title_candidates.png')

json.dump(dict(photos=results, pouch_body_rgb=[round(v) for v in body], pouch_edge_rgb=[round(v) for v in edge], titles=tres), open(OUT / 'card_candidates.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
print(json.dumps(dict(photos=results, titles=[{k: v for k, v in t.items() if k not in ('role',)} for t in tres]), ensure_ascii=False, indent=1))
