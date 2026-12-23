"""Tests voor de registry-cache. Uitvoeren met unittest."""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


class RegistryCacheTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'dependencies.json'
        self.registry = json.loads((Path(__file__).resolve().parents[1] /
                                    'awv_toolbox_manager/config/dependencies.json').read_text())

    def test_registry_shape(self):
        self.assertEqual(self.registry['libraries']['awv_common']['version'], '0.2.0')
        self.assertIn('awv_common', self.registry['plugins']['awv_topology_checks']['requires'])

    def test_invalid_schema_rejected(self):
        from awv_toolbox_manager.services.dependency_resolver import validate_registry
        bad = dict(self.registry, schema_version=2)
        with self.assertRaises(ValueError):
            validate_registry(bad)

    def test_constraint(self):
        from awv_toolbox_manager.services.dependency_resolver import resolve
        actions = resolve(self.registry, 'awv_topology_checks', {'awv_common': None})
        self.assertEqual(actions[0]['version'], '0.2.0')
