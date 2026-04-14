"""
transcribe_asr.py
用 voice-service SenseVoice ASR 转录音频，输出带时间轴的 transcript.md 和 transcript.srt。

用法:
  python scripts/transcribe_asr.py <音频.wav> <输出目录>
  python scripts/transcribe_asr.py llm_wiki/raw/drafts/EP05/EP05_merged.wav llm_wiki/raw/drafts/EP05/

技术规格:
  - 启动前 health check，等待服务就绪
  - 每段最长 5 秒，分割点选静音（末尾 1 秒内 RMS 最低点）
  - language=auto（中英混合自动识别）
  - 输出: transcript.md + transcript.srt
"""

import io
import math
import os
import subprocess
import sys
import time
import requests
from datetime import datetime
from pathlib import Path

import numpy as np
from pydub import AudioSegment
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")

BASE_URL = os.environ.get("VOICE_SERVICE_URL", "").rstrip("/")
API_KEY = os.environ.get("VOICE_SERVICE_API_KEY", "")
ASR_URL = f"{BASE_URL}/asr/transcribe"
HEALTH_URL = f"{BASE_URL}/health"
MAX_CHUNK_SEC = 5
SILENCE_SEARCH_SEC = 1   # 在末尾几秒内找静音点
SAMPLE_RATE = 16000
HEALTH_POLL_INTERVAL = 10  # 每隔多少秒检查一次服务状态


# ── Health Check ────────────────────────────────────────────────────────────

def wait_for_service():
    """轮询 /health，直到服务就绪再继续。"""
    print("检查 voice-service 状态...")
    attempt = 0
    while True:
        try:
            resp = requests.get(
                HEALTH_URL,
                headers={"Authorization": f"Bearer {API_KEY}"},
                timeout=10,
            )
            if resp.status_code == 200:
                print(f"  ✓ 服务就绪")
                return
            else:
                status = resp.status_code
        except requests.exceptions.RequestException as e:
            status = str(e)[:60]

        attempt += 1
        print(f"  [{attempt}] 服务未就绪（{status}），{HEALTH_POLL_INTERVAL}s 后重试...")
        time.sleep(HEALTH_POLL_INTERVAL)


# ── 音频分段 ────────────────────────────────────────────────────────────────

def find_silence_split(audio: AudioSegment, start_ms: int, max_ms: int) -> int:
    """在 [max_ms - SILENCE_SEARCH_SEC*1000, max_ms] 区间内找 RMS 最低的毫秒点。"""
    search_start = max(start_ms, max_ms - SILENCE_SEARCH_SEC * 1000)
    window = 100  # 100ms 粒度
    best_ms = max_ms
    best_rms = float("inf")
    for ms in range(search_start, max_ms, window):
        chunk = audio[ms: ms + window]
        rms = chunk.rms
        if rms < best_rms:
            best_rms = rms
            best_ms = ms
    return best_ms


def split_audio(audio: AudioSegment) -> list[tuple[int, int, AudioSegment]]:
    """返回 [(start_ms, end_ms, segment), ...] 列表，每段 ≤ MAX_CHUNK_SEC 秒。"""
    max_chunk_ms = MAX_CHUNK_SEC * 1000
    total_ms = len(audio)
    segments = []
    pos = 0
    while pos < total_ms:
        end = min(pos + max_chunk_ms, total_ms)
        if end < total_ms:
            end = find_silence_split(audio, pos, end)
        segments.append((pos, end, audio[pos:end]))
        pos = end
    return segments


# ── ASR 调用 ────────────────────────────────────────────────────────────────

def call_asr(segment: AudioSegment) -> str:
    """将音频段发给 ASR，返回转录文本。"""
    buf = io.BytesIO()
    segment.export(buf, format="wav")
    buf.seek(0)
    resp = requests.post(
        ASR_URL,
        headers={"Authorization": f"Bearer {API_KEY}"},
        files={"audio": ("chunk.wav", buf, "audio/wav")},
        data={"language": "auto"},
        timeout=60,
    )
    resp.raise_for_status()
    data = resp.json()
    # 尝试常见字段名
    for key in ("text", "transcript", "result", "transcription"):
        if key in data:
            return data[key].strip()
    # fallback：取第一个字符串值
    for v in data.values():
        if isinstance(v, str):
            return v.strip()
    return ""


# ── 格式化输出 ───────────────────────────────────────────────────────────────

def fmt_hms(ms: int) -> str:
    s = ms // 1000
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{sec:02d}"


