import base64
import json
import logging
from pathlib import Path

import cv2
import numpy as np
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .board_detector import BoardDetector
from .go_heuristic import GoHeuristic
from .tts_handler import generate_audio, move_to_chinese

logger = logging.getLogger(__name__)

app = FastAPI()

FRONTEND_DIR = Path(__file__).parent.parent / "frontend"
app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.get("/")
async def index():
    return FileResponse(str(FRONTEND_DIR / "index.html"))


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    detector = BoardDetector()
    heuristic = GoHeuristic()
    prev_state: np.ndarray | None = None
    board_size: int | None = None

    try:
        while True:
            raw = await ws.receive_text()
            msg = json.loads(raw)
            kind = msg.get("type")

            if kind == "calibrate":
                corners = msg["corners"]  # [[x,y]*4]
                detector.set_calibration(corners)
                prev_state = None
                board_size = None
                await ws.send_text(json.dumps({"type": "calibrated"}))

            elif kind == "frame":
                if not detector.is_calibrated:
                    await ws.send_text(json.dumps({"type": "error", "msg": "not calibrated"}))
                    continue

                # Decode JPEG
                img_bytes = base64.b64decode(msg["data"])
                nparr = np.frombuffer(img_bytes, np.uint8)
                frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
                if frame is None:
                    continue

                warped = detector.warp(frame)
                if board_size is None:
                    board_size = detector.detect_board_size(warped)

                curr_state = detector.detect_stones(warped, board_size)

                new_black = detector.find_new_black(prev_state, curr_state)
                white_move = None
                move_text = None
                audio_b64 = None

                if new_black is not None:
                    white_move = heuristic.suggest_move(curr_state, board_size)
                    # Place white stone for next round
                    wc, wr = white_move
                    curr_state[wr - 1, wc - 1] = 2
                    move_text = move_to_chinese(wc, wr)
                    audio_bytes = await generate_audio(move_text)
                    audio_b64 = base64.b64encode(audio_bytes).decode()

                prev_state = curr_state.copy()

                state_msg = {
                    "type": "state",
                    "board": curr_state.tolist(),
                    "board_size": board_size,
                    "new_black": list(new_black) if new_black else None,
                    "white_move": list(white_move) if white_move else None,
                    "move_text": move_text,
                }
                await ws.send_text(json.dumps(state_msg))

                if audio_b64:
                    await ws.send_text(json.dumps({"type": "audio", "data": audio_b64}))

    except WebSocketDisconnect:
        pass
    except Exception as exc:
        logger.exception("WebSocket error: %s", exc)
        try:
            await ws.send_text(json.dumps({"type": "error", "msg": str(exc)}))
        except Exception:
            pass
