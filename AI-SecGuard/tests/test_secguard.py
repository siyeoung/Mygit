"""Portable stdlib tests; run from repo root after installing requirements."""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request
import urllib.error
from pathlib import Path
from unittest.mock import patch
from secguard.rules import evaluate
from secguard.fixtures import sample
from secguard.schema import Evidence
from secguard import ai

class RuleTests(unittest.TestCase):
    def test_vulnerable(self):
        report=evaluate(sample("vulnerable"))
        self.assertEqual(report["coverage"],100)
        self.assertEqual(report["score"],39)
        self.assertEqual({f["id"] for f in report["findings"] if f["status"]=="fail"},
                         {"SSH-01","SSH-02","SSH-04","ACC-01","FIM-01","POL-01"})
    def test_hardened(self):
        report=evaluate(sample("hardened"))
        self.assertEqual(report["score"],100)
        self.assertTrue(all(f["status"]=="pass" for f in report["findings"]))
    def test_unknown(self):
        report=evaluate({})
        self.assertIsNone(report["score"])
        self.assertEqual(report["coverage"],0)
        self.assertTrue(all(f["status"]=="unknown" for f in report["findings"]))
        part=evaluate({"uid0_count":1})
        self.assertEqual((part["score"],part["coverage"]),(100,10))
    def test_modes(self):
        def status(mode):
            report=evaluate({"shadow_mode":{"mode":mode,"uid":0,"regular":True}})
            return next(f["status"] for f in report["findings"] if f["id"]=="FIM-02")
        self.assertEqual(status(0o640),"pass")
        self.assertEqual(status(0o644),"fail")
    def test_strict_schema(self):
        with self.assertRaises(ValueError):Evidence.model_validate(sample("vulnerable"))
        with self.assertRaises(ValueError):Evidence.model_validate({"schema_version":1,"origin":"linux_collector","uid0_count":"1"})
        with self.assertRaises(ValueError):Evidence.model_validate({"schema_version":1,"origin":"linux_collector","password":"secret"})
    def test_ai_mock_uses_rule_facts(self):
        from unittest.mock import MagicMock
        response=MagicMock(status=200)
        response.read.return_value=b'{"response":"review suggestion"}'
        report=evaluate(sample("vulnerable"));report["asset_name"]="DO_NOT_SEND_THIS";report["address"]="DO_NOT_SEND_IP"
        with patch.dict(os.environ,{"SECGUARD_OLLAMA_MODEL":"test-model"}), patch("secguard.ai.http.client.HTTPConnection") as connection:
            conn=connection.return_value
            conn.getresponse.return_value=response
            result=ai.analyze(report)
            self.assertEqual(result["text"],"review suggestion")
            self.assertEqual(connection.call_args.args,("127.0.0.1",11434))
            body=json.loads(conn.request.call_args.args[2])
            self.assertIn("SSH-01",body["prompt"])
            self.assertNotIn("DO_NOT_SEND",body["prompt"])

class APITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0));port=sock.getsockname()[1]
        cls.url=f"http://127.0.0.1:{port}"
        cls.proc=subprocess.Popen([sys.executable,"-m","uvicorn","secguard.app:app","--host","127.0.0.1","--port",str(port),"--no-proxy-headers","--log-level","warning"],
                                  env={**os.environ,"SECGUARD_DB":str(Path(cls.tmp.name)/"test.db"),"SECGUARD_OLLAMA_MODEL":""},
                                  stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        for _ in range(70):
            try:
                if cls.request("GET","/api/health")[0]==200:break
            except OSError:time.sleep(.1)
        else:
            cls.tearDownClass()
            raise RuntimeError("API server did not start")
    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        try:cls.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:cls.proc.kill();cls.proc.wait()
        cls.tmp.cleanup()
    @classmethod
    def request(cls,method,path,body=None,headers=None):
        data=json.dumps(body if body is not None else {}).encode() if method!="GET" else None
        h={"Content-Type":"application/json","X-SecGuard":"local"}
        h.update(headers or {})
        req=urllib.request.Request(cls.url+path,data=data,headers=h,method=method)
        try:r=urllib.request.urlopen(req,timeout=5)
        except urllib.error.HTTPError as err:r=err
        with r:
            raw=r.read()
            return r.status,json.loads(raw) if r.headers.get("Content-Type","").startswith("application/json") else raw
    def test_01_workflow(self):
        code,data=self.request("GET","/api/dashboard");self.assertEqual(code,200)
        self.assertEqual(len(data["assets"]),2)
        code,asset=self.request("POST","/api/assets",{"name":"test","address":"local","kind":"demo"})
        self.assertEqual(code,201);aid=asset["id"]
        code,result=self.request("POST",f"/api/assets/{aid}/demo-scan",{"scenario":"vulnerable"});self.assertEqual(code,201)
        sid=result["id"];code,report=self.request("GET",f"/api/scans/{sid}");self.assertEqual(code,200)
        self.assertEqual(report["source"],"demo:vulnerable")
        status,state=self.request("PATCH",f"/api/scans/{sid}/findings/SSH-01",{"state":"resolved"});self.assertEqual(status,200)
        _,r=self.request("GET",f"/api/scans/{sid}");self.assertEqual(r["score"],report["score"])
        self.assertEqual(r["findings"][0]["state"],"resolved")
        status,new=self.request("POST",f"/api/assets/{aid}/demo-scan",{"scenario":"hardened"});self.assertEqual(status,201)
        _,r=self.request("GET",f"/api/scans/{new['id']}");self.assertEqual(r["score"],100)
        self.assertEqual(self.request("DELETE",f"/api/assets/{aid}")[0],200)
        self.assertEqual(self.request("GET",f"/api/scans/{sid}")[0],404)
    def test_02_import(self):
        _,asset=self.request("POST","/api/assets",{"name":"Linux","kind":"linux"})
        aid=asset["id"]
        self.assertEqual(self.request("POST",f"/api/assets/{aid}/demo-scan",{"scenario":"hardened"})[0],400)
        self.assertEqual(self.request("POST",f"/api/assets/{aid}/import",sample("hardened"))[0],422)
        code,scan=self.request("POST",f"/api/assets/{aid}/import",{"schema_version":1,"origin":"linux_collector","uid0_count":1})
        self.assertEqual(code,201)
        _,report=self.request("GET",f"/api/scans/{scan['id']}")
        self.assertEqual(report["coverage"],10);self.assertEqual(report["score"],100)
        self.assertEqual(sum(f["status"]=="unknown" for f in report["findings"]),9)
        self.assertEqual(self.request("DELETE",f"/api/assets/{aid}")[0],200)
    def test_03_guard(self):
        self.assertEqual(self.request("POST","/api/assets",{"name":"bad","kind":"demo"},headers={"Origin":"http://attacker.invalid"})[0],403)
        self.assertEqual(self.request("GET","/api/dashboard",headers={"Host":"attacker.invalid"})[0],403)
        self.assertEqual(self.request("POST","/api/assets",{"name":"bad","kind":"demo"},headers={"X-SecGuard":"wrong"})[0],403)
        self.assertEqual(self.request("POST","/api/assets",{"name":"a"*70000,"kind":"demo"})[0],413)
    def test_04_static(self):
        for path in ("/","/app.js","/style.css","/openapi.json"):
            self.assertEqual(self.request("GET",path)[0],200)
    def test_05_ai_disabled(self):
        self.assertEqual(self.request("POST","/api/scans/1/ai")[0],400)

if __name__=="__main__":unittest.main()
