# BRUTALinux Security Policy

Security checks run in every development phase:

1. **Zero Telemetry**: Never collect, log externally, or upload user data.
2. **Local-Only Data**: Personal/session data stays strictly local (e.g., in memory or user-owned local paths).
3. **Least Privilege**: Never request `sudo`, `pkexec`, or unnecessary system permissions.
4. **Safe Execution & Input Validation**: Validate all inputs and execute external commands with explicit argument arrays (never `shell=True`, `os.system`, `eval`, or interpolated shell strings).
5. **Pre-Release Gate**: Run `python3 scripts/security-check.py` in every phase and fix all findings before release.
