import hashlib
import tempfile
import unittest
import zipfile
from pathlib import Path
from awv_toolbox_manager.services.batch_install_service import install_batch_offline

class BatchTests(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup)
        self.root = Path(t.name); self.py = self.root/'python'; (self.py/'plugins').mkdir(parents=True)
        self.backups = self.root/'backups'
        self.common = self.root/'common.zip'; self.plugin = self.root/'plugin.zip'
        with zipfile.ZipFile(self.common, 'w') as z:
            for name, text in {'awv_common/__init__.py':'__version__ = "0.1.0"',
                               'awv_common/gis/__init__.py':'', 'awv_common/io/__init__.py':'',
                               'awv_common/utils/__init__.py':''}.items(): z.writestr(name,text)
        with zipfile.ZipFile(self.plugin, 'w') as z:
            z.writestr('sample/__init__.py', '')
            z.writestr('sample/metadata.txt','[general]\nversion=1.0.0\nqgisMinimumVersion=4.0\n')
        self.components = [
            {'id':'awv_common','type':'library','version':'0.1.0','zip_path':str(self.common),'sha256':hashlib.sha256(self.common.read_bytes()).hexdigest()},
            {'id':'sample','type':'plugin','version':'1.0.0','zip_path':str(self.plugin),'sha256':hashlib.sha256(self.plugin.read_bytes()).hexdigest()}
        ]

    def test_install_both(self):
        result=install_batch_offline(self.components,self.py,self.backups)
        self.assertEqual(result['installed'],['awv_common','sample'])
        self.assertTrue((self.py/'plugins/sample/metadata.txt').exists())

    def test_bad_plugin_does_not_install_common(self):
        self.components[1]['sha256']='0'*64
        with self.assertRaises(ValueError): install_batch_offline(self.components,self.py,self.backups)
        self.assertFalse((self.py/'awv_common').exists())

    def test_existing_common_preserved_on_bad_plugin(self):
        old=self.py/'awv_common';old.mkdir();(old/'marker').write_text('old')
        self.components[1]['version']='1.0.1'
        with self.assertRaises(ValueError): install_batch_offline(self.components,self.py,self.backups)
        self.assertEqual((old/'marker').read_text(),'old')

    def test_symlink_refused(self):
        (self.py/'awv_common').symlink_to(self.root)
        with self.assertRaises(ValueError): install_batch_offline(self.components,self.py,self.backups)

if __name__=='__main__': unittest.main()
