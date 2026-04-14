"""
merge_podcast.py
按顺序拼接主持人（TTS, mp3）和嘉宾（m4a）音频，加上开场/结尾配乐，输出完整播客音频。

用法:
  python scripts/merge_podcast.py <音频目录> <输出文件> [--music <配乐文件>]

示例:
  python scripts/merge_podcast.py drafts/EP01/audio/ drafts/EP01/EP01_raw.mp3
  python scripts/merge_podcast.py drafts/EP01/audio/ drafts/EP01/EP01_raw.mp3 --music drafts/music.mp3
"""

import argparse
import subprocess
import sys
from pathlib import Path

TMP_DIR = Path("/tmp/podcast_merge")

INTRO_FADE_OUT = 2    # 开场配乐末尾淡出秒数
OUTRO_FADE_IN = 2     # 结尾配乐开头淡入秒数


def convert_to_wav(src: Path, dst: Path):
    subprocess.run(
        ["ffmpeg", "-i", str(src), "-ar", "44100", "-ac", "1", str(dst), "-y"],
        check=True, capture_output=True
    )


def merge_wavs(wav_files: list[Path], output: Path):
    list_file = TMP_DIR / "concat_list.txt"
    list_file.write_text("\n".join(f"file '{f}'" for f in wav_files))
    subprocess.run(
        ["ffmpeg", "-f", "concat", "-safe", "0", "-i", str(list_file),
         "-ar", "44100", "-ac", "1", str(output), "-y"],
        check=True, capture_output=True
    )


def get_duration(path: Path) -> float:
    result = subprocess.run(
        ["ffprobe", "-v", "quiet", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, check=True
    )
    return float(result.stdout.strip())


def make_intro(music: Path, dst: Path):
    """播放完整配乐，末尾淡出。"""
    duration = get_duration(music)
    subprocess.run(
        ["ffmpeg", "-i", str(music),
         "-af", f"afade=t=out:st={duration - INTRO_FADE_OUT}:d={INTRO_FADE_OUT}",
         "-ar", "44100", "-ac", "1", str(dst), "-y"],
        check=True, capture_output=True
    )


def make_outro(music: Path, dst: Path):
    """播放完整配乐，开头淡入。"""
    subprocess.run(
        ["ffmpeg", "-i", str(music),
         "-af", f"afade=t=in:st=0:d={OUTRO_FADE_IN}",
         "-ar", "44100", "-ac", "1", str(dst), "-y"],
        check=True, capture_output=True
    )


def main():
    parser = argparse.ArgumentParser(description="拼接播客音频片段，可选加配乐")
    parser.add_argument("audio_dir", help="包含所有音频片段的目录")
    parser.add_argument("output", help="输出 mp3 文件路径")
    parser.add_argument("--music", help="配乐文件路径（可选）", default=None)
    args = parser.parse_args()

    audio_dir = Path(args.audio_dir)
    output = Path(args.output)
    music = Path(args.music) if args.music else None

    if not audio_dir.exists():
        print(f"错误：音频目录不存在：{audio_dir}")
        sys.exit(1)

    TMP_DIR.mkdir(exist_ok=True)
    output.parent.mkdir(parents=True, exist_ok=True)

    all_files = sorted(
        [f for f in audio_dir.iterdir() if f.suffix in (".mp3", ".m4a", ".wav")],
        key=lambda f: int("".join(filter(str.isdigit, f.stem)) or "0")
    )

    if not all_files:
        print(f"错误：{audio_dir} 中未找到音频文件（.mp3 / .m4a / .wav）")
        sys.exit(1)

    print(f"共 {len(all_files)} 个片段，开始转换...")
    wav_files = []
    for f in all_files:
        wav = TMP_DIR / f"{f.stem}.wav"
        print(f"  转换: {f.name}")
        convert_to_wav(f, wav)
        wav_files.append(wav)

    if music and music.exists():
        print("\n生成配乐片段...")
        intro_wav = TMP_DIR / "music_intro.wav"
        outro_wav = TMP_DIR / "music_outro.wav"
        make_intro(music, intro_wav)
        make_outro(music, outro_wav)
        wav_files = [intro_wav] + wav_files + [outro_wav]
        print("  ✓ 开场配乐（末尾淡出）")
        print("  ✓ 结尾配乐（开头淡入）")
    elif music:
        print(f"\n⚠ 未找到配乐文件 {music}，跳过")
    else:
        print("\n未指定配乐，跳过")

    print(f"\n拼接中...")
    tmp_output = TMP_DIR / "merged.wav"
    merge_wavs(wav_files, tmp_output)

    subprocess.run(
        ["ffmpeg", "-i", str(tmp_output), "-codec:a", "libmp3lame", "-qscale:a", "2",
         str(output), "-y"],
        check=True, capture_output=True
    )

    duration = get_duration(output)
    minutes, seconds = divmod(int(duration), 60)
    print(f"\n✓ 完成：{output}")
    print(f"  时长：{minutes}分{seconds}秒")


if __name__ == "__main__":
    main()
