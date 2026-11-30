"""Collect sanitized Bifrost usage aggregates without prompts or credentials."""
from __future__ import annotations
import argparse
from collections import Counter
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import urllib.parse
import urllib.request

KEY_IDS = {
    'ATLAS-OpenClaw': '9ebfba89-f212-4932-b573-4b4fd075069d',
    'ATLAS-Hermes': '21a6d9f6-a398-42bc-bfbb-46f174cb0e45',
    'Local Codex Router': 'local-codex',
}
INFERENCE_OBJECTS = {
    'chat_completion', 'chat_completion_stream', 'responses', 'responses_stream',
    'passthrough', 'passthrough_stream',
}


def aggregate(logs: list[dict], since: datetime) -> dict:
    selected = []
    for item in logs:
        timestamp = datetime.fromisoformat(item['timestamp'].replace('Z', '+00:00'))
        if timestamp >= since and item.get('object') in INFERENCE_OBJECTS:
            selected.append(item)
    usage = [(x.get('token_usage') or {}) for x in selected]
    costs = [float(x.get('cost') or 0) for x in selected]
    latencies = [float(x.get('latency') or 0) for x in selected]
    return {
        'requestCount': len(selected),
        'statusCounts': dict(Counter(x.get('status') or 'unknown' for x in selected)),
        'modelCounts': dict(Counter(x.get('model') or 'unknown' for x in selected)),
        'upstreamProviderCounts': dict(Counter(x.get('provider') or 'unknown' for x in selected)),
        'promptTokens': sum(int(x.get('prompt_tokens') or 0) for x in usage),
        'completionTokens': sum(int(x.get('completion_tokens') or 0) for x in usage),
        'totalTokens': sum(int(x.get('total_tokens') or 0) for x in usage),
        'cachedPromptTokens': sum(int((x.get('prompt_tokens_details') or {}).get('cached_tokens') or 0) for x in usage),
        'reasoningTokens': sum(int((x.get('completion_tokens_details') or {}).get('reasoning_tokens') or 0) for x in usage),
        'reportedCost': sum(costs),
        'costFieldPresent': all(x.get('cost') is not None for x in selected) if selected else False,
        'retryCount': sum(int(x.get('number_of_retries') or 0) for x in selected),
        'fallbackCount': sum(int(x.get('fallback_index') or 0) > 0 for x in selected),
        'meanLatencyMs': round(sum(latencies) / len(latencies), 2) if latencies else 0,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--hours', type=float, default=48)
    parser.add_argument('--limit', type=int, default=100, choices=range(1, 101), metavar='1..100')
    parser.add_argument('--base-url', default='http://127.0.0.1')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    now = datetime.now(timezone.utc)
    since = now - timedelta(hours=args.hours)
    applications = {}
    for name, key_id in KEY_IDS.items():
        inference_logs = []
        records_scanned = 0
        pages_scanned = 0
        complete_for_window = False
        for offset in range(0, 1000, 100):
            query = urllib.parse.urlencode({
                'virtual_key_ids': key_id,
                'limit': 100,
                'offset': offset,
                'sort_by': 'timestamp',
                'order': 'desc',
            })
            with urllib.request.urlopen(args.base_url + '/api/logs?' + query, timeout=30) as response:
                logs = json.load(response).get('logs', [])
            if not logs:
                complete_for_window = True
                break
            records_scanned += len(logs)
            pages_scanned += 1
            inference_logs.extend(x for x in logs if x.get('object') in INFERENCE_OBJECTS)
            oldest = min(datetime.fromisoformat(x['timestamp'].replace('Z', '+00:00')) for x in logs)
            if len(inference_logs) >= args.limit:
                break
            if len(logs) < 100 or oldest < since:
                complete_for_window = True
                break
        report = aggregate(inference_logs[:args.limit], since)
        report['inspection'] = {
            'recordsScanned': records_scanned,
            'pagesScanned': pages_scanned,
            'inferenceRecordsAnalyzed': min(len(inference_logs), args.limit),
            'limitPerApplication': args.limit,
            'completeForWindow': complete_for_window and len(inference_logs) <= args.limit,
        }
        applications[name] = report
    result = {
        'generatedAt': now.isoformat(),
        'windowStart': since.isoformat(),
        'applications': applications,
        'limitations': [
            'Up to 100 inference records per application are analyzed with pagination; completeForWindow identifies possible truncation.',
            'reportedCost is the sum of Bifrost cost fields, not an invoice or proof of free usage.',
            'No prompts, responses, request bodies, credential values, or raw logs are exported.',
        ],
    }
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
