# GitHub Release Checklist

1. Run full automated gate:
   ```sh
   python3 scripts/security-check.py
   ```
2. Verify licenses & attributions (`LICENSE`, `LICENSES/MIT.txt`, `LICENSES/CC-BY-4.0.txt`, `LICENSES/CC0-1.0.txt`, `LICENSES/THIRD_PARTY.md`).
3. Confirm working tree is clean (`git status`) and no temporary or personal files are tracked.
4. Capture Light & Dark screenshots per [SCREENSHOTS.md](./SCREENSHOTS.md).
5. Tag release (e.g. `v1.0.1`) and attach release notes from [CHANGELOG.md](../CHANGELOG.md).
