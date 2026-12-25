# Security

Please report a security problem privately, through [GitHub's private report form](https://github.com/with-native/company-brain/security/advisories/new). Don't open a public issue for it.

Tell us which version you're on, what you did and what happened. Leave out real company data and API keys.

Fixes go into the latest release.

## Known limits

The MCP server has no authentication, and the role filter is a demonstration rather than access control. The server is bound to localhost for that reason. The README lists these limits under "What this repo doesn't do", so they don't need a report. A way around the safety guard, or a way to reach the server from another machine with the default setup, does.
