# Keeping team knowledge in Google Shared Drives

Draft proposal · 2026-12-17

## Checkpoint

The local proof of concept is implemented in [`google-drive-retention/scan.py`](../google-drive-retention/scan.py), with [setup and usage instructions](../google-drive-retention/README.md). It requests read-only Drive metadata access and prints a one-time report in the terminal. It covers Google Docs owned by the signed-in user, lists shared docs first, and includes private docs. The pilot is for one account.

Local checks covered pagination, ownership and Shared Drive filtering, sort order, and incomplete searches. A live scan and Workspace authorization have yet to be verified. No OAuth client has been configured for the pilot, and the team is not known to have an existing approved client for this use.

The chosen path is a Google Cloud Desktop app OAuth client in an approved project. Enable the Drive API, configure consent, download the client JSON, and sign in with the pilot work account as described in the README. Google may require Workspace administrator approval for the metadata scope. After the first scan, review the report and decide whether notifications should include private docs and whether recurring reports would be useful. Sheets are a possible later addition.

## Problem

Runbooks, incident reviews, decision records, and operational spreadsheets often start in someone's My Drive. Teammates may use them for years through links in a wiki or chat. Sharing grants access while the original account retains ownership. If that account is deleted without a transfer, the team can lose the file. A transfer at offboarding can preserve files, but someone still has to identify the important ones and put them where the team can find them. An organization-owned Shared Drive keeps files available when an individual leaves. [Shared Drives and file ownership](https://support.google.com/a/users/answer/7212025) · [Google Drive ownership transfer](https://support.google.com/drive/answer/2494892)

The goal is to surface team knowledge while its owner can still identify the right home and confirm who needs access.

For team knowledge, the protection is storing the original file in an organization-owned Shared Drive that the intended group can access. A folder shared from My Drive or a shortcut in a Shared Drive leaves ownership of the original with one account. The scanner surfaces that dependency. The owner can use Drive to review access and move a team file independently. [Shared Drives and file ownership](https://support.google.com/a/users/answer/7212025) · [File access in Shared Drives](https://support.google.com/a/users/answer/12380484)

## First version

Pilot with one team member using only their own work account. Run a one-shot scan and print a private report in the terminal. If the report is useful, consider a weekly digest of new findings. Use the same per-owner model if more people opt in.

- Start with untrashed Google Docs that the signed-in account owns outside a Shared Drive. List shared docs first because teammates are more likely to rely on them. Include unshared docs in the initial report so the pilot can assess whether to limit future notifications to shared docs. Add Sheets later if useful.
- Show the title, link, and sharing status. The finding says where ownership sits. The owner decides whether each file belongs in a Shared Drive.
- Keep all Drive access read-only. The scanner reads file metadata and delivers a notification. Any file move or access change happens manually in Google Drive.

Example digest entry

> **Release promotion runbook** · Shared with others. Your account owns this file in My Drive.

## How the scan works

Use Drive API v3 under the participating account. Query `files.list` with `corpora=user`, `spaces=drive`, `supportsAllDrives=true`, and `includeItemsFromAllDrives=true`. Use the following `q` filter.

```text
trashed = false and 'me' in owners and
mimeType = 'application/vnd.google-apps.document'
```

Request `nextPageToken,incompleteSearch,files(id,name,webViewLink,driveId,ownedByMe,shared,modifiedTime)`. Follow page tokens until exhausted. Keep records with `ownedByMe=true` and no `driveId`. Sort shared files first, then by most recently modified. A Shared Drive shortcut to a My Drive file leaves ownership with the target's owner, so the target remains a finding on that owner's scan. [Drive file listing](https://developers.google.com/workspace/drive/api/reference/rest/v3/files/list) · [Search query terms](https://developers.google.com/workspace/drive/api/guides/ref-search-terms) · [Shared Drive fields](https://developers.google.com/workspace/drive/api/guides/shared-drives-diffs)

Use read-only metadata access. Google classifies `drive.metadata.readonly` as restricted, so confirm the organization's OAuth policy before the pilot. File names and links can expose sensitive information by themselves. Keep them in the owner's report. If the pilot adds recurring delivery, retain only the reported file IDs needed to avoid repeat alerts. Keep scan telemetry to counts and errors. [Google Drive API scopes](https://developers.google.com/workspace/drive/api/guides/api-specific-auth)

The local command uses a Desktop app OAuth client and opens a browser sign-in on each run. It keeps credentials in memory for the run and surfaces incomplete or failed scans before printing a report. For any future recurring delivery, save the IDs as reported only after a complete scan and successful notification. [Google Drive Python quickstart](https://developers.google.com/workspace/drive/api/quickstart/python)

## Offboarding follow-up

A future offboarding workflow could use a complete My Drive inventory before account deletion, including file types outside the pilot. It would complement the existing Workspace ownership transfer procedure and involve the owner or handoff lead in deciding where files belong.

## Pilot and open decisions

1. Confirm that the pilot account can authorize metadata access.
2. Exercise the scan with a shared My Drive file, a private draft, a file owned by someone else, a real Shared Drive file, a shortcut to an individually owned file, a trashed file, and a response with multiple pages.
3. Review the first report and count how many findings the pilot owner considers team knowledge. Decide whether future notifications should include only shared docs.
4. Use the results to decide whether to run a weekly digest and invite teammates to opt in.