def fmt_srt_time(ms: int) -> str:
    s = ms // 1000
    millis = ms % 1000
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{sec:02d},{millis:03d}"


def split_long_text(text: str, start_ms: int, end_ms: int, max_chars: int = 50):
    """超过 max_chars 字按句号拆分，时间按字数等比分配。"""
    sentences = [s.strip() for s in text.replace("。", "。|").replace(".", ".|").split("|") if s.strip()]
    if len(sentences) <= 1 or len(text) <= max_chars:
        return [(start_ms, end_ms, text)]
    total_chars = sum(len(s) for s in sentences)
    duration = end_ms - start_ms
    result = []
    cur = start_ms
    for s in sentences:
        seg_dur = int(duration * len(s) / total_chars)
        result.append((cur, cur + seg_dur, s))
        cur += seg_dur
    return result


def write_outputs(records: list[tuple[int, int, str]], out_dir: Path, episode: str = "EP"):
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    # transcript.md
    md_lines = [
        f"# {episode} — 转录稿",
        f"转录时间：{now}",
        "",
        "---",
        "",
    ]
    for start_ms, end_ms, text in records:
        md_lines.append(f"[{fmt_hms(start_ms)}] {text}")
        md_lines.append("")

    md_path = out_dir / f"{episode}_transcript.md"
    md_path.write_text("\n".join(md_lines), encoding="utf-8")

    # transcript.srt
    srt_lines = []
    idx = 1
    for start_ms, end_ms, text in records:
        for s_start, s_end, s_text in split_long_text(text, start_ms, end_ms):
            srt_lines.append(str(idx))
            srt_lines.append(f"{fmt_srt_time(s_start)} --> {fmt_srt_time(s_end)}")
            srt_lines.append(s_text)
            srt_lines.append("")
            idx += 1

    srt_path = out_dir / f"{episode}_transcript.srt"
    srt_path.write_text("\n".join(srt_lines), encoding="utf-8")

    return md_path, srt_path


# ── 主流程 ───────────────────────────────────────────────────────────────────

def main():
    if len(sys.argv) < 3:
        print("用法：python scripts/transcribe_asr.py <音频.wav> <输出目录>")
        sys.exit(1)

    if not BASE_URL or not API_KEY:
        print("错误：请在环境变量中设置 VOICE_SERVICE_URL 和 VOICE_SERVICE_API_KEY")
        print("  export VOICE_SERVICE_URL=https://your-service.run.app")
        print("  export VOICE_SERVICE_API_KEY=your_api_key")
        sys.exit(1)

    audio_path = Path(sys.argv[1])
    out_dir = Path(sys.argv[2])

    if not audio_path.exists():
        print(f"错误：文件不存在：{audio_path}")
        sys.exit(1)

    out_dir.mkdir(parents=True, exist_ok=True)

    wait_for_service()

    print(f"\n加载音频：{audio_path.name} ...")
    # 先用 ffmpeg 转换，确保格式兼容（避免 pydub 对 MP3 头的误判）
    import tempfile
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp_f:
        tmp_wav = Path(tmp_f.name)
    subprocess.run(
        ["ffmpeg", "-i", str(audio_path), "-ar", str(SAMPLE_RATE), "-ac", "1", str(tmp_wav), "-y"],
        check=True, capture_output=True,
    )
    audio = AudioSegment.from_wav(str(tmp_wav))
    tmp_wav.unlink(missing_ok=True)
    duration_s = len(audio) / 1000
    print(f"  时长：{fmt_hms(len(audio))}（{duration_s:.0f}s）")

    print(f"\n分段（最长 {MAX_CHUNK_SEC}s）...")
    segments = split_audio(audio)
    print(f"  共 {len(segments)} 段")

    print(f"\n开始 ASR 转录...")
    records = []
    for i, (start_ms, end_ms, seg) in enumerate(segments):
        print(f"  [{i+1:3d}/{len(segments)}] {fmt_hms(start_ms)} → {fmt_hms(end_ms)}", end=" ", flush=True)
        try:
            text = call_asr(seg)
            print(f"✓ {text[:30]}{'...' if len(text) > 30 else ''}")
        except Exception as e:
            print(f"✗ 错误: {e}")
            text = ""
        if text:
            records.append((start_ms, end_ms, text))

    print(f"\n写入输出文件...")
    ep_name = out_dir.name
    md_path, srt_path = write_outputs(records, out_dir, episode=ep_name)
    print(f"  ✓ {md_path}")
    print(f"  ✓ {srt_path}")
    print(f"\n完成，共 {len(records)} 段有效转录。")


if __name__ == "__main__":
    main()
