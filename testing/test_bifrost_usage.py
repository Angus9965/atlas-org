from datetime import datetime, timezone
from pathlib import Path
import sys
import unittest
sys.path.insert(0, str(Path(__file__).parents[1] / 'tools'))
from bifrost_usage import aggregate


class UsageTests(unittest.TestCase):
    def test_token_cost_and_fallback_aggregation(self):
        since = datetime(2026, 1, 1, tzinfo=timezone.utc)
        logs = [
            {'timestamp': '2026-01-02T00:00:00Z', 'object': 'responses_stream', 'status': 'success', 'model': 'a', 'provider': 'nvidia', 'cost': 0.25, 'latency': 100, 'number_of_retries': 0, 'fallback_index': 0, 'token_usage': {'prompt_tokens': 10, 'completion_tokens': 5, 'total_tokens': 15, 'prompt_tokens_details': {'cached_tokens': 4}, 'completion_tokens_details': {'reasoning_tokens': 2}}},
            {'timestamp': '2026-01-02T00:01:00Z', 'object': 'passthrough_stream', 'status': 'cancelled', 'model': 'a', 'provider': 'openai', 'cost': 0, 'latency': 200, 'number_of_retries': 1, 'fallback_index': 1, 'token_usage': {'prompt_tokens': 20, 'completion_tokens': 6, 'total_tokens': 26}},
            {'timestamp': '2026-01-02T00:02:00Z', 'object': 'list_models', 'status': 'success', 'model': '', 'provider': 'nvidia', 'cost': 0},
        ]
        result = aggregate(logs, since)
        self.assertEqual(result['requestCount'], 2)
        self.assertEqual(result['totalTokens'], 41)
        self.assertEqual(result['cachedPromptTokens'], 4)
        self.assertEqual(result['reasoningTokens'], 2)
        self.assertEqual(result['reportedCost'], 0.25)
        self.assertEqual(result['retryCount'], 1)
        self.assertEqual(result['fallbackCount'], 1)
        self.assertEqual(result['meanLatencyMs'], 150)


if __name__ == '__main__':
    unittest.main()
