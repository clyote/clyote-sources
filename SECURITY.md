# Security policy

## Reporting a vulnerability

Do not report a suspected vulnerability in a public issue, pull request or discussion.

Report it privately: open the **Security** tab of this repository and choose **Report a vulnerability**. It is the only private channel. Remove real credentials, tokens and customer data from your report.

A problem in the program that reads a manifest goes to [`clyote/clyote`](https://github.com/clyote/clyote/security/policy).

## What to report here

- A published manifest that sends a credential, or a request, to a host that is not the API it describes.
- A manifest or another published file that holds a secret or personal data.
- A digest of `index.json` that does not match its file, or a published version that changed.
- A way past the checks of a pull request.

A published version never changes, so a fix is a new version.

Clyote has one maintainer. Reports are handled on a best-effort basis.
