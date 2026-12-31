import shutil
import subprocess
import unittest
from pathlib import Path

class WebTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('node'),'Cần Node để kiểm tra JavaScript')
    def test_chart_logic(self):
        root=Path(__file__).resolve().parents[1]
        out=subprocess.run(['node',str(root/'tests/ui_canvas.cjs'),str(root/'web/app.js')],capture_output=True,text=True,check=True)
        self.assertIn('CANVAS_LABELS_',out.stdout)

if __name__=='__main__':unittest.main()
