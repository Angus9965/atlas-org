# ATLAS2 M8 implemented command reference

Verified scope: summary-only owner notifications for milestone/blocker/quota events with desktop-first delivery, optional WhatsApp via the existing Hermes default-profile gateway, per-event policy, quiet hours, and rate limiting.

- Focused suite: `python -B -m unittest testing.test_notifications -v`
- Full local CI: `python -B tools\atlas_ci.py --repo C:\ATLAS\org --output <new-evidence-dir>`
- Notification status (read-only): `python -B -c "import sys; sys.path.insert(0,'tools'); from atlas_notifications import NotificationService; from pathlib import Path; s=NotificationService(Path(r'C:\ATLAS\state\atlas-control-plane.db')); print(s.status())"` (requires schema 006 in the target DB)
- Integrity: `python -B tools\atlas_control_plane.py integrity --db C:\ATLAS\state\atlas-control-plane.db`
