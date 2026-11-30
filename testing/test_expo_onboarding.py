from pathlib import Path
import sys
import unittest
sys.path.insert(0, str(Path(__file__).parents[1] / 'tools'))
from expo_onboarding import source_findings


class ExpoAuditTests(unittest.TestCase):
    def test_storage_risks_are_detected(self):
        text = 'function obfuscate(text) {}\nrecords = await storage.getRecords();\nreturn [];\nShare.share({ message: json })\nunescape(encodeURIComponent(result))'
        ids = {item['id'] for item in source_findings('src/storage.ts', text)}
        self.assertIn('insecure-encryption', ids)
        self.assertIn('silent-data-loss', ids)
        self.assertIn('write-race', ids)
        self.assertIn('legacy-encoding', ids)
        self.assertIn('plain-export-only', ids)

    def test_safe_storage_has_no_crypto_finding(self):
        ids = {item['id'] for item in source_findings('src/storage.ts', 'const value = await decryptAndVerify(ciphertext);')}
        self.assertNotIn('insecure-encryption', ids)
        self.assertNotIn('legacy-encoding', ids)


if __name__ == '__main__':
    unittest.main()
