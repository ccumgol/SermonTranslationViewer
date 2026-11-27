"""오프라인 번역 환각 방지 판정 테스트.

TranslateGemma 같은 소형 모델은 가끔 프롬프트를 되풀이하거나, 같은 구절을 무한 반복하거나,
번역 대신 원문을 그대로 내놓는다. 이런 출력이 송출 화면에 나가지 않도록 판정한다.
"""

from __future__ import annotations

import asyncio
import os

import pytest

os.environ.setdefault("GEMINI_API_KEY", "test")

from translation_guard import check_translation

SRC = "주님께 영광을 돌립니다"


def test_정상_번역은_통과한다():
    assert check_translation(SRC, "We give glory to the Lord.", "en") is None


def test_빈_출력은_거부된다():
    assert check_translation(SRC, "   ", "en") == "empty"


@pytest.mark.parametrize(
    "echo",
    [
        "Translate the following Korean text to English. Output only the translation.",
        "Sure! Output only the translation, no explanations.",
        "(Previous sentence for context, do NOT translate: 안녕)",
        "Use these names/terms: 아브람→Abram.",
    ],
)
def test_프롬프트_에코는_거부된다(echo):
    assert check_translation(SRC, echo, "en") == "prompt_echo"


def test_입력보다_비정상적으로_긴_출력은_거부된다():
    assert check_translation(SRC, " ".join(f"w{i}" for i in range(200)), "en") == "too_long"


def test_짧은_입력의_자연스러운_확장은_통과한다():
    # "아멘" → "Amen, so be it, in the name of Jesus." 정도는 정상
    assert check_translation("아멘", "Amen, so be it.", "en") is None


def test_번역하지_않고_원문을_그대로_내면_거부된다():
    assert check_translation(SRC, SRC, "en") == "untranslated"


def test_한국어가_대부분_남은_출력은_거부된다():
    assert check_translation(SRC, "Glory 주님께 영광을 돌립니다 주님", "en") == "untranslated"


def test_고유명사_한글_병기는_허용한다():
    assert check_translation(SRC, "Glory to the Lord (주님).", "en") is None


def test_한국어가_목표일_때는_한글_검사를_건너뛴다():
    assert check_translation(SRC, SRC, "ko") is None


def test_같은_단어_연속_반복은_거부된다():
    assert check_translation(SRC, "the Lord " + "glory " * 8, "en") == "repetition"


def test_같은_구절_반복_루프는_거부된다():
    assert check_translation(SRC, "We praise the Lord. " * 5, "en") == "repetition"


def test_일본어_중국어_출력도_정상_통과한다():
    assert check_translation(SRC, "主に栄光を帰します", "ja") is None
    assert check_translation(SRC, "我们将荣耀归给主", "zh") is None


# ── translate() 통합: 재시도 후 폐기 ─────────────────────────────


class _FakeResponse:
    def __init__(self, text: str) -> None:
        self._text = text

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return {"response": self._text}


def _patch_ollama(monkeypatch, replies: list[str]) -> list[dict]:
    """Ollama 호출을 가짜로 바꾸고, 보낸 payload 를 기록해 돌려준다."""
    import local_backend

    sent: list[dict] = []

    class FakeClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return False

        async def post(self, url, json):
            sent.append(json)
            return _FakeResponse(replies[min(len(sent) - 1, len(replies) - 1)])

    monkeypatch.setattr(local_backend.httpx, "AsyncClient", FakeClient)
    return sent


def test_나쁜_출력_뒤_정상이면_재시도_결과를_쓴다(monkeypatch):
    from local_backend import translate

    sent = _patch_ollama(monkeypatch, ["glory " * 9, "Glory to the Lord."])
    assert asyncio.run(translate(SRC, "en")) == "Glory to the Lord."
    assert len(sent) == 2
    assert sent[1]["options"]["temperature"] > sent[0]["options"]["temperature"]


def test_두_번_다_나쁘면_빈_문자열로_폐기한다(monkeypatch):
    from local_backend import translate

    sent = _patch_ollama(monkeypatch, [SRC, SRC])
    assert asyncio.run(translate(SRC, "en")) == ""
    assert len(sent) == 2


def test_정상_출력은_재시도하지_않는다(monkeypatch):
    from local_backend import translate

    sent = _patch_ollama(monkeypatch, ["Glory to the Lord."])
    assert asyncio.run(translate(SRC, "en")) == "Glory to the Lord."
    assert len(sent) == 1


def test_번역_요청은_생각_모드를_끈다(monkeypatch):
    """gemma4·qwen3 계열은 기본이 생각(thinking) 모드라 문장당 8~18초가 걸린다.

    실시간 자막에는 치명적이므로 모든 번역 요청에 think=False 를 보낸다.
    (translategemma 는 이 옵션을 받아도 문제없음 — 실측)
    """
    from local_backend import translate

    sent = _patch_ollama(monkeypatch, ["Glory to the Lord."])
    asyncio.run(translate(SRC, "en"))
    assert sent[0]["think"] is False
