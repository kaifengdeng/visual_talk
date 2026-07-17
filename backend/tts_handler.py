import asyncio
import edge_tts

CHINESE = [
    "", "一", "二", "三", "四", "五", "六", "七", "八", "九",
    "十", "十一", "十二", "十三", "十四", "十五", "十六", "十七", "十八", "十九",
]

VOICE = "zh-CN-XiaoxiaoNeural"


def move_to_chinese(col: int, row: int) -> str:
    """(3, 5) → '三之五'"""
    c = CHINESE[col] if 1 <= col <= 19 else str(col)
    r = CHINESE[row] if 1 <= row <= 19 else str(row)
    return f"{c}之{r}"


async def generate_audio(text: str) -> bytes:
    communicate = edge_tts.Communicate(text, voice=VOICE)
    chunks: list[bytes] = []
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            chunks.append(chunk["data"])
    return b"".join(chunks)


def generate_audio_sync(text: str) -> bytes:
    return asyncio.run(generate_audio(text))
