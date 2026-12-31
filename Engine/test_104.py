"""No real input, user profile or Player changes."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import graphics



class Release(unittest.TestCase):
    def test_graphics(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(graphics,"busy",return_value=False) as busy:
            root=Path(temp)
            xml=root/"settings.xml"
            raw=b'<roblox><int name="FramerateCap">60</int><token name="SavedQualityLevel">5</token><other>7</other></roblox>'
            xml.write_bytes(raw)
            self.assertEqual(graphics.change(root,[15,1],xml),[15,1])
            busy.return_value=True
            with self.assertRaises(RuntimeError):
                graphics.change(root,[120,10],xml)
            self.assertEqual(graphics.read(xml.read_bytes()),[15,1])
            busy.return_value=False
            graphics.change(root,None,xml)
            self.assertEqual(xml.read_bytes(),raw)

if __name__=="__main__":
    unittest.main()
