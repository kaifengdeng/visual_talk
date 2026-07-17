'use strict';

const video = document.getElementById('camera');
const overlay = document.getElementById('overlay');
const ctx = overlay.getContext('2d');
const calibHint = document.getElementById('calibration-hint');
const cornerCountEl = document.getElementById('corner-count');
const btnRecal = document.getElementById('btn-recalibrate');
const btnStart = document.getElementById('btn-start');
const btnStop = document.getElementById('btn-stop');
const statusEl = document.getElementById('status');
const boardSizeEl = document.getElementById('board-size-display');
const lastMoveEl = document.getElementById('last-move');
const whiteMoveEl = document.getElementById('white-move');
const historyEl = document.getElementById('move-history');

let ws = null;
let corners = [];
let calibrated = false;
let detecting = false;
let frameTimer = null;
let lastBoardState = null;
let lastBoardSize = null;
let moveHistory = [];

// ── Camera ─────────────────────────────────────────────────────────────────
async function startCamera() {
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' }, audio: false });
    video.srcObject = stream;
    video.addEventListener('loadedmetadata', syncOverlaySize);
    window.addEventListener('resize', syncOverlaySize);
  } catch (e) {
    statusEl.textContent = '無法存取攝影機：' + e.message;
  }
}

function syncOverlaySize() {
  overlay.width = video.videoWidth || video.clientWidth;
  overlay.height = video.videoHeight || video.clientHeight;
}

// ── WebSocket ───────────────────────────────────────────────────────────────
function connectWS() {
  const url = `ws://${location.host}/ws`;
  ws = new WebSocket(url);

  ws.onopen = () => { statusEl.textContent = '已連線，請點擊棋盤四角校準'; };
  ws.onclose = () => { statusEl.textContent = 'WebSocket 已斷線'; stopDetecting(); };
  ws.onerror = () => { statusEl.textContent = 'WebSocket 錯誤'; };

  ws.onmessage = (evt) => {
    const msg = JSON.parse(evt.data);
    handleMessage(msg);
  };
}

function handleMessage(msg) {
  if (msg.type === 'calibrated') {
    calibrated = true;
    calibHint.classList.add('hidden');
    statusEl.textContent = '校準完成，按「開始偵測」';
    btnStart.disabled = false;

  } else if (msg.type === 'state') {
    lastBoardState = msg.board;
    lastBoardSize = msg.board_size;
    boardSizeEl.textContent = `棋盤：${msg.board_size}×${msg.board_size}`;

    if (msg.new_black) {
      const [c, r] = msg.new_black;
      lastMoveEl.textContent = `黑棋落子：(${c}, ${r})`;
    }
    if (msg.white_move) {
      const [c, r] = msg.white_move;
      whiteMoveEl.textContent = `白棋建議：${msg.move_text}  (${c},${r})`;
      moveHistory.unshift(msg.move_text);
      if (moveHistory.length > 20) moveHistory.pop();
      historyEl.textContent = moveHistory.join('  ');
    }
    drawBoard(msg.board, msg.board_size, msg.new_black, msg.white_move);

  } else if (msg.type === 'audio') {
    playAudio(msg.data);

  } else if (msg.type === 'error') {
    statusEl.textContent = '錯誤：' + msg.msg;
  }
}

// ── Calibration ─────────────────────────────────────────────────────────────
overlay.addEventListener('click', (e) => {
  if (calibrated) return;
  if (corners.length >= 4) return;

  const rect = overlay.getBoundingClientRect();
  const scaleX = overlay.width / rect.width;
  const scaleY = overlay.height / rect.height;
  const x = (e.clientX - rect.left) * scaleX;
  const y = (e.clientY - rect.top) * scaleY;
  corners.push([x, y]);
  cornerCountEl.textContent = `${corners.length} / 4`;

  // Draw dot
  ctx.fillStyle = '#ff4444';
  ctx.beginPath();
  ctx.arc(x, y, 8, 0, Math.PI * 2);
  ctx.fill();
  ctx.fillStyle = '#fff';
  ctx.font = '14px sans-serif';
  ctx.fillText(['TL', 'TR', 'BR', 'BL'][corners.length - 1], x + 10, y - 6);

  if (corners.length === 4) {
    ws.send(JSON.stringify({ type: 'calibrate', corners }));
    statusEl.textContent = '正在校準…';
  }
});

