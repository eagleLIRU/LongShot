# Code signing policy

Free code signing provided by [SignPath.io](https://about.signpath.io), certificate by [SignPath Foundation](https://signpath.org).

> Status: LongShot has applied for the SignPath Foundation open-source program. Until approval, releases are published unsigned and the release notes say so.

## What gets signed

Only the Windows installer `LongShot-Setup.exe`, built from this repository's source by the **Windows build** workflow on GitHub-hosted runners (`.github/workflows/windows.yml`). Nothing built elsewhere is signed. Every signing request is approved manually by an approver before the signed installer is published to [GitHub Releases](https://github.com/eagleLIRU/LongShot/releases).

The SignPath artifact configuration used for the installer is in [`.signpath/artifact-configuration.xml`](.signpath/artifact-configuration.xml).

## Team roles

| Role | Members |
| --- | --- |
| Committers and reviewers | [eagleLIRU](https://github.com/eagleLIRU) |
| Approvers | [eagleLIRU](https://github.com/eagleLIRU) |

All changes from people outside this team are reviewed by a team member before they are merged. Team members use multi-factor authentication on GitHub and SignPath.

## Privacy policy

This program will not transfer any information to other networked systems unless specifically requested by the user or the person installing or operating it.

In practice: captures and settings stay in `%LOCALAPPDATA%\LongShot`. LongShot only contacts a website when you ask it to capture that website. The local dashboard listens only on `127.0.0.1`. The Chrome companion talks to the desktop app on the same computer through Chrome native messaging.

## Reporting a problem

If you believe a signed LongShot binary is malicious or was not built from this repository, open an issue at https://github.com/eagleLIRU/LongShot/issues or contact SignPath Foundation at https://signpath.org.
