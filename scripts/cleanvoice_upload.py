"""
cleanvoice_upload.py
用 Cleanvoice API 对播客音频做粗剪（去口癖、停顿、噪音）。

用法:
  python scripts/cleanvoice_upload.py <输入文件> <输出文件>
  python scripts/cleanvoice_upload.py drafts/EP02_raw.mp3 drafts/EP02_clean.mp3
"""

import os
import sys
import time
import requests
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")

API_KEY = os.getenv("CLEANVOICE_API_KEY")
BASE_URL = "https://api.cleanvoice.ai/v2"
HEADERS = {"X-API-Key": API_KEY}
POLL_INTERVAL = 15  # 秒


def upload_file(local_path: Path) -> str:
    """上传文件到 Cleanvoice，返回文件 URL。"""
    print(f"上传文件：{local_path.name} ({local_path.stat().st_size // 1024} KB)")
    r = requests.post(
        f"{BASE_URL}/upload",
        params={"filename": local_path.name},
        headers=HEADERS,
    )
    r.raise_for_status()
    signed_url = r.json()["signedUrl"]
    file_url = signed_url.split("?")[0]  # 去掉签名参数，作为 mediaUrl

    with open(local_path, "rb") as f:
        put_r = requests.put(signed_url, data=f)
    put_r.raise_for_status()
    print("上传完成")
    return file_url


def submit_job(media_url: str) -> str:
    """提交处理任务，返回 job ID。"""
    payload = {
        "input": {
            "files": [media_url],
            "config": None,
            "template_id": 108258,  # "Clean All & Enhance (Studio Sound)" 自定义模版
        },
    }
    r = requests.post(f"{BASE_URL}/edits", json=payload, headers=HEADERS)
    if not r.ok:
        print(f"submit_job 失败 {r.status_code}: {r.text}")
    r.raise_for_status()
    job_id = r.json()["id"]
    print(f"任务已提交，ID：{job_id}")
    return job_id


def poll_until_done(job_id: str) -> str:
    """轮询直到任务完成，返回下载 URL。"""
    print("等待 Cleanvoice 处理", end="", flush=True)
    while True:
        r = requests.get(f"{BASE_URL}/edits/{job_id}", headers=HEADERS)
        r.raise_for_status()
        data = r.json()
        status = data.get("status")
        if status == "SUCCESS":
            print(" 完成")
            return data["result"]["download_url"]
        elif status in ("FAILED", "ERROR"):
            print()
            raise RuntimeError(f"Cleanvoice 处理失败：{data}")
        print(".", end="", flush=True)
        time.sleep(POLL_INTERVAL)


def download_result(download_url: str, output_path: Path):
    """下载处理后的文件。"""
    print(f"下载结果到：{output_path}")
    r = requests.get(download_url, stream=True)
    r.raise_for_status()
    with open(output_path, "wb") as f:
        for chunk in r.iter_content(chunk_size=8192):
            f.write(chunk)
    size_mb = output_path.stat().st_size / 1024 / 1024
    print(f"下载完成，{size_mb:.1f} MB")


def main():
    if not API_KEY:
        print("错误：未找到 CLEANVOICE_API_KEY，请检查 scripts/.env")
        sys.exit(1)

    if len(sys.argv) != 3:
        print("用法：python scripts/cleanvoice_upload.py <输入文件> <输出文件>")
        sys.exit(1)

    input_path = Path(sys.argv[1])
    output_path = Path(sys.argv[2])

    if not input_path.exists():
        print(f"错误：输入文件不存在：{input_path}")
        sys.exit(1)

    file_url = upload_file(input_path)
    job_id = submit_job(file_url)
    download_url = poll_until_done(job_id)
    download_result(download_url, output_path)

    print(f"\n粗剪完成 → {output_path}")
    print("请试听后决定是否需要精剪，告知具体时间段（M:SS-M:SS）或说「不需要精剪」继续加配乐。")


if __name__ == "__main__":
    main()
