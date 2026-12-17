# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "google-api-python-client>=2.0",
#   "google-auth-oauthlib>=1.0",
# ]
# ///
"""Report Google Docs owned by the signed-in user outside Shared Drives."""

import argparse
import sys
from pathlib import Path

from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

SCOPE = "https://www.googleapis.com/auth/drive.metadata.readonly"
QUERY = (
    "trashed = false and 'me' in owners and "
    "mimeType = 'application/vnd.google-apps.document'"
)


def scan(service):
    documents = []
    page_token = None
    while True:
        response = service.files().list(
            q=QUERY,
            corpora="user",
            spaces="drive",
            supportsAllDrives=True,
            includeItemsFromAllDrives=True,
            pageSize=100,
            pageToken=page_token,
            fields="nextPageToken,incompleteSearch,files(id,name,webViewLink,driveId,ownedByMe,shared,modifiedTime)",
        ).execute(num_retries=3)
        if response.get("incompleteSearch"):
            raise RuntimeError("Google Drive returned an incomplete search. Try again.")
        documents.extend(
            item for item in response.get("files", [])
            if item.get("ownedByMe") and not item.get("driveId")
        )
        page_token = response.get("nextPageToken")
        if not page_token:
            break
    documents.sort(key=lambda item: item.get("modifiedTime", ""), reverse=True)
    documents.sort(key=lambda item: not item.get("shared", False))
    return documents


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("credentials", type=Path, help="Desktop OAuth client JSON file")
    args = parser.parse_args()
    try:
        flow = InstalledAppFlow.from_client_secrets_file(str(args.credentials), scopes=[SCOPE])
        credentials = flow.run_local_server(port=0)
        service = build("drive", "v3", credentials=credentials, cache_discovery=False)
        documents = scan(service)
    except (OSError, ValueError, RuntimeError, HttpError) as error:
        print(f"Scan failed: {error}", file=sys.stderr)
        return 1

    print(f"Found {len(documents)} owned Google Docs outside Shared Drives.\n")
    for document in documents:
        status = "Shared" if document.get("shared") else "Not shared"
        print(f"[{status}] {document['name']}")
        print(f"  {document.get('webViewLink') or 'https://docs.google.com/document/d/' + document['id'] + '/edit'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
