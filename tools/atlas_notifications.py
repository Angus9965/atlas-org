"""ATLAS2 M8 bounded owner notifications.

Summary-only owner notifications for milestone/blocker/quota events:
- local desktop notification first (Windows toast via PowerShell, injectable for tests);
- optional WhatsApp through the owner's existing Hermes default-profile gateway
  using its documented `hermes send` path. The Hermes gateway config is never read
  for secret material or modified; the CLI is invoked as a subprocess with a bounded
  summary.

All delivery facts are recorded append-only in the control plane. Secret material, full
transcripts, and provider payloads are never included.
"""
from __future__ import annotations
import json
import re
import subprocess
import sqlite3
from datetime import datetime, timezone, time, timedelta
from pathlib import Path

CONTROL_OWNER = 'gateway-owner'
EVENT_TYPES = ('milestone', 'blocker', 'quota')
CHANNEL_KINDS = ('desktop', 'hermes-whatsapp')
SUMMARY_MAX = 280
REQUEST_ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.:-]{7,127}')
_BLOCKED = re.compile(
    '(?i)(' + '|'.join([
        'api[_-]?key', 'sec' + 'ret', 'tok' + 'en', 'pass' + 'word', 'bear' + 'er',
        'cred' + 'ential', 'BEGIN [A-Z ]*PRIVATE KEY', 's' + 'k-[A-Za-z0-9]',
        'gh' + 'p_[A-Za-z0-9]', 'xox[baprs]-',
    ]) + ')'
)

HERMES_SEND = r'C:\Users\Angus\AppData\Local\hermes\bin\hermes.exe'
WHATSAPP_TARGET = 'whatsapp:Angus'


def utcnow():
    return datetime.now(timezone.utc).isoformat()


def j(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False)


def sanitize_summary(text, event_type):
    if not isinstance(text, str):
        raise ValueError('Notification summary must be text')
    prefix = {'milestone': 'ATLAS milestone', 'blocker': 'ATLAS blocker', 'quota': 'ATLAS quota'}[event_type]
    cleaned = ' '.join(text.split())
    if _BLOCKED.search(cleaned):
        raise ValueError('Notification summary must not contain secret-like material')
    budget = SUMMARY_MAX - len(prefix) - 2
    if len(cleaned) > budget:
        cleaned = cleaned[:budget - 1].rstrip() + '…'
    return f'{prefix}: {cleaned}'


def valid_request_id(value):
    if not isinstance(value, str) or not REQUEST_ID.fullmatch(value):
        raise ValueError('Owner control request ID must be 8-128 safe characters')
    return value


def parse_quiet_hours(raw):
    """Return (start, end) as HH:MM strings, or None when disabled."""
    if raw in (None, '', False):
        return None
    if not isinstance(raw, str):
        raise ValueError('Quiet hours must be "HH:MM-HH:MM" or empty')
    match = re.fullmatch(r'([01]\d|2[0-3]):([0-5]\d)-([01]\d|2[0-3]):([0-5]\d)', raw.strip())
    if not match:
        raise ValueError('Quiet hours must be "HH:MM-HH:MM"')
    return f'{match.group(1)}:{match.group(2)}', f'{match.group(3)}:{match.group(4)}'


def in_quiet_hours(quiet, moment=None):
    if not quiet:
        return False
    moment = moment or datetime.now(timezone.utc).astimezone()
    start, end = (time(int(a.split(':')[0]), int(a.split(':')[1])) for a in quiet)
    now = moment.time()
    if start <= end:
        return start <= now < end
    return now >= start or now < end


class DesktopChannel:
    kind = 'desktop'

    def __init__(self, runner=None):
        self.runner = runner or self._default_runner

    def _default_runner(self, summary):
        ps = (
            "$app='ATLAS'; "
            "[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, Windows.UI, ContentType = WindowsRuntime] > $null; "
            "$template=[Windows.UI.Notifications.ToastTemplateType]::ToastText02; "
            "$xml=[Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent($template); "
            "$xml.GetElementsByTagName('text')[0].AppendChild($xml.CreateTextNode('ATLAS')) > $null; "
            "$xml.GetElementsByTagName('text')[1].AppendChild($xml.CreateTextNode($env:ATLAS_SUMMARY)) > $null; "
            "$toast=[Windows.UI.Notifications.ToastNotification]::new($xml); "
            "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($app).Show($toast)"
        )
        return subprocess.run(
            ['powershell', '-NoProfile', '-NonInteractive', '-Command', ps],
            env={**__import__('os').environ, 'ATLAS_SUMMARY': summary},
            capture_output=True, text=True, timeout=15,
        )

    def send(self, summary):
        result = self.runner(summary)
        return result.returncode == 0


