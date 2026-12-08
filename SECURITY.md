# Security policy

The supported release line is 1.0.x. This is an offline static-analysis portfolio tool, not a security scanner or deployment authorization system. No external security audit or live-org validation has been performed.

Please report suspected vulnerabilities privately through GitHub private vulnerability reporting if enabled. If unavailable, open a minimal issue requesting a private contact without including secrets or exploit details. Do not post proprietary Salesforce source, credentials or sensitive findings in public issues.

Run on a trusted local checkout with least privilege. The scanner skips discovered symlinks and bounds individual candidate file size; it is not a sandbox for hostile files or concurrent filesystem modifications. Reports may include source excerpts. Review them before uploading to CI or sharing externally. The optional workflow uploads SARIF to GitHub under the repository's permissions and retention settings.

No response-time or remediation SLA is promised.
