import tempfile
import unittest
from pathlib import Path
from agent import DEFAULT_PROFILE, DEMO_PROFILE, canonical_url, extracted_skills, match, draft, validate_job
from store import Store

JOB = dict(title="Machine Learning Intern", company="Example Labs", description="Python, machine learning, pandas, Git and PyTorch are desirable for this internship.", source="LinkedIn", location="Remote India", type="Internship", url="https://www.linkedin.com/jobs/view/123/?utm_source=test")

class Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Store(Path(self.temp.name)/"test.db")
    def tearDown(self):
        self.temp.cleanup()
    def test_aliases_and_boundaries(self):
        self.assertEqual(extracted_skills("sklearn, Python, MySQL, C++, JavaScript"), {"scikit-learn","Python","SQL","C++","JavaScript"})
        self.assertNotIn("Java",extracted_skills("JavaScript"))
    def test_matches(self):
        m=match(DEMO_PROFILE,JOB)
        self.assertIn("Python",m["matched"])
        self.assertIn("PyTorch",m["missing"])
        self.assertGreater(m["score"],50)
        self.assertEqual(match(DEFAULT_PROFILE,JOB)["score"],0)
    def test_seniority(self):
        j={**JOB,"title":"Senior ML Engineer","description":"Requires 5 years of experience in Python and machine learning."}
        self.assertLessEqual(match(DEMO_PROFILE,j)["score"],49)
    def test_type_cap(self):
        p={**DEMO_PROFILE,"type":"Full-time"}
        self.assertLessEqual(match(p,JOB)["score"],49)
    def test_draft_no_fabricated_skill(self):
        d=draft(DEMO_PROFILE,JOB,match(DEMO_PROFILE,JOB))
        self.assertIn("Demo Student",d)
        self.assertNotIn("PyTorch",d)
    def test_url(self):
        self.assertEqual(canonical_url(JOB["url"]),"https://www.linkedin.com/jobs/view/123/")
        for u in ("javascript:alert(1)","http://linkedin.com","https://user:pass@linkedin.com"):
            with self.assertRaises(ValueError):canonical_url(u)
        with self.assertRaises(ValueError):validate_job({**JOB,"url":"https://linkedin.com.evil.test/"})
    def test_duplicate(self):
        self.assertIsNotNone(self.db.add(JOB))
        self.assertIsNone(self.db.add({**JOB,"url":"https://www.linkedin.com/jobs/view/123/?utm_medium=other"}))
    def test_agent_workflow(self):
        self.db.save_profile(DEMO_PROFILE)
        self.db.demo()
        r=self.db.run()
        self.assertEqual(r["reviewed"],5)
        self.assertGreater(r["prepared"],0)
        j=next(j for j in self.db.jobs() if j["status"]=="Prepared")
        self.assertTrue(j["draft"])
        self.assertEqual(self.db.run()["prepared"],0)
        with self.assertRaises(ValueError):self.db.set_status(j["id"],"Applied")
        self.assertEqual(self.db.set_status(j["id"],"Applied",True)["status"],"Applied")
        self.assertTrue(self.db.get(j["id"])["applied"])
        self.assertIn("Applied",self.db.export())
    def test_clear_demo(self):
        self.db.demo()
        self.assertEqual(len(self.db.jobs()),5)
        self.assertEqual(self.db.clear_demo()["removed"],5)
        self.assertEqual(self.db.profile(),DEFAULT_PROFILE)
    def test_missing_profile(self):
        self.db.add(JOB)
        with self.assertRaises(ValueError):self.db.run()
    def test_csv_formula_sanitized(self):
        self.db.add({**JOB,"company":"=CMD()"})
        self.assertIn("'=CMD()",self.db.export())
    def test_import_validation(self):
        with self.assertRaises(ValueError):self.db.import_csv("a,b\n1,2")
        self.assertEqual(self.db.demo()["added"],5)
        self.assertEqual(self.db.demo()["duplicates"],5)

if __name__=="__main__":
    unittest.main()