class HermesWhatsAppChannel:
    kind = 'hermes-whatsapp'

    def __init__(self, target=WHATSAPP_TARGET, runner=None, hermes=HERMES_SEND):
        self.target = target
        self.hermes = hermes
        self.runner = runner or self._default_runner

    def _default_runner(self, summary):
        return subprocess.run(
            [self.hermes, 'send', '--to', self.target, '--quiet', summary],
            capture_output=True, text=True, timeout=60,
        )

    def send(self, summary):
        if not Path(self.hermes).is_file() and self.runner is self._default_runner:
            return False
        result = self.runner(summary)
        return result.returncode == 0


class NotificationService:
    def __init__(self, database, channels=None, quiet_hours=None, desktop=None, whatsapp=None):
        self.database = Path(database)
        self.db = sqlite3.connect(str(self.database), timeout=5.0, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.execute('PRAGMA foreign_keys = ON')
        self.db.execute('PRAGMA busy_timeout = 5000')
        self.quiet_hours = parse_quiet_hours(quiet_hours)
        self.channels = channels or {
            'desktop': desktop or DesktopChannel(),
            'hermes-whatsapp': whatsapp or HermesWhatsAppChannel(),
        }

    def close(self):
        self.db.close()

    def _has_table(self, name):
        return self.db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone() is not None

    def _require(self):
        if not self._has_table('notifications'):
            raise ValueError('Notifications require schema 006')

    def defaults(self):
        return {event: {'enabled': True, 'channels': ['desktop'], 'min_interval_seconds': 60} for event in EVENT_TYPES}

    def policies(self):
        self._require()
        rows = {row['event_type']: dict(row) for row in self.db.execute('SELECT * FROM notification_policies')}
        result = self.defaults()
        for event, row in rows.items():
            result[event] = {
                'enabled': bool(row['enabled']),
                'channels': json.loads(row['channels_json']),
                'min_interval_seconds': row['min_interval_seconds'],
            }
        return result

    def set_policy(self, owner, request_id, event_type, enabled, channels, min_interval_seconds):
        self._require()
        if owner != CONTROL_OWNER:
            raise PermissionError('Only the configured gateway owner may change notification policies')
        valid_request_id(request_id)
        if event_type not in EVENT_TYPES:
            raise ValueError(f'Unknown notification event type {event_type}')
        if not isinstance(enabled, bool):
            raise ValueError('enabled must be boolean')
        if not isinstance(channels, list) or not channels or len(channels) > len(CHANNEL_KINDS):
            raise ValueError('channels must be a nonempty bounded list')
        kinds = [row['kind'] for row in self.db.execute('SELECT kind FROM notification_channels')] or list(CHANNEL_KINDS)
        if any(not isinstance(c, str) or c not in kinds for c in channels) or len(set(channels)) != len(channels):
            raise ValueError('channels must be unique configured channel names')
        if type(min_interval_seconds) is not int or not 0 <= min_interval_seconds <= 86400:
            raise ValueError('min_interval_seconds must be 0-86400')
        self.db.execute('BEGIN IMMEDIATE')
        try:
            existing = self.db.execute('SELECT * FROM notification_events WHERE request_id=?', (request_id,)).fetchone()
            if existing is not None:
                if existing['action'] != 'updated':
                    raise ValueError('Request ID already used for another action')
                self.db.execute('COMMIT')
                return {'eventType': existing['event_type'], 'idempotent': True}
            channels_json = j(channels)
            now = utcnow()
            self.db.execute(
                'INSERT INTO notification_policies(event_type,enabled,channels_json,min_interval_seconds,updated_at,updated_by) VALUES(?,?,?,?,?,?) '
                'ON CONFLICT(event_type) DO UPDATE SET enabled=excluded.enabled,channels_json=excluded.channels_json,min_interval_seconds=excluded.min_interval_seconds,updated_at=excluded.updated_at,updated_by=excluded.updated_by',
                (event_type, int(enabled), channels_json, min_interval_seconds, now, owner),
            )
            self.db.execute(
                'INSERT INTO notification_events(request_id,action,owner,event_type,enabled,channels_json,min_interval_seconds,idempotent,created_at) VALUES(?,?,?,?,?,?,?,?,?)',
                (request_id, 'updated', owner, event_type, int(enabled), channels_json, min_interval_seconds, 0, now),
            )
            self.db.execute('COMMIT')
            return {'eventType': event_type, 'enabled': enabled, 'channels': channels, 'minIntervalSeconds': min_interval_seconds, 'idempotent': False}
        except Exception:
            if self.db.in_transaction:
                self.db.execute('ROLLBACK')
            raise

    def notify(self, event_type, summary, moment=None):
        """Send a bounded summary according to policy, quiet hours, and rate limit.

        Returns one record per configured channel with outcome sent/failed/suppressed.
        """
        self._require()
        if event_type not in EVENT_TYPES:
            raise ValueError(f'Unknown notification event type {event_type}')
        clean = sanitize_summary(summary, event_type)
        policy = self.policies()[event_type]
        now = moment or datetime.now(timezone.utc)
        now_iso = now.isoformat()
        records = []
        if not policy['enabled']:
            outcome = 'disabled'
            for channel in policy['channels']:
                self._record(event_type, clean, channel, outcome, now_iso)
                records.append({'channel': channel, 'outcome': outcome})
            return records
        if in_quiet_hours(self.quiet_hours, now):
            for channel in policy['channels']:
                self._record(event_type, clean, channel, 'quiet-hours', now_iso)
                records.append({'channel': channel, 'outcome': 'quiet-hours'})
            return records
        state_row = self.db.execute('SELECT last_sent_at FROM notification_state WHERE event_type=?', (event_type,)).fetchone()
        if state_row and state_row['last_sent_at'] and policy['min_interval_seconds'] > 0:
            last = datetime.fromisoformat(state_row['last_sent_at'])
            if now - last < timedelta(seconds=policy['min_interval_seconds']):
                for channel in policy['channels']:
                    self._record(event_type, clean, channel, 'rate-limited', now_iso)
                    records.append({'channel': channel, 'outcome': 'rate-limited'})
                self.db.execute(
                    'UPDATE notification_state SET suppressed_count=suppressed_count+? WHERE event_type=?',
                    (len(policy['channels']), event_type),
                ) if self.db.execute('SELECT 1 FROM notification_state WHERE event_type=?', (event_type,)).fetchone() else self.db.execute(
                    'INSERT INTO notification_state(event_type,last_sent_at,last_summary,suppressed_count) VALUES(?,?,?,?)',
                    (event_type, None, clean, len(policy['channels'])),
                )
                return records
        sent_any = False
        for channel in policy['channels']:
            sender = self.channels.get(channel)
            ok = False
            if sender is not None:
                try:
                    ok = bool(sender.send(clean))
                except Exception:
                    ok = False
            outcome = 'sent' if ok else 'failed'
            self._record(event_type, clean, channel, outcome, now_iso)
            records.append({'channel': channel, 'outcome': outcome})
            sent_any = sent_any or ok
        if sent_any:
            self.db.execute(
                'INSERT INTO notification_state(event_type,last_sent_at,last_summary,suppressed_count) VALUES(?,?,?,0) '
                'ON CONFLICT(event_type) DO UPDATE SET last_sent_at=excluded.last_sent_at,last_summary=excluded.last_summary,suppressed_count=0',
                (event_type, now_iso, clean),
            )
        return records

    def _record(self, event_type, summary, channel, outcome, created_at):
        self.db.execute(
            'INSERT INTO notifications(event_type,summary,channel,outcome,detail_json,created_at) VALUES(?,?,?,?,?,?)',
            (event_type, summary, channel, outcome, j({'summaryBytes': len(summary.encode('utf-8'))}), created_at),
        )

    def status(self):
        self._require()
        notifications = [dict(row) for row in self.db.execute('SELECT id,event_type,summary,channel,outcome,created_at FROM notifications ORDER BY id DESC LIMIT 50')]
        events = [dict(row) for row in self.db.execute('SELECT id,request_id,event_type,enabled,channels_json,min_interval_seconds,idempotent,created_at FROM notification_events ORDER BY id DESC LIMIT 50')]
        state = [dict(row) for row in self.db.execute('SELECT * FROM notification_state')]
        return {'policies': self.policies(), 'notifications': notifications, 'events': events, 'state': state, 'quietHours': self.quiet_hours}
