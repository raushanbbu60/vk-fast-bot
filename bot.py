import os
import time
import subprocess
import requests
import yt_dlp

BOT_TOKEN = os.environ["BOT_TOKEN"]
CHAT_ID = os.environ["CHAT_ID"]
VK_COOKIES = os.environ.get("VK_COOKIES", "")
CHANNEL_URLS = [
    "https://vk.com",
    "https://vk.com"
]
STATE_FILE = "last_id.txt"
COOKIE_FILE = "cookies.txt"

# GitHub Secret से cookies.txt फाइल बनाना
if VK_COOKIES:
    with open(COOKIE_FILE, "w", encoding="utf-8") as cf:
        cf.write(VK_COOKIES)

def get_last_id():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r") as f:
            return f.read().strip()
    return ""

def save_last_id(vid_id):
    with open(STATE_FILE, "w") as f:
        f.write(str(vid_id))

def auto_edit_video(input_path, output_path):
    cmd = [
        "ffmpeg", "-y", "-i", input_path,
        "-vf", "crop=iw*0.97:ih*0.97,scale=iw:ih,setpts=0.98*PTS,eq=brightness=0.01:contrast=1.02",
        "-af", "atempo=1.02",
        "-map_metadata", "-1",
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "23",
        "-c:a", "aac", "-b:a", "128k",
        output_path
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def get_latest_video():
    ydl_opts = {
        "playlistend": 2,
        "extract_flat": True,
        "quiet": True,
        "ignoreerrors": True
    }
    if os.path.exists(COOKIE_FILE):
        ydl_opts["cookiefile"] = COOKIE_FILE

    for url in CHANNEL_URLS:
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
                if not info:
                    continue
                entries = list(info.get("entries", []))
                for item in entries:
                    if item and item.get("id"):
                        vid_id = str(item.get("id"))
                        vid_url = item.get("url") or f"https://vk.com{vid_id}"
                        title = item.get("title") or "New Video"
                        return vid_id, vid_url, title
        except Exception as e:
            print(f"Check error on {url}: {e}", flush=True)
    return None, None, None

def check_and_send():
    print("Scanning VK with cookies...", flush=True)
    vid_id, vid_url, title = get_latest_video()
    if not vid_id:
        print("No video found in this scan.", flush=True)
        return

    last_id = get_last_id()
    if vid_id != last_id:
        print(f"New video found: {vid_id} | Downloading...", flush=True)
        raw_file = "raw_video.mp4"
        edited_file = "edited_video.mp4"

        dl_opts = {
            "format": "best[ext=mp4]/best",
            "outtmpl": raw_file,
            "quiet": True
        }
        if os.path.exists(COOKIE_FILE):
            dl_opts["cookiefile"] = COOKIE_FILE

        with yt_dlp.YoutubeDL(dl_opts) as ydl:
            ydl.download([vid_url])

        if os.path.exists(raw_file):
            print("Editing video...", flush=True)
            auto_edit_video(raw_file, edited_file)
            final_file = edited_file if os.path.exists(edited_file) else raw_file

            print("Sending to Telegram...", flush=True)
            tg_url = f"https://telegram.org{BOT_TOKEN}/sendVideo"
            with open(final_file, "rb") as vf:
                res = requests.post(
                    tg_url,
                    data={"chat_id": CHAT_ID, "caption": title[:900]},
                    files={"video": vf},
                    timeout=90
                ).json()
            print("Telegram Sent:", res.get("ok"), flush=True)

            if os.path.exists(raw_file):
                os.remove(raw_file)
            if os.path.exists(edited_file):
                os.remove(edited_file)

            if res.get("ok"):
                save_last_id(vid_id)

def main():
    end_time = time.time() + 3300
    while time.time() < end_time:
        try:
            check_and_send()
        except Exception as e:
            print("Loop Error:", e, flush=True)
        time.sleep(30)

main()
