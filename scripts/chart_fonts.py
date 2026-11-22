"""Select an installed Korean font instead of depending on a Windows file path."""
from matplotlib import font_manager


def korean_font_family():
    installed = {font.name for font in font_manager.fontManager.ttflist}
    for name in ('Malgun Gothic', '맑은 고딕', 'Noto Sans CJK KR', 'Noto Sans KR',
                 'NanumGothic', 'AppleGothic'):
        if name in installed:
            return name
    raise RuntimeError('Install a Korean font: Malgun Gothic or Noto Sans CJK KR.')
