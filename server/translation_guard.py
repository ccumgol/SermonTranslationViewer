"""번역 출력 환각 방지 — 송출 전에 이상한 번역을 걸러낸다(순수 함수).

TranslateGemma 같은 소형 로컬 모델은 가끔 아래처럼 망가진 출력을 낸다.
  - 프롬프트(지시문)를 되풀이한다
  - 같은 단어·구절을 무한 반복한다
  - 입력보다 비정상적으로 길게 쓴다
  - 번역하지 않고 한국어 원문을 그대로 내놓는다
이 출력이 프로젝터·모바일에 그대로 나가면 예배 중 사고가 되므로 판정해서 거른다.
(GoGospelNow 의 환각 가드 아이디어를 참고해 이 프로젝트 방식으로 구현)
"""

from __future__ import annotations

import re

# 입력 한 글자당 허용하는 최대 출력 글자 수 비율과 하한.
# 한→영은 보통 2~4배라 8배는 충분히 넉넉하다(짧은 "아멘"도 하한으로 보호).
MAX_LENGTH_RATIO = 8
MIN_LENGTH_ALLOWANCE = 40
# 이 길이를 넘으면 정규식 반복 검사 전에 곧바로 too_long 으로 본다(성능 보호).
HARD_MAX_CHARS = 2000
# 출력 문자 중 한글 비율이 이 값을 넘으면 번역이 안 된 것으로 본다.
MAX_HANGUL_RATIO = 0.5

# translate() 프롬프트에서 쓰는 지시문 조각 — 출력에 나오면 에코다.
_PROMPT_MARKERS = (
    "translate the following",
    "output only the translation",
    "previous sentence for context",
    "do not translate",
    "use these names/terms",
)

# 같은 단어가 5번 이상 연속 / 6~60자 구절이 4번 이상 연속.
_WORD_RUN = re.compile(r"\b(\w+)(?:\W+\1\b){4,}", re.IGNORECASE)
_PHRASE_LOOP = re.compile(r"(.{6,60}?)(?:\W*\1){3,}", re.IGNORECASE | re.DOTALL)


def _is_hangul(ch: str) -> bool:
    return "가" <= ch <= "힣" or "ㄱ" <= ch <= "ㆎ"


def _hangul_ratio(text: str) -> float:
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return 0.0
    return sum(_is_hangul(c) for c in letters) / len(letters)


def check_translation(source: str, output: str, target_code: str) -> str | None:
    """문제가 없으면 None, 있으면 사유 문자열을 돌려준다.

    사유: empty / prompt_echo / too_long / repetition / untranslated
    """
    text = (output or "").strip()
    if not text:
        return "empty"
    lowered = text.lower()
    if any(marker in lowered for marker in _PROMPT_MARKERS):
        return "prompt_echo"

    limit = max(MIN_LENGTH_ALLOWANCE, len(source.strip()) * MAX_LENGTH_RATIO)
    if len(text) > HARD_MAX_CHARS:
        return "too_long"
    if _WORD_RUN.search(text) or _PHRASE_LOOP.search(text):
        return "repetition"
    if len(text) > limit:
        return "too_long"

    if target_code != "ko" and (
        text == source.strip() or _hangul_ratio(text) > MAX_HANGUL_RATIO
    ):
        return "untranslated"
    return None
