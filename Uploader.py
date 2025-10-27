import subprocess
import time
from pathlib import Path
import shutil

# === CONFIGURATION ===
UPLOAD_DIR = Path("/mnt/apps/Uploader/upload_queue")
DONE_DIR = Path("/mnt/apps/Uploader/upload_done")
REMOTE_NAME = "remote1"         # Your rclone remote name (from `rclone config`)
REMOTE_PATH = "/mnt/storage"          # Remote SFTP path
RETRY_LIMIT = 5                  # Max attempts per file
SLEEP_BETWEEN_FILES = 2          # Seconds between uploads
SLEEP_IDLE = 5                   # Idle time when no files

def ensure_dirs():
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    DONE_DIR.mkdir(parents=True, exist_ok=True)

def upload_file(file_path: Path) -> bool:
    remote_temp_name = f"{file_path.name}.tmp"
    remote_temp_path = f"{REMOTE_NAME}:{REMOTE_PATH}/{remote_temp_name}"
    remote_final_path = f"{REMOTE_NAME}:{REMOTE_PATH}/{file_path.name}"

    print(f"\n[INFO] Uploading {file_path.name} ? {remote_temp_name}")
    for attempt in range(1, RETRY_LIMIT + 1):
        result = subprocess.run([
            "rclone", "copyto",
            str(file_path),
            remote_temp_path,
            "--transfers", "1",
            "--retries", "10",
            "--low-level-retries", "20",
            "--sftp-disable-hashcheck"  # disable hash check for SFTP
        ])
        if result.returncode == 0:
            print(f"[SUCCESS] Uploaded temp: {remote_temp_name}")
            break
        else:
            print(f"[RETRY {attempt}] Failed to upload {file_path.name}")
            time.sleep(10)
    else:
        print(f"[ERROR] Failed after {RETRY_LIMIT} attempts: {file_path.name}")
        return False

    # Rename temp file ? final name on the server
    print(f"[INFO] Renaming on server: {remote_temp_name} ? {file_path.name}")
    result = subprocess.run([
        "rclone", "moveto",
        remote_temp_path,
        remote_final_path,
    ])
    if result.returncode != 0:
        print(f"[ERROR] Rename failed on server for {file_path.name}")
        return False

    print(f"[DONE] {file_path.name} successfully uploaded and renamed")
    return True

def main():
    ensure_dirs()
    print("[START] Rclone SFTP Uploader Running...")
    while True:
        print("Checking for files")
        files = sorted(UPLOAD_DIR.glob("*"))
        for file_path in files:
            if file_path.is_file():
                success = upload_file(file_path)
                if success:
                    # Move file to 'done' folder
                    shutil.move(str(file_path), DONE_DIR / file_path.name)
                time.sleep(SLEEP_BETWEEN_FILES)
        time.sleep(SLEEP_IDLE)

if __name__ == "__main__":
    main()
