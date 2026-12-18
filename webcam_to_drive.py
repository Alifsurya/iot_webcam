import time
from datetime import datetime
from pathlib import Path

import cv2
from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload


# ==========================================
# KONFIGURASI PROGRAM
# ==========================================

BASE_DIR = Path(__file__).resolve().parent
PHOTO_DIR = BASE_DIR / "hasil_foto"
CREDENTIALS = BASE_DIR / "credentials.json"
TOKEN = BASE_DIR / "token.json"

SCOPES = ["https://www.googleapis.com/auth/drive.file"]
INTERVAL = 300  # 5 menit
CAMERA_INDEX = 0  # Webcam utama


# ==========================================
# AUTENTIKASI GOOGLE DRIVE
# ==========================================

def login_google_drive():
    creds = None

    if TOKEN.exists():
        creds = Credentials.from_authorized_user_file(
            str(TOKEN), SCOPES
        )

    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
        except RefreshError:
            creds = None

    if not creds or not creds.valid:
        if not CREDENTIALS.exists():
            raise FileNotFoundError(
                "File credentials.json tidak ditemukan."
            )

        flow = InstalledAppFlow.from_client_secrets_file(
            str(CREDENTIALS), SCOPES
        )

        creds = flow.run_local_server(port=0)

    TOKEN.write_text(
        creds.to_json(),
        encoding="utf-8"
    )

    return build("drive", "v3", credentials=creds)


# ==========================================
# MEMBUAT FOLDER GOOGLE DRIVE
# ==========================================

def buat_folder(drive):
    nama_folder = "Hasil Webcam IoT"

    hasil = drive.files().list(
        q=(
            f"name = '{nama_folder}' and "
            "mimeType = 'application/vnd.google-apps.folder' "
            "and trashed = false and 'root' in parents"
        ),
        fields="files(id, name)"
    ).execute()

    folders = hasil.get("files", [])

    # Menggunakan folder jika sudah tersedia
    if folders:
        return folders[0]["id"]

    # Membuat folder jika belum tersedia
    metadata = {
        "name": nama_folder,
        "mimeType": "application/vnd.google-apps.folder"
    }

    folder = drive.files().create(
        body=metadata,
        fields="id"
    ).execute()

    return folder["id"]


# ==========================================
# MENGAMBIL GAMBAR WEBCAM
# ==========================================

def ambil_foto():
    kamera = cv2.VideoCapture(CAMERA_INDEX)

    try:
        if not kamera.isOpened():
            raise RuntimeError(
                "Webcam tidak dapat dibuka."
            )

        time.sleep(1)

        berhasil, gambar = kamera.read()

        if not berhasil or gambar is None:
            raise RuntimeError(
                "Gagal mengambil gambar dari webcam."
            )

        waktu = datetime.now().strftime(
            "%Y-%m-%d_%H-%M-%S_%f"
        )

        lokasi = PHOTO_DIR / f"webcam_{waktu}.jpg"

        if not cv2.imwrite(str(lokasi), gambar):
            raise OSError("Gagal menyimpan foto.")

        return lokasi

    finally:
        kamera.release()


# ==========================================
# UPLOAD FOTO KE GOOGLE DRIVE
# ==========================================

def upload_foto(drive, lokasi, folder_id):
    metadata = {
        "name": lokasi.name,
        "parents": [folder_id]
    }

    media = MediaFileUpload(
        str(lokasi),
        mimetype="image/jpeg"
    )

    file = drive.files().create(
        body=metadata,
        media_body=media,
        fields="id"
    ).execute()

    return file["id"]


# ==========================================
# PROGRAM UTAMA
# ==========================================

def main():
    PHOTO_DIR.mkdir(exist_ok=True)

    drive = login_google_drive()
    folder_id = buat_folder(drive)

    print("====================================")
    print("PROGRAM WEBCAM TO GOOGLE DRIVE")
    print("====================================")
    print("Folder Drive: Hasil Webcam IoT")
    print(f"Interval: {INTERVAL} detik")
    print("Tekan Ctrl+C untuk menghentikan program.")
    print("====================================")

    jadwal = time.monotonic()

    while True:
        try:
            lokasi = ambil_foto()

            print(f"\nFoto tersimpan: {lokasi.name}")

            file_id = upload_foto(
                drive, lokasi, folder_id
            )

            print("Upload berhasil!")
            print(f"ID Google Drive: {file_id}")

        except Exception as error:
            print(f"Proses gagal: {error}")

        jadwal += INTERVAL

        while jadwal <= time.monotonic():
            jadwal += INTERVAL

        print("Menunggu jadwal pengambilan berikutnya...")

        time.sleep(
            max(0, jadwal - time.monotonic())
        )


# ==========================================
# MENJALANKAN PROGRAM
# ==========================================

if __name__ == "__main__":
    try:
        main()

    except KeyboardInterrupt:
        print("\nProgram dihentikan.")

    except Exception as error:
        print(f"Program tidak dapat dijalankan: {error}")