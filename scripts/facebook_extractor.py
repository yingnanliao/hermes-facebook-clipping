# -*- coding: utf-8 -*-
"""
Facebook 影音解析與多模態萃取核心腳本 (facebook_extractor.py)
專為 AI Agent 自動化影音知識萃取設計：
1. 免登入解析公開 Facebook Reels / Watch 影片與分享短鏈（yt-dlp 核心）。
2. 高清 MP4 下載、輕量 MP3 音軌分離與每隔 N 秒抽取關鍵影格。
3. 字幕條垂直拼接技術 (Composite Subtitle Tiling)：
   - 以 1 fps 裁切底部字幕區域（500px 寬 × 90px 高）。
   - 每 25 條拼接成一張緊湊長圖（約 500x2250 ≈ 1.13MP，安全低於常見 5.2MP 視覺上限）。
   - 讓多模態 Agent 直接讀圖取得 100% 精準字幕與畫面文字，避免純語音轉錄之同音錯字與 BGM 干擾。
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from typing import Any, Dict, List

if sys.stdout:
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass
if sys.stderr:
    try:
        sys.stderr.reconfigure(encoding='utf-8')
    except Exception:
        pass

try:
    import yt_dlp
except ImportError:
    yt_dlp = None

try:
    from PIL import Image
except ImportError:
    Image = None


def check_environment() -> Dict[str, Any]:
    """檢查 Python 與系統依賴是否齊備"""
    yt_dlp_cli = shutil.which('yt-dlp')
    ffmpeg_cli = shutil.which('ffmpeg')
    return {
        'python_version': sys.version.split()[0],
        'yt_dlp_module': yt_dlp is not None,
        'yt_dlp_cli': yt_dlp_cli is not None,
        'pillow': Image is not None,
        'ffmpeg': ffmpeg_cli is not None,
        'ready': (yt_dlp is not None or yt_dlp_cli is not None) and (Image is not None) and (ffmpeg_cli is not None),
    }


def sanitize_filename(name: str) -> str:
    """去除檔名非法字元"""
    return re.sub(r'[\\/*?:"<>|]', '_', name).strip()


def extract_metadata(url: str) -> Dict[str, Any]:
    """解析 Facebook 影片中繼資料"""
    ydl_opts = {
        'quiet': True,
        'no_warnings': True,
        'extract_flat': False,
    }
    if yt_dlp:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
    else:
        cmd = ['yt-dlp', '--dump-json', url]
        res = subprocess.run(cmd, capture_output=True, text=True, check=True)
        info = json.loads(res.stdout)

    title = info.get('title') or info.get('fulltitle') or 'Facebook Video'
    clean_title = re.sub(r'^.*?reactions\s*\|\s*', '', title, flags=re.IGNORECASE)
    clean_title = re.sub(r'^.*?views\s*\|\s*', '', clean_title, flags=re.IGNORECASE)
    clean_title = clean_title.strip() or title

    short_title = clean_title.split('#')[0].split('|')[0].strip() or clean_title

    author = info.get('uploader') or info.get('channel') or ''
    if not author and '|' in clean_title:
        parts = clean_title.split('|')
        if len(parts) > 1:
            author = parts[-1].strip()

    return {
        'id': info.get('id', ''),
        'full_title': title,
        'clean_title': clean_title,
        'short_title': short_title,
        'author': author,
        'upload_date': info.get('upload_date', ''),
        'duration': info.get('duration', 0),
        'duration_string': info.get('duration_string', ''),
        'webpage_url': info.get('webpage_url', url),
        'original_url': url,
        'thumbnail': info.get('thumbnail', ''),
        'description': info.get('description', ''),
    }


def download_video(url: str, output_path: str) -> str:
    """下載最佳畫質 MP4 影片"""
    ydl_opts = {
        'format': 'bestvideo+bestaudio/best',
        'outtmpl': output_path,
        'merge_output_format': 'mp4',
        'quiet': True,
        'no_warnings': True,
    }
    if yt_dlp:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])
    else:
        cmd = ['yt-dlp', '-o', output_path, url]
        subprocess.run(cmd, check=True)
    return output_path


def download_audio(url: str, output_path: str) -> str:
    """提取輕量 MP3 音軌"""
    base_name, _ = os.path.splitext(output_path)
    final_mp3 = f"{base_name}.mp3"
    ydl_opts = {
        'format': 'bestaudio/best',
        'outtmpl': f"{base_name}.%(ext)s",
        'postprocessors': [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'mp3',
            'preferredquality': '128',
        }],
        'quiet': True,
        'no_warnings': True,
    }
    if yt_dlp:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])
    else:
        cmd = ['yt-dlp', '-x', '--audio-format', 'mp3', '-o', f"{base_name}.%(ext)s", url]
        subprocess.run(cmd, check=True)
    return final_mp3


def extract_frames(video_path: str, output_dir: str, interval_sec: int = 4) -> List[str]:
    """依時間間隔抽取畫面關鍵格"""
    os.makedirs(output_dir, exist_ok=True)
    out_pattern = os.path.join(output_dir, 'frame_%03d.jpg')
    cmd = [
        'ffmpeg', '-y', '-i', video_path,
        '-vf', f'fps=1/{interval_sec}',
        '-q:v', '2',
        out_pattern
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return sorted([os.path.join(output_dir, f) for f in os.listdir(output_dir) if f.startswith('frame_')])


def extract_subtitle_composites(
    video_path: str,
    output_dir: str,
    crop_bottom_ratio: float = 0.25,
    max_strips_per_comp: int = 25
) -> List[str]:
    """
    1 fps 裁切底部字幕區域並垂直拼接為長圖（每張最多 25 條）。
    """
    if Image is None:
        raise RuntimeError("Pillow is required for subtitle compositing. Run: pip install -r requirements.txt")

    temp_subs_dir = os.path.join(output_dir, '_raw_subs')
    os.makedirs(temp_subs_dir, exist_ok=True)

    sub_pattern = os.path.join(temp_subs_dir, 'sub_%03d.jpg')
    cmd = [
        'ffmpeg', '-y', '-i', video_path,
        '-vf', f'fps=1,crop=iw:ih*{crop_bottom_ratio}:0:ih*{1.0 - crop_bottom_ratio - 0.05}',
        '-q:v', '2',
        sub_pattern
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    raw_files = sorted([os.path.join(temp_subs_dir, f) for f in os.listdir(temp_subs_dir) if f.endswith('.jpg')])
    if not raw_files:
        return []

    cropped_strips = []
    target_width = 500
    target_height = 90

    for fpath in raw_files:
        try:
            with Image.open(fpath) as img:
                w, h = img.size
                margin_x = int(w * 0.04)
                margin_y = int(h * 0.10)
                box = (margin_x, margin_y, w - margin_x, h - margin_y)
                c_img = img.crop(box).resize((target_width, target_height), Image.Resampling.LANCZOS)
                cropped_strips.append(c_img)
        except Exception:
            continue

    composite_paths = []
    for chunk_idx, i in enumerate(range(0, len(cropped_strips), max_strips_per_comp)):
        chunk = cropped_strips[i:i + max_strips_per_comp]
        comp_height = len(chunk) * target_height
        comp = Image.new('RGB', (target_width, comp_height), color=(0, 0, 0))
        for r_idx, s_img in enumerate(chunk):
            comp.paste(s_img, (0, r_idx * target_height))

        out_comp_path = os.path.join(output_dir, f'sub_comp_{chunk_idx + 1}.jpg')
        comp.save(out_comp_path, quality=85)
        composite_paths.append(out_comp_path)

    for f in raw_files:
        try:
            os.remove(f)
        except OSError:
            pass
    try:
        os.rmdir(temp_subs_dir)
    except OSError:
        pass

    return composite_paths


def main():
    parser = argparse.ArgumentParser(description="Facebook 影音解析與多模態萃取器")
    parser.add_argument('url', nargs='?', help="Facebook 影片或短影音分享網址")
    parser.add_argument('--check-env', action='store_true', help="檢查 yt-dlp / Pillow / ffmpeg 相依環境並結束")
    parser.add_argument('--json-only', action='store_true', help="僅輸出中繼資料 JSON，不下載檔案")
    parser.add_argument('--download-video', action='store_true', help="下載最佳畫質 MP4 影片")
    parser.add_argument('--download-audio', action='store_true', help="分離並下載 MP3 音軌")
    parser.add_argument('--extract-frames', type=int, default=0, help="每隔 N 秒抽取關鍵畫面（0 為不抽幀）")
    parser.add_argument('--extract-subs', action='store_true', help="提取字幕長條拼圖（供多模態 Agent 高速閱讀逐字稿）")
    parser.add_argument('--output-dir', default='fb_output', help="輸出暫存資料夾路徑（建議放在 Vault 外部暫存區）")

    args = parser.parse_args()

    if args.check_env:
        status = check_environment()
        print(json.dumps(status, ensure_ascii=False, indent=2))
        sys.exit(0 if status['ready'] else 1)

    if not args.url:
        parser.error("請提供 Facebook 影片網址，或使用 --check-env 檢查環境。")

    meta = extract_metadata(args.url)

    if args.json_only:
        print(json.dumps(meta, ensure_ascii=False, indent=2))
        return

    os.makedirs(args.output_dir, exist_ok=True)
    video_id = meta.get('id') or 'video'
    video_path = os.path.join(args.output_dir, f"{video_id}.mp4")
    audio_path = os.path.join(args.output_dir, f"{video_id}.mp3")

    result = {'metadata': meta, 'artifacts': {}}
    need_video = args.download_video or (args.extract_frames > 0) or args.extract_subs

    if need_video:
        print(f"[+] 下載影片至: {video_path}", file=sys.stderr)
        download_video(args.url, video_path)
        result['artifacts']['video'] = video_path

    if args.download_audio:
        print(f"[+] 提取音訊至: {audio_path}", file=sys.stderr)
        download_audio(args.url, audio_path)
        result['artifacts']['audio'] = audio_path

    if args.extract_frames > 0 and os.path.exists(video_path):
        frames_dir = os.path.join(args.output_dir, 'frames')
        print(f"[+] 抽取畫面關鍵幀 (每 {args.extract_frames} 秒)...", file=sys.stderr)
        frames = extract_frames(video_path, frames_dir, interval_sec=args.extract_frames)
        result['artifacts']['frames'] = frames
        result['artifacts']['frames_count'] = len(frames)

    if args.extract_subs and os.path.exists(video_path):
        print("[+] 垂直拼接字幕條長圖...", file=sys.stderr)
        subs = extract_subtitle_composites(video_path, args.output_dir)
        result['artifacts']['subtitle_composites'] = subs

    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
