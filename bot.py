import os
import re
import time
import subprocess
import requests
import yt_dlp

BOT_TOKEN = os.environ["BOT_TOKEN"]
CHAT_ID = os.environ["CHAT_ID"]
VK_COOKIES = os.environ.get("VK_COOKIES", "")
PAGE_URL = "https://vk.ru"
STATE_FILE = "last_id.txt"
COOKIE_FILE = "cookies.txt"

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

def find_latest_video_id():
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7"
    }
    res = requests.get(PAGE_URL, headers=headers, timeout=15)
    # vk.ru के HTML से सीधे video-owner_id_video_id ढूंढना
    matches = re.findall(r'video(-\d+_\d+)', res.text)
    if matches:
        return matches[0]
    return None

def check_and_send():
    print("Checking vk.ru page...", flush=True)
    vid_id = find_latest_video_id()
    if not vid_id:
        print("Could not extract video ID from vk.ru", flush=True)
        return

    print(f"Latest video ID on page: {vid_id}", flush=True)
    last_id = get_last_id()

    if vid_id != last_id:
        vid_url = f"https://vk.ru{vid_id}"
        print(f"Downloading {vid_url}...", flush=True)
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
                    data={"chat_id": CHAT_ID, "caption": f"New Video: {vid_url}"},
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
            print("Error:", e, flush=True)
        time.sleep(30)

main()
