# Keeping team knowledge in Google Shared Drives

Draft proposal · 2026-12-17

## Problem

Runbooks, incident reviews, decision records, and operational spreadsheets often start in someone's My Drive. Teammates may use them for years through links in a wiki or chat. Sharing grants access while the original account retains ownership. If that account is deleted without a transfer, the team can lose the file. A transfer at offboarding can preserve files, but someone still has to identify the important ones and put them where the team can find them. An organization-owned Shared Drive keeps files available when an individual leaves. [Shared Drives and file ownership](https://support.google.com/a/users/answer/7212025) · [Google Drive ownership transfer](https://support.google.com/drive/answer/2494892)

The goal is to surface team knowledge while its owner can still identify the right home and confirm who needs access.

## First version

Pilot with one volunteer team and one known destination Shared Drive. Start with a one-shot private inventory. If owners find it useful, send a weekly digest to each participating owner.

- Flag Google Docs, Sheets, and Slides that the signed-in account owns, that are outside a Shared Drive, and that Drive marks as shared. Treat sharing as a signal for review. For example, a restricted draft shared with one reviewer can stay in My Drive.
- Show the file title, link, and why it was flagged. Put files on a team-maintained list of known references first, then sort by last modification. Include a link to the team's Shared Drive when there is a confirmed destination.
- Let the owner move the original file in Drive after reviewing who needs access. A move can change effective access through Shared Drive membership and folder restrictions. Check that intended readers can still open the original link, especially when the file is linked from a runbook or wiki. [File access in Shared Drives](https://support.google.com/a/users/answer/12380484)
- Keep the recurring digest limited to new findings. Provide a full private inventory on demand and a way to dismiss a finding that belongs in My Drive.

Example digest entry

> **Release promotion runbook** · Shared with others and owned by your account in My Drive. Review access and move it to the Release Operations Shared Drive if that's the right audience.

## How the scan works

Use Drive API v3 under the participating account. Query `files.list` with `corpora=user`, `spaces=drive`, `supportsAllDrives=true`, and `includeItemsFromAllDrives=true`. Use the following `q` filter.

```text
trashed = false and 'me' in owners and (
  mimeType = 'application/vnd.google-apps.document' or
  mimeType = 'application/vnd.google-apps.spreadsheet' or
  mimeType = 'application/vnd.google-apps.presentation'
)
```

Request `nextPageToken,incompleteSearch,files(id,name,webViewLink,mimeType,driveId,ownedByMe,shared,modifiedTime)`. Follow page tokens until exhausted. Keep records with `ownedByMe=true` and no `driveId`. Use `shared=true` for the digest and include private files in the on-demand inventory. A Shared Drive shortcut to a My Drive file leaves ownership with the target's owner, so the target remains a finding on that owner's scan. [Drive file listing](https://developers.google.com/workspace/drive/api/reference/rest/v3/files/list) · [Search query terms](https://developers.google.com/workspace/drive/api/guides/ref-search-terms) · [Shared Drive fields](https://developers.google.com/workspace/drive/api/guides/shared-drives-diffs)

Use read-only metadata access. Google classifies `drive.metadata.readonly` as restricted, so confirm the organization's OAuth policy before the pilot. File names and links can expose sensitive information by themselves. Keep them in the owner's report and retain only per-owner file IDs for deduplication, dismissals, and follow-up. Keep scan telemetry to counts and errors. [Google Drive API scopes](https://developers.google.com/workspace/drive/api/guides/api-specific-auth)

Prototype the one-shot scan with the Apps Script Advanced Drive service or a local command using an approved OAuth client. Apps Script is a candidate for scheduled delivery because a time-driven trigger runs under the account that installed it. If the Workspace configuration permits it, verify the script's actual OAuth scopes before enabling the trigger. On an incomplete or failed scan, surface the failure and preserve the previous alert state. Save the new state after successful delivery. Recheck a prior finding's `driveId` before counting it as moved. A missing file may have been trashed, transferred, or become inaccessible. [Advanced Drive service](https://developers.google.com/apps-script/advanced/drive) · [Installable triggers](https://developers.google.com/apps-script/guides/triggers/installable)

## Offboarding

Before account deletion, run a complete My Drive inventory for the departing account under the existing authorized handoff process. Include unshared files and other file types that the weekly digest omits. Prioritize files linked from team documentation and review destinations with the owner or handoff lead. Keep the existing Workspace transfer procedure available for files that still need to be preserved at deletion time. Confirm which parts of this workflow the Workspace administrators already cover before designing any centralized scan.

## Pilot and open decisions

1. Confirm that volunteers can authorize metadata access and identify a Shared Drive with the right audience.
2. Exercise the scan with a shared My Drive file, a private draft, a file owned by someone else, a real Shared Drive file, a shortcut to an individually owned file, a trashed file, and a response with multiple pages.
3. Ask volunteers to review the first report. Count findings they identify as team knowledge, confirmed moves, and findings they dismiss. Ask whether the suggested destination makes the move easy and verify a sample of existing links after the move.
4. Decide whether the repeat scan is worth running and where it should run. Revisit destination selection when a team uses multiple Shared Drives. Establish who owns the handoff inventory before adding offboarding integration.
