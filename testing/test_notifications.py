from __future__ import annotations
import json
import sqlite3
import sys
import tempfile
import unittest
import uuid
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'testing'))

from atlas_control_plane import apply_schema
from atlas_notifications import (
    DesktopChannel, HermesWhatsAppChannel, NotificationService,
    in_quiet_hours, parse_quiet_hours, sanitize_summary,
)

SCHEMAS = [ROOT / 'schema' / 'atlas2-m1' / name for name in (
    '001_control_plane.sql', '002_run_coordination.sql', '003_owner_controls.sql',
    '004_team_activation.sql', '005_provider_failover.sql', '006_notifications.sql',
)]


def rid():
    return 'req-' + uuid.uuid4().hex


class FakeChannel:
    def __init__(self, ok=True):
        self.ok = ok
        self.sent = []

    def send(self, summary):
        self.sent.append(summary)
        return self.ok


class NotificationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.base = Path(self.temporary.name)
        self.database = self.base / 'notify.db'
        for schema in SCHEMAS:
            apply_schema(self.database, schema)
        self.desktop = FakeChannel(True)
        self.whatsapp = FakeChannel(True)
        self.service = NotificationService(
            self.database,
            channels={'desktop': self.desktop, 'hermes-whatsapp': self.whatsapp},
            quiet_hours=None,
        )

    def tearDown(self):
        self.service.close()
        self.temporary.cleanup()

    def test_schema_006_preserves_prior_migrations_and_adds_append_only_tables(self):
        import subprocess
        probe = '''import sqlite3,sys
c=sqlite3.connect(sys.argv[1],isolation_level=None)
print([r[0] for r in c.execute("SELECT version FROM schema_migrations ORDER BY version")])
c.execute("INSERT INTO notifications(event_type,summary,channel,outcome,created_at) VALUES('milestone','x','desktop','sent','2026')")
try:
    c.execute("UPDATE notifications SET outcome='y'")
    print('NO-RAISE')
except sqlite3.IntegrityError:
    print('RAISED')
'''
        out = subprocess.run([sys.executable, '-B', '-c', probe, str(self.database)], capture_output=True, text=True)
        self.assertIn("'006'", out.stdout)
        self.assertIn('RAISED', out.stdout)

    def test_summary_is_bounded_and_secret_scrubbed(self):
        self.assertEqual(sanitize_summary('  M7   accepted ', 'milestone'), 'ATLAS milestone: M7 accepted')
        self.assertLessEqual(len(sanitize_summary('x' * 5000, 'blocker')), 280)
        with self.assertRaises(ValueError):
            sanitize_summary('key=s' + 'k-abcdef1234567890', 'quota')
        with self.assertRaises(ValueError):
            sanitize_summary('Bear' + 'er abcdef', 'milestone')

    def test_desktop_first_default_and_whatsapp_optional(self):
        result = self.service.notify('milestone', 'M8 accepted')
        self.assertEqual([r['outcome'] for r in result], ['sent'])
        self.assertEqual(len(self.desktop.sent), 1)
        self.assertEqual(len(self.whatsapp.sent), 0)
        self.service.set_policy('gateway-owner', rid(), 'milestone', True, ['desktop', 'hermes-whatsapp'], 0)
        result = self.service.notify('milestone', 'M8 accepted again')
        self.assertEqual([r['outcome'] for r in result], ['sent', 'sent'])
        self.assertEqual(len(self.whatsapp.sent), 1)

    def test_policy_is_owner_only_idempotent_and_bounded(self):
        with self.assertRaises(PermissionError):
            self.service.set_policy('someone-else', rid(), 'blocker', True, ['desktop'], 60)
        with self.assertRaises(ValueError):
            self.service.set_policy('gateway-owner', rid(), 'unknown', True, ['desktop'], 60)
        with self.assertRaises(ValueError):
            self.service.set_policy('gateway-owner', rid(), 'blocker', True, ['email'], 60)
        with self.assertRaises(ValueError):
            self.service.set_policy('gateway-owner', rid(), 'blocker', True, ['desktop'], 99999)
        request = rid()
        first = self.service.set_policy('gateway-owner', request, 'blocker', False, ['desktop'], 300)
        second = self.service.set_policy('gateway-owner', request, 'blocker', False, ['desktop'], 300)
        self.assertFalse(first['idempotent'])
        self.assertTrue(second['idempotent'])
        self.assertFalse(self.service.policies()['blocker']['enabled'])

    def test_disabled_event_records_without_sending(self):
        self.service.set_policy('gateway-owner', rid(), 'quota', False, ['desktop', 'hermes-whatsapp'], 0)
        result = self.service.notify('quota', 'provider quota near limit')
        self.assertEqual([r['outcome'] for r in result], ['disabled', 'disabled'])
        self.assertEqual(self.desktop.sent, [])
        self.assertEqual(self.whatsapp.sent, [])

    def test_quiet_hours_suppress_and_record(self):
        self.service.quiet_hours = parse_quiet_hours('00:00-23:59')
        moment = datetime(2026, 12, 2, 12, 0, tzinfo=timezone.utc)
        result = self.service.notify('blocker', 'synthetic blocked', moment=moment)
        self.assertEqual([r['outcome'] for r in result], ['quiet-hours'])
        self.assertEqual(self.desktop.sent, [])
        self.assertTrue(in_quiet_hours(parse_quiet_hours('22:00-06:00'), moment=moment.replace(hour=23)))
        self.assertFalse(in_quiet_hours(parse_quiet_hours('22:00-06:00'), moment=moment.replace(hour=12)))

    def test_rate_limit_prevents_storm_on_retry_loop(self):
        self.service.set_policy('gateway-owner', rid(), 'quota', True, ['desktop'], 60)
        first_moment = datetime(2026, 12, 2, 12, 0, tzinfo=timezone.utc)
        self.assertEqual(self.service.notify('quota', 'first', moment=first_moment)[0]['outcome'], 'sent')
        for i in range(5):
            moment = first_moment + timedelta(seconds=5 * (i + 1))
            result = self.service.notify('quota', f'retry {i}', moment=moment)
            self.assertEqual(result[0]['outcome'], 'rate-limited')
        self.assertEqual(len(self.desktop.sent), 1)
        later = first_moment + timedelta(seconds=61)
        self.assertEqual(self.service.notify('quota', 'after window', moment=later)[0]['outcome'], 'sent')
        self.assertEqual(len(self.desktop.sent), 2)

    def test_channel_failure_is_recorded_not_hidden(self):
        self.service.channels['desktop'] = FakeChannel(False)
        result = self.service.notify('blocker', 'desktop failed')
        self.assertEqual(result[0]['outcome'], 'failed')
        rows = self.service.status()['notifications']
        self.assertEqual(rows[-1]['outcome'], 'failed')

    def test_hermes_channel_uses_documented_send_and_never_config(self):
        calls = []

        def runner(summary):
            calls.append(summary)
            class Result:
                returncode = 0
            return Result()

        channel = HermesWhatsAppChannel(runner=runner, hermes=str(self.base / 'fake-hermes.exe'))
        self.assertTrue(channel.send('ATLAS milestone: test'))
        self.assertEqual(calls, ['ATLAS milestone: test'])
        desktop = DesktopChannel(runner=runner)
        self.assertTrue(desktop.send('ATLAS blocker: test'))

    def test_status_is_allowlisted_no_secrets_or_transcripts(self):
        self.service.notify('milestone', 'M8 accepted')
        status = self.service.status()
        blob = json.dumps(status)
        self.assertNotIn('sk-', blob)
        self.assertNotIn('transcript', blob.lower())
        self.assertIn('policies', status)
        self.assertIn('notifications', status)


if __name__ == '__main__':
    unittest.main()
