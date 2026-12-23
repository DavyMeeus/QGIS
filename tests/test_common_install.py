import hashlib
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from awv_toolbox_manager.services.common_install_service import validate_common_zip, install_common_offline

class CommonTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.python = self.root / 'python'
        self.python.mkdir()
        self.zip = self.root / 'common.zip'
        self.members = {
            'awv_common/__init__.py': '__version__ = "0.1.0"\n',
            'awv_common/gis/__init__.py': '',
            'awv_common/io/__init__.py': '',
            'awv_common/utils/__init__.py': '',
        }
        self.makezip()

    def makezip(self):
        with zipfile.ZipFile(self.zip, 'w') as z:
            for name, text in self.members.items():
                z.writestr(name, text)
        self.sha = hashlib.sha256(self.zip.read_bytes()).hexdigest()

    def test_valid(self):
        self.assertTrue(validate_common_zip(self.zip, self.sha))

    def test_wrong_hash(self):
        with self.assertRaises(ValueError):
            validate_common_zip(self.zip, '0' * 64)

    def test_path_traversal(self):
        self.members['awv_common/../escape.py'] = 'bad'
        self.makezip()
        with self.assertRaises(ValueError):
            validate_common_zip(self.zip, self.sha)

    def test_install(self):
        result = install_common_offline(self.zip, self.sha, '0.1.0', self.python, self.root / 'backups')
        self.assertTrue(result['installed'])
        self.assertTrue((self.python / 'awv_common' / '__init__.py').exists())

    def test_wrong_version_preserves_existing(self):
        old = self.python / 'awv_common'
        old.mkdir()
        (old / 'marker.txt').write_text('old')
        with self.assertRaises(ValueError):
            install_common_offline(self.zip, self.sha, '0.1.1', self.python, self.root / 'backups')
        self.assertEqual((old / 'marker.txt').read_text(), 'old')

    def test_symlink_refused(self):
        (self.python / 'awv_common').symlink_to(self.root)
        with self.assertRaises(ValueError):
            install_common_offline(self.zip, self.sha, '0.1.0', self.python, self.root / 'backups')

if __name__ == '__main__':
    unittest.main()
