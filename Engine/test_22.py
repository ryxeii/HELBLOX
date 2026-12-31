# SPDX-License-Identifier: GPL-3.0-only
from pathlib import Path
import base64,hashlib,json,tempfile,unittest
from unittest.mock import patch
from Crypto.PublicKey import ECC
from Crypto.Signature import eddsa
import updates
from discovery import query

class ReleaseTests(unittest.TestCase):
    def test_numeric(self):
        self.assertGreater(updates.version("v2.10"),updates.version("2.9"))
        self.assertGreater(updates.version("2.2"),updates.version("2.0.1"))
        with self.assertRaises(ValueError):updates.version("v2.2-rc")

    def test_private_input(self):
        self.assertFalse(query("https://www.roblox.com/share?code=example"))
        self.assertFalse(query("12345"))
        self.assertEqual(query(" Rivals "),"Rivals")

    def test_update(self):
        with patch.object(updates,"REPOSITORY",""),patch.object(updates,"request") as get:
            with self.assertRaises(ValueError):updates.latest()
            get.assert_not_called()
        secret=ECC.generate(curve="Ed25519")
        public=base64.b64encode(secret.public_key().export_key(format="raw")).decode()
        with patch.object(updates,"REPOSITORY","test/test"),patch.object(updates,"PUBLIC_KEY",public),tempfile.TemporaryDirectory() as work:
            folder=Path(work)
            target=folder/updates.BINARY
            target.write_bytes(b"old")
            body=json.dumps(dict(product="HELBLOX Windows x64",version="99.0",sha256=hashlib.sha256(b"new").hexdigest())).encode()
            sig=eddsa.new(secret,"rfc8032").sign(body)
            with self.assertRaises(ValueError):updates.verify(body+b" ",sig)
            (folder/"release.json").write_bytes(body)
            (folder/"release.sig").write_bytes(sig)
            candidate=folder/"candidate.bin"
            candidate.write_bytes(b"tampered")
            with self.assertRaises(ValueError):updates.install(folder,target,lambda _:self.fail())
            candidate.write_bytes(b"new")
            with self.assertRaises(RuntimeError):updates.install(folder,target,lambda _:False)
            self.assertEqual(target.read_bytes(),b"old")
            backup=updates.install(folder,target,lambda _:True)
            self.assertEqual(target.read_bytes(),b"new")
            self.assertEqual((backup/updates.BINARY).read_bytes(),b"old")
