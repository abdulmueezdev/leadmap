"""Source-safe projection tests for the authenticated lead research workspace."""

import unittest

from app.api.v1.leads import _provider_website_candidates


class ProviderWebsiteCandidateProjectionTests(unittest.TestCase):
    def test_returns_only_bounded_deduplicated_public_url_shaped_values(self):
        candidates = [
            " https://official.example/ ",
            "https://official.example/",
            "http://1" + chr(64) + "private.example/",
            "file:///etc/passwd",
            "https:///missing-host",
            "http://[invalid/",
            *[f"https://candidate-{index}.example/" for index in range(25)],
        ]

        result = _provider_website_candidates({"provider_websites": candidates, "private_metadata": "omit"})

        self.assertEqual(len(result), 20)
        self.assertEqual(result[0], "https://official.example/")
        self.assertEqual(len(result), len(set(result)))
        self.assertTrue(all(value.startswith(("http://", "https://")) for value in result))

    def test_malformed_or_unavailable_provenance_returns_no_candidates(self):
        for provenance in (None, [], {"provider_websites": "https://single.example/"},
                           {"provider_websites": [None, 4, " ", "https://" + "x" * 2048]}):
            with self.subTest(provenance_type=type(provenance).__name__):
                self.assertEqual(_provider_website_candidates(provenance), [])


if __name__ == "__main__":
    unittest.main()
