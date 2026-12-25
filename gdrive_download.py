
import hashlib
from pathlib import Path

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload

# Konfigurasi
BASE_DIR = Path(__file__).resolve().parent
TOKEN = BASE_DIR / "token.json"
DOWNLOAD_DIR = BASE_DIR / "hasil_download"

SCOPES = ["https://www.googleapis.com/auth/drive.file"]
FOLDER_NAME = "Hasil Webcam IoT"


# Autentikasi Google Drive
def autentikasi():
    creds = Credentials.from_authorized_user_file(
        str(TOKEN), SCOPES
    )
    return build("drive", "v3", credentials=creds)


# Mengambil daftar file, termasuk halaman berikutnya
def daftar_file(drive, query):
    page_token = None

    while True:
        hasil = drive.files().list(
            q=query,
            fields="nextPageToken, files(id,name,mimeType,md5Checksum)",
            pageSize=1000,
            pageToken=page_token
        ).execute()

        yield from hasil.get("files", [])

        page_token = hasil.get("nextPageToken")
        if not page_token:
            break


# Mencari folder Google Drive
def cari_folder(drive):
    query = (
        f"name = '{FOLDER_NAME}' and "
        "mimeType = 'application/vnd.google-apps.folder' "
        "and trashed = false"
    )

    folders = list(daftar_file(drive, query))

    if not folders:
        raise RuntimeError("Folder Google Drive tidak ditemukan.")

    if len(folders) > 1:
        raise RuntimeError("Terdapat lebih dari satu folder dengan nama sama.")

    return folders[0]["id"]


# Mengecek apakah file sudah diunduh
def file_sama(lokasi, checksum):
    if not lokasi.is_file() or not checksum:
        return False

    md5 = hashlib.md5()

    with lokasi.open("rb") as file:
        for chunk in iter(lambda: file.read(65536), b""):
            md5.update(chunk)

    return md5.hexdigest() == checksum


# Mengunduh file
def download_file(drive, data):
    lokasi = DOWNLOAD_DIR / Path(data["name"]).name
    checksum = data.get("md5Checksum")

    if file_sama(lokasi, checksum):
        print(f"[DILEWATI] {data['name']}")
        return False

    if lokasi.exists():
        lokasi = lokasi.with_name(
            f"{lokasi.stem}_{data['id']}{lokasi.suffix}"
        )

        if file_sama(lokasi, checksum):
            print(f"[DILEWATI] {data['name']}")
            return False

    request = drive.files().get_media(fileId=data["id"])
    sementara = lokasi.with_name(lokasi.name + ".part")

    with sementara.open("wb") as file:
        downloader = MediaIoBaseDownload(file, request)
        selesai = False

        while not selesai:
            status, selesai = downloader.next_chunk(num_retries=3)

            if status:
                print(
                    f"{data['name']}: "
                    f"{int(status.progress() * 100)}%"
                )

    sementara.replace(lokasi)
    print(f"[BERHASIL] {lokasi.name}")

    return True


# Program utama
def main():
    DOWNLOAD_DIR.mkdir(exist_ok=True)

    drive = autentikasi()
    folder_id = cari_folder(drive)

    print("=" * 45)
    print("GOOGLE DRIVE WEBCAM DOWNLOADER")
    print("=" * 45)
    print(f"Folder Drive: {FOLDER_NAME}")
    print(f"Penyimpanan: {DOWNLOAD_DIR}")

    query = f"'{folder_id}' in parents and trashed = false"

    files = [
        file for file in daftar_file(drive, query)
        if file["mimeType"].startswith("image/")
    ]

    berhasil = 0
    dilewati = 0
    gagal = 0

    print(f"Total gambar ditemukan: {len(files)}\n")

    for file in files:
        try:
            if download_file(drive, file):
                berhasil += 1
            else:
                dilewati += 1

        except Exception as error:
            gagal += 1
            print(f"[GAGAL] {file['name']}: {error}")

    print("\n" + "=" * 45)
    print("RINGKASAN DOWNLOAD")
    print(f"Berhasil : {berhasil}")
    print(f"Dilewati : {dilewati}")
    print(f"Gagal    : {gagal}")
    print("=" * 45)

    return 1 if gagal else 0


if __name__ == "__main__":
    raise SystemExit(main())
