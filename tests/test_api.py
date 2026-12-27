import json
import tempfile
import threading
import unittest
from pathlib import Path
from http.server import ThreadingHTTPServer
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from app import Handler,TOKEN
from store import Store

class APITests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
        self.server.store=Store(Path(self.temp.name)/"test.db")
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True)
        self.thread.start()
        self.url=f"http://127.0.0.1:{self.server.server_port}"
    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.thread.join();self.temp.cleanup()
    def request(self,path,data=None,token=True):
        headers={"X-ApplyPilot-Token":TOKEN} if token else {}
        payload=None
        if data is not None:
            headers["Content-Type"]="application/json"
            payload=json.dumps(data).encode()
        with urlopen(Request(self.url+path,data=payload,headers=headers),timeout=3) as r:
            return r.read()
    def test_static(self):
        self.assertIn(b"ApplyPilot",self.request("/"))
        self.assertIn(TOKEN.encode(),self.request("/"))
        self.assertIn(b"function render",self.request("/main.js"))
    def test_token(self):
        with self.assertRaises(HTTPError) as ctx:self.request("/api/state",token=False)
        self.assertEqual(ctx.exception.code,403)
    def test_roundtrip(self):
        self.assertEqual(json.loads(self.request("/api/demo",{}))["added"],5)
        self.assertGreater(json.loads(self.request("/api/run",{}))["prepared"],0)
        jobs=json.loads(self.request("/api/state"))["jobs"]
        j=next(j for j in jobs if j["status"]=="Prepared")
        self.assertIn(b"COVER LETTER DRAFT",self.request(f"/api/jobs/{j['id']}/packet"))
        self.assertIn(b"match_score",self.request("/api/export"))
        self.assertEqual(json.loads(self.request(f"/api/jobs/{j['id']}/status",{"status":"Applied","confirmed":True}))["status"],"Applied")
        self.assertEqual(json.loads(self.request("/api/clear-demo",{}))["removed"],5)

if __name__=="__main__":
    unittest.main()
