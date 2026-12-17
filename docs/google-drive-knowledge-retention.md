# Keeping team knowledge in Google Shared Drives

Draft proposal · 2026-12-17

## Problem

Runbooks, incident reviews, decision records, and operational spreadsheets often start in someone's My Drive. Teammates may use them for years through links in a wiki or chat. Sharing grants access while the original account retains ownership. If that account is deleted without a transfer, the team can lose the file. A transfer at offboarding can preserve files, but someone still has to identify the important ones and put them where the team can find them. An organization-owned Shared Drive keeps files available when an individual leaves. [Shared Drives and file ownership](https://support.google.com/a/users/answer/7212025) · [Google Drive ownership transfer](https://support.google.com/drive/answer/2494892)

The goal is to surface team knowledge while its owner can still identify the right home and confirm who needs access.

For team knowledge, the protection is storing the original file in an organization-owned Shared Drive that the intended group can access. A folder shared from My Drive or a shortcut in a Shared Drive leaves ownership of the original with one account. The scanner surfaces that dependency. The owner can use Drive to review access and move a team file independently. [Shared Drives and file ownership](https://support.google.com/a/users/answer/7212025) · [File access in Shared Drives](https://support.google.com/a/users/answer/12380484)

## First version

Pilot with one team member using only their own work account. Run a one-shot scan and deliver a private report to that account. If the report is useful, try a weekly digest of new findings. Use the same per-owner model if more people opt in.

- Flag all untrashed Google Docs, Sheets, and Slides that the signed-in account owns outside a Shared Drive. List shared files first because teammates are more likely to rely on them. Include unshared files because private drafts can become important handoff material.
- Show the title, link, and sharing status. The finding says where ownership sits. The owner decides whether each file belongs in a Shared Drive.
- Keep all Drive access read-only. The scanner reads file metadata and delivers a notification. Any file move or access change happens manually in Google Drive.

Example digest entry

> **Release promotion runbook** · Shared with others. Your account owns this file in My Drive.

## How the scan works

Use Drive API v3 under the participating account. Query `files.list` with `corpora=user`, `spaces=drive`, `supportsAllDrives=true`, and `includeItemsFromAllDrives=true`. Use the following `q` filter.

```text
trashed = false and 'me' in owners and (
  mimeType = 'application/vnd.google-apps.document' or
  mimeType = 'application/vnd.google-apps.spreadsheet' or
  mimeType = 'application/vnd.google-apps.presentation'
)
```

Request `nextPageToken,incompleteSearch,files(id,name,webViewLink,mimeType,driveId,ownedByMe,shared,modifiedTime)`. Follow page tokens until exhausted. Keep records with `ownedByMe=true` and no `driveId`. Sort shared files first, then by most recently modified. A Shared Drive shortcut to a My Drive file leaves ownership with the target's owner, so the target remains a finding on that owner's scan. [Drive file listing](https://developers.google.com/workspace/drive/api/reference/rest/v3/files/list) · [Search query terms](https://developers.google.com/workspace/drive/api/guides/ref-search-terms) · [Shared Drive fields](https://developers.google.com/workspace/drive/api/guides/shared-drives-diffs)

Use read-only metadata access. Google classifies `drive.metadata.readonly` as restricted, so confirm the organization's OAuth policy before the pilot. File names and links can expose sensitive information by themselves. Keep them in the owner's report. If the pilot adds recurring delivery, retain only the reported file IDs needed to avoid repeat alerts. Keep scan telemetry to counts and errors. [Google Drive API scopes](https://developers.google.com/workspace/drive/api/guides/api-specific-auth)

Prototype the one-shot scan with the Apps Script Advanced Drive service or a local command using an approved OAuth client. Apps Script is a candidate for scheduled delivery because a time-driven trigger runs under the account that installed it. Verify the script's actual OAuth scopes if adding a trigger and email delivery. Surface incomplete or failed scans. For recurring delivery, save the IDs as reported only after a complete scan and successful notification. [Advanced Drive service](https://developers.google.com/apps-script/advanced/drive) · [Installable triggers](https://developers.google.com/apps-script/guides/triggers/installable)

## Offboarding follow-up

A future offboarding workflow could use a complete My Drive inventory before account deletion, including file types outside the pilot. It would complement the existing Workspace ownership transfer procedure and involve the owner or handoff lead in deciding where files belong.

## Pilot and open decisions

1. Confirm that the pilot account can authorize metadata access.
2. Exercise the scan with a shared My Drive file, a private draft, a file owned by someone else, a real Shared Drive file, a shortcut to an individually owned file, a trashed file, and a response with multiple pages.
3. Review the first report and count how many findings the pilot owner considers team knowledge. Check whether listing shared files first helps find the important ones.
4. Use the results to decide whether to run a weekly digest and invite teammates to opt in.
