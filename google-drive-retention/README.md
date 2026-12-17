# Google Docs retention scan

Run a private, read-only report of Google Docs owned by your account outside Shared Drives. Shared docs appear first. The report includes unshared docs for review and prints file names and links to the terminal.

## Setup

1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/).
2. Use an approved Google Cloud project with the Drive API enabled. Configure its OAuth consent screen and create a Desktop app OAuth client. Download its JSON credentials to a private location. Google's [Python quickstart](https://developers.google.com/workspace/drive/api/quickstart/python) describes these steps. Your Workspace administrator may need to allow the application or its restricted metadata scope.
3. Run the scan with the path to the downloaded file.

   ```sh
   uv run google-drive-retention/scan.py /path/to/client-credentials.json
   ```

Sign in with the work account you want to scan and grant the requested Drive metadata read-only permission. The command opens a local browser sign-in flow each time and does not save a refresh token. It only prints a report after all pages have been read successfully. File names and links can be sensitive, so take care when saving or sharing terminal output.
