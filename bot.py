import os
import time
import subprocess
import requests
import yt_dlp

VK_TOKEN = os.environ["VK_TOKEN"]
BOT_TOKEN = os.environ["BOT_TOKEN"]
CHAT_ID = os.environ["CHAT_ID"]
DOMAIN = "gotovimsdavoi"
STATE_FILE = "last_id.txt"

def get_last_id():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r") as f:
            val = f.read().strip()
            if val.isdigit():
                return int(val)
    return 0

def save_last_id(post_id):
    with open(STATE_FILE, "w") as f:
        f.write(str(post_id))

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

def check_and_send():
    print("Checking VK page...", flush=True)
    url = "https://vk.com"
    params = {
        "domain": DOMAIN,
        "count": 3,
        "access_token": VK_TOKEN,
        "v": "5.199"
    }
    res = requests.get(url, params=params, timeout=15).json()
    
    if "error" in res:
        print("VK API Error:", res["error"], flush=True)
        return

    items = res.get("response", {}).get("items", [])
    print(f"Found {len(items)} posts", flush=True)
    
    last_id = get_last_id()
    
    if last_id == 0 and items:
        valid_ids = [p["id"] for p in items if not p.get("is_pinned")]
        if valid_ids:
            last_id = min(valid_ids) - 1

    new_max_id = last_id

    for post in reversed(items):
        if post.get("is_pinned"):
            continue
        post_id = post["id"]
        if post_id > last_id:
            attachments = post.get("attachments", [])
            has_video = any(att["type"] == "video" for att in attachments)
            print(f"Post {post_id} | has_video={has_video}", flush=True)
            
            if has_video:
                post_url = f"https://vk.com{post['owner_id']}_{post_id}"
                raw_file = f"raw_{post_id}.mp4"
                edited_file = f"edited_{post_id}.mp4"
                
                print(f"Downloading {post_url}...", flush=True)
                ydl_opts = {
                    "format": "best[ext=mp4]/best",
                    "outtmpl": raw_file,
                }
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    ydl.download([post_url])
                
                if os.path.exists(raw_file):
                    print("Editing video...", flush=True)
                    auto_edit_video(raw_file, edited_file)
                    final_file = edited_file if os.path.exists(edited_file) else raw_file
                    
                    print("Sending to Telegram...", flush=True)
                    caption = post.get("text", "")[:900] or "New Edited Video"
                    tg_url = f"https://telegram.org{BOT_TOKEN}/sendVideo"
                    with open(final_file, "rb") as vf:
                        tg_res = requests.post(
                            tg_url,
                            data={"chat_id": CHAT_ID, "caption": caption},
                            files={"video": vf},
                            timeout=60
                        ).json()
                    print("Telegram response:", tg_res.get("ok"), flush=True)
                    if os.path.exists(raw_file):
                        os.remove(raw_file)
                    if os.path.exists(edited_file):
                        os.remove(edited_file)
            
            if post_id > new_max_id:
                new_max_id = post_id

    if new_max_id > last_id:
        save_last_id(new_max_id)

def main():
    end_time = time.time() + 3300
    while time.time() < end_time:
        try:
            check_and_send()
        except Exception as e:
            print("Error:", e, flush=True)
        time.sleep(30)

main()
