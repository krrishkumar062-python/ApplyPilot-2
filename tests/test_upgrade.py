"""Functional checks for ApplyPilot 2. All test data is fictional."""
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from io import BytesIO
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

import semantic
from agent import DEFAULT_PROFILE, DEMO_PROFILE, draft, match
from intake import alerts, discover, parse_resume, pdf_preview
from store import Store

REPORT = """Riya Sample
riya@example.org
Education
B.Tech in Engineering
Skills: Python, SQL, Pandas, Git
Experience
Tested Python scripts for reporting.
Projects
Created a Python dashboard for sales analysis with SQL and Pandas.
Certifications
Example only"""
JOB = dict(title="Data Analyst Intern",company="Example",source="Company",type="Internship",
           location="Bengaluru, India",url="https://example.org/jobs/1234",
           description="Use SQL, Python, and Pandas to analyze and clean datasets. Power BI is useful.")

def sample_pdf():
    doc=PdfWriter()
    page=doc.add_blank_page(width=600,height=780)
    font=DictionaryObject({NameObject("/Type"):NameObject("/Font"),
                           NameObject("/Subtype"):NameObject("/Type1"),NameObject("/BaseFont"):NameObject("/Helvetica")})
    page[NameObject("/Resources")]=DictionaryObject({NameObject("/Font"):DictionaryObject({NameObject("/F"):font})})
    stream=DecodedStreamObject()
    content="BT /F 11 Tf 14 TL 30 740 Td " + " ".join("("+line+") Tj T*" for line in REPORT.splitlines())+" ET"
    stream.set_data(content.encode("ascii"))
    page[NameObject("/Contents")]=stream
    out=BytesIO()
    doc.write(out)
    return out.getvalue()

class UpgradeTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db=Store(Path(tmp.name)/"sample.sqlite3")
    def test_resume(self):
        parsed=parse_resume(REPORT)
        self.assertIn("SQL",parsed["skills"])
        self.assertIn("scripts",parsed["experience"])
        self.assertIn("dashboard",parsed["projects"])
        self.assertNotIn("Example only",parsed["projects"])
    def test_pdf(self):
        parsed=pdf_preview(sample_pdf())
        self.assertEqual(parsed["name"],"Riya Sample")
        self.assertEqual(parsed["email"],"riya@example.org")
        self.assertEqual(self.db.profile(),DEFAULT_PROFILE)
    def test_bad_pdf(self):
        for raw in (b"not a PDF",b"%PDF-1.5 invalid"):
            with self.assertRaises(ValueError):
                pdf_preview(raw)
    def test_meaning(self):
        self.assertGreater(semantic.similarity("forecasting","predictive modelling"),
                           semantic.similarity("forecasting","relational databases")+.35)
        self.assertIn("data preparation",semantic.shared("pandas","data cleaning"))
        self.assertEqual(semantic.similarity("","Python"),0.0)
    def test_link_sources(self):
        jobs=alerts("ML Intern at Example\nBhopal\nhttps://www.linkedin.com/jobs/view/42?trk=view\n"
                    "https://www.linkedin.com/jobs/view/42\n"
                    "Analyst\nExample Research\nDelhi\nhttps://www.naukri.com/job-listings-xyz\n"
                    "https://www.linkedin.com.evil.example/jobs/view/3")
        self.assertEqual([j["source"] for j in jobs],["LinkedIn","Naukri"])
        self.assertEqual(jobs[0]["company"],"Example")
        self.assertEqual(jobs[1]["location"],"Delhi")
    def test_board(self):
        row=dict(title=JOB["title"],id=1234,location={"name":JOB["location"]},company_name="Example",
                 content="&lt;p&gt;Test &amp;amp; learn&lt;/p&gt;",absolute_url=JOB["url"])
        with patch("intake.fetch_board",return_value={"jobs":[row]}):
            self.assertEqual(discover(dict(board="sample",role="analyst",place="India"))["total"],1)
            self.assertEqual(discover(dict(board="sample",place="Mumbai"))["total"],0)
        with patch("intake.fetch_board",return_value=row):
            self.assertEqual(discover(dict(board="sample",id="1234"))["description"],"Test & learn")
    def test_board_format(self):
        for data in [dict(board="foo/bar"),dict(board="https://example.com"),dict(board="example",id="../jobs")]:
            with self.assertRaises(ValueError):
                discover(data)
    def test_draft_choices(self):
        p=parse_resume(REPORT)
        m=match(p,JOB)
        choices=[draft(p,JOB,m,style) for style in ("short","standard","project")]
        self.assertEqual(len(set(choices)),3)
        self.assertIn("dashboard",choices[2])
        self.assertNotIn("Power BI"," ".join(choices))
        with self.assertRaises(ValueError):
            draft(p,JOB,m,"unknown")
    def test_interview_history(self):
        jid=self.db.add(JOB)
        for status in ["Applied","Interview","Interview","Offer"]:
            self.db.set_status(jid,status,True)
        self.assertEqual(self.db.jobs()[0]["interviewed"],1)
        self.assertEqual(self.db.jobs()[0]["status"],"Offer")
    def test_preserve_edits(self):
        self.db.save_profile(parse_resume(REPORT))
        jid=self.db.add(JOB)
        self.db.edit(jid,{"draft":"Already written","notes":"Take notes"})
        self.db.run()
        j=self.db.get(jid)
        self.assertEqual(j["draft"],"Already written")
        self.assertTrue(j["basis"])
    def test_old_profile(self):
        old={k:v for k,v in DEMO_PROFILE.items() if k!="experience"}
        with self.db.conn() as db:
            db.execute("UPDATE profile SET data=? WHERE id=1",(json.dumps(old),))
        self.assertEqual(self.db.profile()["experience"],"")
        self.assertEqual(self.db.profile()["name"],DEMO_PROFILE["name"])

if __name__=="__main__":
    unittest.main()