btnRecalibrate();
function btnRecalibrate() {
  btnRecal.addEventListener('click', () => {
    corners = [];
    calibrated = false;
    cornerCountEl.textContent = '0 / 4';
    calibHint.classList.remove('hidden');
    btnStart.disabled = true;
    stopDetecting();
    ctx.clearRect(0, 0, overlay.width, overlay.height);
    statusEl.textContent = '請重新點擊棋盤四角';
  });
}

// ── Detection ────────────────────────────────────────────────────────────────
btnStart.addEventListener('click', () => {
  if (!calibrated) return;
  detecting = true;
  btnStart.disabled = true;
  btnStop.disabled = false;
  statusEl.textContent = '偵測中…';
  frameTimer = setInterval(sendFrame, 600);
});

btnStop.addEventListener('click', stopDetecting);

function stopDetecting() {
  detecting = false;
  clearInterval(frameTimer);
  frameTimer = null;
  btnStart.disabled = !calibrated;
  btnStop.disabled = true;
  if (calibrated) statusEl.textContent = '已暫停';
}

function sendFrame() {
  if (!ws || ws.readyState !== WebSocket.OPEN) return;
  const tmpCanvas = document.createElement('canvas');
  tmpCanvas.width = video.videoWidth;
  tmpCanvas.height = video.videoHeight;
  const tmpCtx = tmpCanvas.getContext('2d');
  tmpCtx.drawImage(video, 0, 0);
  const dataUrl = tmpCanvas.toDataURL('image/jpeg', 0.7);
  const b64 = dataUrl.split(',')[1];
  ws.send(JSON.stringify({ type: 'frame', data: b64 }));
}

// ── Board Overlay ────────────────────────────────────────────────────────────
function drawBoard(board, size, newBlack, whiteMove) {
  ctx.clearRect(0, 0, overlay.width, overlay.height);

  // Approximate board display area as centre square
  const margin = 20;
  const w = overlay.width - margin * 2;
  const h = overlay.height - margin * 2;
  const boardPx = Math.min(w, h);
  const ox = margin + (w - boardPx) / 2;
  const oy = margin + (h - boardPx) / 2;
  const step = boardPx / (size - 1);

  // Grid lines
  ctx.strokeStyle = 'rgba(255,255,255,0.25)';
  ctx.lineWidth = 1;
  for (let i = 0; i < size; i++) {
    const x = ox + i * step;
    const y = oy + i * step;
    ctx.beginPath(); ctx.moveTo(x, oy); ctx.lineTo(x, oy + boardPx); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(ox, y); ctx.lineTo(ox + boardPx, y); ctx.stroke();
  }

  const r = Math.max(4, step * 0.4);

  for (let row = 0; row < size; row++) {
    for (let col = 0; col < size; col++) {
      const val = board[row][col];
      if (val === 0) continue;
      const cx = ox + col * step;
      const cy = oy + row * step;
      ctx.beginPath();
      ctx.arc(cx, cy, r, 0, Math.PI * 2);
      ctx.fillStyle = val === 1 ? '#111' : '#eee';
      ctx.fill();
      ctx.strokeStyle = val === 1 ? '#888' : '#333';
      ctx.lineWidth = 1;
      ctx.stroke();
    }
  }

  // Highlight new black move
  if (newBlack) {
    const [c, row] = newBlack;
    const cx = ox + (c - 1) * step;
    const cy = oy + (row - 1) * step;
    ctx.beginPath();
    ctx.arc(cx, cy, r + 4, 0, Math.PI * 2);
    ctx.strokeStyle = '#4af';
    ctx.lineWidth = 2;
    ctx.stroke();
  }

  // Highlight white suggested move
  if (whiteMove) {
    const [c, row] = whiteMove;
    const cx = ox + (c - 1) * step;
    const cy = oy + (row - 1) * step;
    ctx.beginPath();
    ctx.arc(cx, cy, r + 4, 0, Math.PI * 2);
    ctx.strokeStyle = '#f5c842';
    ctx.lineWidth = 3;
    ctx.stroke();
  }
}

// ── Audio ─────────────────────────────────────────────────────────────────────
function playAudio(b64mp3) {
  const binary = atob(b64mp3);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
  const blob = new Blob([bytes], { type: 'audio/mpeg' });
  const url = URL.createObjectURL(blob);
  const audio = new Audio(url);
  audio.play().catch(() => {});
  audio.addEventListener('ended', () => URL.revokeObjectURL(url));
}

// ── Init ──────────────────────────────────────────────────────────────────────
startCamera();
connectWS();
