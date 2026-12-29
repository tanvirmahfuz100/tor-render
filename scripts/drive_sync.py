#!/usr/bin/env python3
"""Sync TOR episode files with Google Drive using a service account (GDRIVE_SA_JSON).

pull --folder-id ID --out DIR [--root-folder-id ID] [--skip NAME] [--no-bgm]
push --folder-id ID --files A B C
"""
import argparse, json, mimetypes, os, re, sys
from urllib.parse import parse_qs, urlsplit

from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload, MediaIoBaseDownload

ALL = {'supportsAllDrives': True}


def parse_folder_id(value):
    value = value.strip()
    if not value:
        raise argparse.ArgumentTypeError('folder ID must not be empty')
    if '://' in value:
        url = urlsplit(value)
        if url.scheme not in ('http', 'https') or url.hostname != 'drive.google.com':
            raise argparse.ArgumentTypeError('folder must be a Drive folder ID or URL')
        match = re.fullmatch(r'/drive/(?:u/\d+/)?folders/([^/?]+)/?', url.path)
        if match:
            value = match.group(1)
        elif url.path == '/open':
            folder_ids = parse_qs(url.query).get('id', [])
            if len(folder_ids) != 1:
                raise argparse.ArgumentTypeError('folder must be a Drive folder ID or URL')
            value = folder_ids[0]
        else:
            raise argparse.ArgumentTypeError('folder must be a Drive folder ID or URL')
    return value


def service():
    raw = os.environ.get('GDRIVE_SA_JSON')
    if not raw:
        sys.exit('GDRIVE_SA_JSON is not set')
    creds = service_account.Credentials.from_service_account_info(
        json.loads(raw), scopes=['https://www.googleapis.com/auth/drive'])
    return build('drive', 'v3', credentials=creds, cache_discovery=False)


def listing(svc, folder_id):
    """Files directly in a folder, newest first, keyed by name."""
    files, token = {}, None
    while True:
        r = svc.files().list(
            q=f"'{folder_id}' in parents and trashed = false", orderBy='modifiedTime desc',
            fields='nextPageToken, files(id, name, mimeType)', pageSize=1000, pageToken=token,
            includeItemsFromAllDrives=True, **ALL).execute(num_retries=5)
        for f in r['files']:
            if not f['mimeType'].startswith('application/vnd.google-apps'):
                files.setdefault(f['name'], f)
        token = r.get('nextPageToken')
        if not token:
            return files


def download(svc, file, out_dir):
    name = os.path.basename(file['name'])
    if name in ('', '.', '..'):
        return
    with open(os.path.join(out_dir, name), 'wb') as fh:
        dl = MediaIoBaseDownload(fh, svc.files().get_media(fileId=file['id'], **ALL), chunksize=8 << 20)
        done = False
        while not done:
            _, done = dl.next_chunk(num_retries=5)
    print(f'pulled {name}')


def pull(svc, a):
    os.makedirs(a.out, exist_ok=True)
    files = listing(svc, a.folder_id)
    for name, f in files.items():
        if name not in a.skip and not (a.no_bgm and name == 'BGM.mp3'):
            download(svc, f, a.out)
    if a.no_bgm or 'BGM.mp3' in files:
        return
    root = a.root_folder_id
    if not root:
        meta = svc.files().get(fileId=a.folder_id, fields='parents', **ALL).execute(num_retries=5)
        root = (meta.get('parents') or [None])[0]
    bgm = listing(svc, root).get('BGM.mp3') if root else None
    if bgm:
        download(svc, bgm, a.out)
    else:
        print('WARNING no BGM.mp3 in the episode folder or the root folder (or the root is not shared)')


def push(svc, a):
    existing = listing(svc, a.folder_id)
    for path in a.files:
        name = os.path.basename(path)
        media = MediaFileUpload(path, mimetype=mimetypes.guess_type(name)[0] or 'application/octet-stream',
                                resumable=True, chunksize=8 << 20)
        if name in existing:
            req = svc.files().update(fileId=existing[name]['id'], media_body=media, **ALL)
        else:
            req = svc.files().create(body={'name': name, 'parents': [a.folder_id]}, media_body=media, **ALL)
        try:
            req.execute(num_retries=5)
        except HttpError as e:
            if 'storageQuotaExceeded' in str(e):
                sys.exit(f'{name}: the service account has no storage quota. Use a Shared Drive, or upload '
                         'an empty placeholder with this exact name from your own account first.')
            raise
        print(f'pushed {name}')


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('pull')
    p.add_argument('--folder-id', required=True, type=parse_folder_id)
    p.add_argument('--out', required=True)
    p.add_argument('--root-folder-id', default=os.environ.get('GDRIVE_ROOT_FOLDER_ID'))
    p.add_argument('--skip', action='append', default=[])
    p.add_argument('--no-bgm', action='store_true')
    q = sub.add_parser('push')
    q.add_argument('--folder-id', required=True, type=parse_folder_id)
    q.add_argument('--files', nargs='+', required=True)
    a = ap.parse_args()
    (pull if a.cmd == 'pull' else push)(service(), a)


if __name__ == '__main__':
    main()
