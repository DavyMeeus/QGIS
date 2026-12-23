import json
import unittest
from pathlib import Path
from awv_toolbox_manager.services.dependency_resolver import resolve, satisfies

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = json.loads((ROOT / 'config' / 'dependencies.json').read_text())

class ResolverTests(unittest.TestCase):
    def test_missing_common(self):
        actions = resolve(REGISTRY, 'fietspaden_trimble_geo7x', {})
        self.assertEqual([(a['id'], a['action']) for a in actions], [('awv_common', 'install')])

    def test_compatible_common_is_reused(self):
        self.assertEqual(resolve(REGISTRY, 'fietspaden_trimble_geo7x', {'awv_common': '0.1.0'}), [])

    def test_old_common_requires_update(self):
        self.assertEqual(resolve(REGISTRY, 'fietspaden_trimble_geo7x', {'awv_common': '0.0.9'})[0]['action'], 'update')

    def test_no_dependencies(self):
        self.assertEqual(resolve(REGISTRY, 'awv_topology_checks', {}), [])

    def test_incompatible_newer_common(self):
        self.assertEqual(resolve(REGISTRY, 'fietspaden_trimble_geo7x', {'awv_common': '0.2.0'})[0]['action'], 'update')

    def test_unknown_plugin_blocked(self):
        with self.assertRaises(ValueError):
            resolve(REGISTRY, 'unknown', {})

    def test_constraints(self):
        self.assertTrue(satisfies('0.1.0', '>=0.1.0,<0.2.0'))
        self.assertFalse(satisfies('0.2.0', '>=0.1.0,<0.2.0'))

if __name__ == '__main__':
    unittest.main()
