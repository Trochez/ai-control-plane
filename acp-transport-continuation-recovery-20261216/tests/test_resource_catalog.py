"""Unit tests for acp-transport-continuation-recovery resource catalog + handler.

MOCKS: All host interactions are explicitly labeled MOCK. No real browser,
no network, no live MCP host. Uses in-memory SQLite state dirs only.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC))

import resource_catalog  # MOCK: module under test
import handler  # MOCK: module under test
from resource_catalog import (  # MOCK: symbols under test
    ResourceCatalog, ResourceEntry, BUILD_MARKER, RESOURCE_URI, RESOURCE_VERSION,
    RESOURCE_MIME, R1_BASELINE_URI, R1_BASELINE_VERSION, RESOURCE_SHA256,
)
from handler import ResourceHandler  # MOCK: symbol under test


def _hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class ResourceCatalogTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="acp-catalog-test-")
        self.addCleanup(self.tmp.cleanup)
        self.cat = ResourceCatalog(Path(self.tmp.name))

    def tearDown(self):
        self.cat.close()

    def test_register_and_get(self):
        entry = ResourceEntry(
            uri=RESOURCE_URI, version=RESOURCE_VERSION, mime=RESOURCE_MIME,
            build_marker=BUILD_MARKER, sha256=_hash(b"resource-bytes"),
            size_bytes=14, served_at=1797406360.339446,
            metadata={"profile": "mcp-app", "recovery": True},
        )
        self.cat.register(entry)
        got = self.cat.get(RESOURCE_URI)
        self.assertIsNotNone(got)
        self.assertEqual(got.uri, RESOURCE_URI)
        self.assertEqual(got.version, RESOURCE_VERSION)
        self.assertEqual(got.build_marker, BUILD_MARKER)
        self.assertEqual(got.sha256, _hash(b"resource-bytes"))
        self.assertEqual(got.size_bytes, 14)
        self.assertEqual(got.metadata["profile"], "mcp-app")

    def test_get_missing(self):
        self.assertIsNone(self.cat.get("ui://acp/nonexistent.html"))

    def test_all(self):
        self.cat.register(ResourceEntry(
            uri=RESOURCE_URI, version=RESOURCE_VERSION, mime=RESOURCE_MIME,
            build_marker=BUILD_MARKER, sha256=_hash(b"a"), size_bytes=1,
        ))
        self.cat.register(ResourceEntry(
            uri=R1_BASELINE_URI, version=R1_BASELINE_VERSION,
            mime="text/html;profile=mcp-app", build_marker=BUILD_MARKER,
            sha256=_hash(b"b"), size_bytes=2,
        ))
        all_entries = self.cat.all()
        uris = {e.uri for e in all_entries}
        self.assertIn(RESOURCE_URI, uris)
        self.assertIn(R1_BASELINE_URI, uris)

    def test_check_cache_match_ok(self):
        entry = ResourceEntry(
            uri=RESOURCE_URI, version=RESOURCE_VERSION, mime=RESOURCE_MIME,
            build_marker=BUILD_MARKER, sha256=_hash(b"served-bytes"),
            size_bytes=12,
        )
        self.cat.register(entry)
        result = self.cat.check_cache_match(RESOURCE_URI, _hash(b"served-bytes"),
                                            served_build_marker=BUILD_MARKER)
        self.assertTrue(result["match"])
        self.assertEqual(result["mismatch_reason"], "OK")

    def test_check_cache_match_sha_mismatch(self):
        entry = ResourceEntry(
            uri=RESOURCE_URI, version=RESOURCE_VERSION, mime=RESOURCE_MIME,
            build_marker=BUILD_MARKER, sha256=_hash(b"expected-bytes"),
            size_bytes=14,
        )
        self.cat.register(entry)
        result = self.cat.check_cache_match(RESOURCE_URI, _hash(b"served-bytes"),
                                            served_build_marker=BUILD_MARKER)
        self.assertFalse(result["match"])
        self.assertIn("SHA256_MISMATCH", result["mismatch_reason"])
        self.assertEqual(result["expected"]["sha256"], _hash(b"expected-bytes"))
        self.assertEqual(result["served"]["sha256"], _hash(b"served-bytes"))

    def test_check_cache_match_marker_mismatch(self):
        entry = ResourceEntry(
            uri=RESOURCE_URI, version=RESOURCE_VERSION, mime=RESOURCE_MIME,
            build_marker=BUILD_MARKER, sha256=_hash(b"served-bytes"),
            size_bytes=12,
        )
        self.cat.register(entry)
        result = self.cat.check_cache_match(RESOURCE_URI, _hash(b"served-bytes"),
                                            served_build_marker="old-marker")
        self.assertFalse(result["match"])
        self.assertIn("BUILD_MARKER_MISMATCH", result["mismatch_reason"])

    def test_check_cache_match_uri_not_in_catalog(self):
        result = self.cat.check_cache_match("ui://acp/unknown.html",
                                            _hash(b"x"), served_build_marker=None)
        self.assertFalse(result["match"])
        self.assertEqual(result["mismatch_reason"], "URI_NOT_IN_CATALOG")
        self.assertIsNone(result["expected"])

    def test_compatibility_report(self):
        self.cat.register(ResourceEntry(
            uri=RESOURCE_URI, version=RESOURCE_VERSION, mime=RESOURCE_MIME,
            build_marker=BUILD_MARKER, sha256=_hash(b"a"), size_bytes=1,
        ))
        report = self.cat.compatibility_report()
        self.assertEqual(report["build_marker"], BUILD_MARKER)
        self.assertEqual(report["resource_version"], RESOURCE_VERSION)
        self.assertEqual(report["resource_uri"], RESOURCE_URI)
        self.assertTrue(report["all_markers_match"])
        self.assertTrue(report["all_versions_match"])
        self.assertEqual(report["baseline_uri"], R1_BASELINE_URI)
        self.assertEqual(report["baseline_version"], R1_BASELINE_VERSION)


class ResourceHandlerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="acp-catalog-test-")
        self.addCleanup(self.tmp.cleanup)
        self.handler = ResourceHandler(Path(self.tmp.name))

    def tearDown(self):
        self.handler.close()

    def test_list_resources(self):
        resources = self.handler.list_resources()
        uris = {r["uri"] for r in resources}
        self.assertIn(RESOURCE_URI, uris)
        self.assertIn(R1_BASELINE_URI, uris)
        for r in resources:
            self.assertEqual(r["build_marker"], BUILD_MARKER)

    def test_read_resource_existing(self):
        # served_sha256 must match the catalog entry's actual served bytes hash
        # (RESOURCE_SHA256, verified against fixture bytes), not the URI bytes.
        result = self.handler.read_resource(RESOURCE_URI,
                                            served_sha256=RESOURCE_SHA256,
                                            served_build_marker=BUILD_MARKER)
        self.assertEqual(result["uri"], RESOURCE_URI)
        self.assertEqual(result["version"], RESOURCE_VERSION)
        self.assertEqual(result["build_marker"], BUILD_MARKER)
        self.assertTrue(result["cache_match"]["match"])
        self.assertEqual(result["cache_match"]["mismatch_reason"], "OK")

    def test_read_resource_not_found(self):
        result = self.handler.read_resource("ui://acp/unknown.html")
        self.assertEqual(result["error"], "RESOURCE_NOT_FOUND")

    def test_read_resource_cache_mismatch(self):
        result = self.handler.read_resource(RESOURCE_URI,
                                            served_sha256=_hash(b"wrong-bytes"),
                                            served_build_marker=BUILD_MARKER)
        self.assertFalse(result["cache_match"]["match"])
        self.assertIn("SHA256_MISMATCH", result["cache_match"]["mismatch_reason"])

    def test_read_resource_hash_not_observed(self):
        # Absence of observed hash must be explicit UNKNOWN/NOT_VERIFIED:
        # not match=True and not a mismatch.
        result = self.handler.read_resource(RESOURCE_URI,
                                            served_sha256=None,
                                            served_build_marker=BUILD_MARKER)
        self.assertIsNone(result["cache_match"]["match"])
        self.assertEqual(result["cache_match"]["mismatch_reason"],
                         "HASH_NOT_OBSERVED")

    def test_read_resource_hash_match(self):
        expected = RESOURCE_SHA256
        result = self.handler.read_resource(RESOURCE_URI,
                                            served_sha256=expected,
                                            served_build_marker=BUILD_MARKER)
        self.assertTrue(result["cache_match"]["match"])
        self.assertEqual(result["cache_match"]["mismatch_reason"], "OK")

    def test_read_resource_hash_mismatch_records_mismatch_only(self):
        result = self.handler.read_resource(RESOURCE_URI,
                                            served_sha256=_hash(b"wrong-bytes"),
                                            served_build_marker=BUILD_MARKER)
        self.assertFalse(result["cache_match"]["match"])
        self.assertIn("SHA256_MISMATCH", result["cache_match"]["mismatch_reason"])
        self.assertEqual(result["cache_match"]["expected"]["sha256"],
                         RESOURCE_SHA256)
        self.assertEqual(result["cache_match"]["served"]["sha256"],
                         _hash(b"wrong-bytes"))

    def test_initialize_handshake(self):
        result = self.handler.initialize_handshake(
            protocol_version="2025-11-25", transport="mcp-apps", batch_id="b1")
        self.assertEqual(result["protocolVersion"], "2025-11-25")
        self.assertEqual(result["resourceUri"], RESOURCE_URI)
        self.assertEqual(result["buildMarker"], BUILD_MARKER)
        self.assertTrue(result["capabilities"]["resources"])
        self.assertTrue(result["capabilities"]["telemetry"])

    def test_compatibility_report(self):
        report = self.handler.compatibility_report()
        self.assertEqual(report["build_marker"], BUILD_MARKER)
        self.assertEqual(report["resource_version"], RESOURCE_VERSION)
        self.assertTrue(report["all_markers_match"])

    def test_telemetry_query_no_mount_in_constructor(self):
        # Constructor must NOT emit a client mount event: server stages are
        # accurately labeled and client events are never invented.
        rows = self.handler.telemetry_query(stage="MOUNT")
        self.assertEqual(len(rows), 0)

    def test_telemetry_query_explicit_mount(self):
        # An explicitly recorded mount is queryable under the MOUNT stage.
        self.handler.telemetry.mount(transport="mcp-apps", batch_id="b1")
        rows = self.handler.telemetry_query(stage="MOUNT")
        self.assertGreaterEqual(len(rows), 1)
        self.assertEqual(rows[0]["stage"], "MOUNT")


if __name__ == "__main__":
    unittest.main()
