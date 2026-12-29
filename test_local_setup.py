from pathlib import Path
import hashlib
import tempfile
import unittest
from unittest.mock import patch
import local_setup as local


class TestSetup(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base=Path(tmp.name)
        self.target=self.base/'qwen3.gguf'
        for p in [patch.object(local,'BASE',self.base),
                  patch.dict(local.ARTIFACTS,{'qwen3.gguf':('https://example.invalid',hashlib.sha256(b'GGUF').hexdigest(),4)}),
                  patch.object(local.subprocess,'Popen')]:
            self.spawn=p.start()
            self.addCleanup(p.stop)
        self.setup=local.Setup(self.base/'test.db')
        self.addCleanup(self.setup.close)

    def test_no_implicit_download(self):
        self.assertFalse(self.setup.handle('localStatus',{})['model'])
        for gpu in (True,False):
            with self.assertRaises(local.Error):
                self.setup.handle('localApply',dict(gpu=gpu))
        self.spawn.assert_not_called()

    def simulate(self,data):
        proc=self.spawn.return_value.__enter__.return_value
        proc.returncode=0
        def complete():
            args=self.spawn.call_args.args[0]
            Path(args[args.index('-o')+1]).write_bytes(data)
            return 0
        proc.poll.side_effect=complete
        self.setup.fetch('qwen3.gguf')

    def test_valid(self):
        self.simulate(b'GGUF')
        self.assertTrue(self.setup.status()['model'])
        self.assertEqual(self.target.read_bytes(),b'GGUF')

    def test_invalid(self):
        with self.assertRaisesRegex(local.Error,'校验'):
            self.simulate(b'junk')
        self.assertEqual(list(self.base.iterdir()),[])

    def test_cancel(self):
        self.setup.handle('localCancel',{})
        with self.assertRaisesRegex(local.Error,'取消'):
            self.simulate(b'GGUF')
        self.assertEqual(list(self.base.iterdir()),[])
