import unittest
import tempfile
from pathlib import Path
from agent import DEMO_PROFILE
from store import Store, ROOT
from worker import cycle

class WorkerTest(unittest.TestCase):
    def test_single_cycle_import_and_prepare(self):
        with tempfile.TemporaryDirectory() as d:
            db=Store(Path(d)/"test.db")
            db.save_profile(DEMO_PROFILE)
            out=cycle(db,[ROOT/"examples/demo_jobs.csv"])
            self.assertEqual(out["imports"][0]["added"],5)
            self.assertGreater(out["agent"]["prepared"],0)
            self.assertEqual(cycle(db,[])["agent"]["prepared"],0)

if __name__=="__main__":
    unittest.main()
