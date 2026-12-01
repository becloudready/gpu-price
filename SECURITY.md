# Security policy

Report vulnerabilities privately through GitHub: Security tab, "Report a vulnerability" on this repository. Please do not
open a public issue for anything involving credentials, the data lake, or the CI workflows.

In scope: the ingest pipeline, the dashboard Worker, and the GitHub Actions workflows (a merged provider source runs in the
daily ingest with write credentials, so source modules are reviewed by hand). Prices are public list prices; a wrong price
is a data bug, not a vulnerability, so open a normal issue for those.
