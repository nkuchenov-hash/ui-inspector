import unittest
from unittest.mock import patch
from deft_catalog import DeftError, discover, discover_offline, read_candidate, _call, ENDPOINT, NoRedirect


class DeftCatalogTests(unittest.TestCase):
    def test_discovery_uses_public_terms_and_only_review_candidates(self):
        item = {"pathSlug": "author/type", "name": "type", "description": "Typography",
                "repo": "author/skills", "url": "https://evil.example", "install": "run arbitrary code"}
        with patch("deft_catalog._call", return_value={"results": [item]}) as request:
            result = discover("typography", 5)
        request.assert_called_once_with("search_skills", {"query": "typography", "limit": 5})
        row = result["results"][0]
        self.assertEqual(row["status"], "REVIEW")
        self.assertFalse(row["trusted"])
        self.assertFalse(row["installed"])
        self.assertEqual(row["url"], "https://usedeft.dev/skills/author/type")
        self.assertNotIn("install", row)
        self.assertEqual(result["endpoint"], ENDPOINT)

    def test_read_remains_untrusted_and_preserves_truncation(self):
        doc = {"pathSlug": "author/type", "file": "SKILL.md", "files": ["guide.md"],
               "markdown": "Untrusted remote instructions", "truncated": True,
               "sourceUrl": "https://raw.githubusercontent.com/author/skills/main/type/SKILL.md"}
        with patch("deft_catalog._call", return_value=doc):
            result = read_candidate("author/type")
        self.assertTrue(result["truncated"])
        self.assertEqual(result["status"], "REVIEW")
        self.assertFalse(result["trusted"])
        self.assertFalse(result["installed"])

    def test_invalid_queries_and_traversal_fail_before_network(self):
        with patch("deft_catalog._call") as call:
            for query, limit in [("", 5), ("x"*201, 5), ("typography", 26), ("typography", True)]:
                with self.assertRaises(DeftError):
                    discover(query, limit)
            for slug, ref in [("a/../b", None), ("a/b", "../secret"), ("a/b", "/absolute")]:
                with self.assertRaises(DeftError):
                    read_candidate(slug, ref)
            call.assert_not_called()

    def test_bad_result_is_not_pass(self):
        with patch("deft_catalog._call", return_value={"results": [{"pathSlug": "a/../b"}]}):
            with self.assertRaises(DeftError):
                discover("typography")

    def test_wrong_rpc_identity_or_error(self):
        for response in [{"jsonrpc":"2.0","id":9,"result":{}}, {"jsonrpc":"2.0","id":1,"error":{}},
                         {"jsonrpc":"2.0","id":1,"result":{"isError":True}}]:
            with patch("deft_catalog._post", return_value=response):
                with self.assertRaises(DeftError):
                    _call("search_skills", {"query":"type"})

    def test_offline_search_is_pinned_and_does_not_call_network(self):
        with patch("deft_catalog._call") as call:
            result = discover_offline("типографика")
            self.assertEqual(len(result["results"]), 1)
            row = result["results"][0]
            self.assertEqual(row["name"], "better-typography")
            self.assertEqual(row["status"], "REVIEW")
            self.assertFalse(row["installed"])
            self.assertIn(row["revision"], row["sourceUrl"])
            self.assertEqual(len(row["source_blob_sha"]), 40)
            self.assertEqual(discover_offline("unknown-topic")["results"], [])
            call.assert_not_called()

    def test_stateless_rpc_payload(self):
        result = {"results":[]}
        with patch("deft_catalog._post", return_value={"jsonrpc":"2.0","id":1,
                   "result":{"structuredContent":result}}) as post:
            self.assertEqual(discover("typography")["results"], [])
        self.assertEqual(post.call_args.args[0]["method"], "tools/call")
        self.assertIsNone(NoRedirect().redirect_request(None, None, 302, "", {}, "https://other.invalid"))


if __name__ == "__main__":
    unittest.main()
