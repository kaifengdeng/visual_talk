# 圍棋視覺助手 (Go Board Vision Assistant)

Reads a physical Go board via webcam, detects when black plays a stone, suggests white's next move, and speaks the coordinate aloud in Chinese (e.g. 三之五).

## Prerequisites

- Python 3.10+
- A webcam pointed at a Go board (angled view is fine)

## Setup

```bash
# 1. Create and activate a virtual environment
cd /home/daniel/project/agent_learning
python3 -m venv .venv
source .venv/bin/activate

# 2. Install dependencies
pip install -r visual_talk/requirements.txt
```

## Run

```bash
# From the agent_learning directory with .venv active
source .venv/bin/activate
python -m uvicorn visual_talk.backend.main:app --host 0.0.0.0 --port 8000
```

Open **http://localhost:8000** in your browser.

## Usage

1. Allow camera access when prompted
2. Click the **4 corners** of the Go board in order: top-left → top-right → bottom-right → bottom-left
3. Press **開始偵測** to start detection
4. Place black stones — white's suggested move appears highlighted and is spoken aloud
5. Press **重新校準** to redo corner selection if the camera moves

## Architecture

```
frontend/          Browser: camera capture, calibration UI, board overlay
backend/
  main.py          FastAPI + WebSocket server
  board_detector.py  OpenCV: perspective warp, stone detection, move diff
  go_heuristic.py  Pure-Python move suggester (capture > defend > random)
  tts_handler.py   edge-tts Chinese TTS → MP3 audio
```

## Notes

- Board size (9×9 / 13×13 / 19×19) is auto-detected from the camera image
- Requires internet access for edge-tts (Microsoft neural TTS)
- Stones are classified by pixel brightness after perspective correction; good lighting improves accuracy
