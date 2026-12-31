"""Isolated Windows user profiles; no real config writes or application launches."""
import json,sys,subprocess,unittest,tempfile,os,hashlib,shutil,tomllib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
NAME="design-reconstruction-studio"
@unittest.skipUnless(os.name=="nt","Windows setup only")
class TestInstall(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.home=Path(t.name)/"模拟 用户"
        self.home.mkdir()
        self.local=self.home/"Local"
        self.cd=self.home/".codex"
        self.cd.mkdir()
        self.cfg=self.cd/"config.toml"
        self.base=self.local/"DesignReconstructionStudio/station"
        self.skill=self.home/".agents"/"skills"/NAME
        self.env=dict(os.environ,USERPROFILE=str(self.home),HOME=str(self.home),LOCALAPPDATA=str(self.local),CODEX_HOME=str(self.cd))
        self.py=[sys.executable,"-I","-B","-X","utf8"]
        result=subprocess.check_output(self.py+["-c","from pathlib import Path;print(Path.home())"],env=self.env,encoding="utf8")
        self.assertEqual(Path(result.strip()),self.home)
        self.blender=self.home/"blender.exe"
        self.blender.write_bytes(b"fixture only, do not launch")
        self.args=[]
        for k in ("max","sketchup","autocad","autocad_template","ae","blender"):
            self.args.extend(["--set",k+"="+(str(self.blender) if k=="blender" else "")])
    def call(self,*extra,code=0):
        res=subprocess.run(self.py+[str(ROOT/"scripts/setup.py"),*extra,*self.args],env=self.env,cwd=self.home,capture_output=True,encoding="utf8",timeout=75)
        self.assertEqual(res.returncode,code,res.stdout+res.stderr)
        return res.stdout+res.stderr
    def test_clean_and_repeat(self):
        self.cfg.write_bytes(b"# keep\n[unrelated]\ntext = 'before'\n")
        self.assertIn('"create"',self.call("plan"))
        self.assertFalse(self.skill.exists())
        self.assertIn("Handshake:",self.call("install"))
        self.assertTrue((self.skill/"SKILL.md").exists())
        cfg=self.cfg.read_bytes()
        self.assertTrue(cfg.startswith(b"# keep\n"))
        self.assertIn('"keep"',self.call("install"))
        self.assertEqual(self.cfg.read_bytes(),cfg)
        self.assertIn("design_studio",tomllib.loads(cfg.decode())["mcp_servers"])
    def test_partial(self):
        self.call("install")
        f=self.base/"studio/apps.json"
        old={"custom":"untouched","max":"old max","ae":""}
        f.write_text(json.dumps(old))
        cfg=self.cfg.read_bytes()
        self.assertIn('"supplement"',self.call("install"))
        self.assertEqual(json.loads(f.read_text("utf8")),{**old,"blender":str(self.blender)})
        self.assertEqual(cfg,self.cfg.read_bytes())
        self.assertEqual(len(list(f.parent.glob("apps.*.bak"))),1)
    def test_blocked(self):
        for entry in ("[mcp_servers.design_studio]\nenabled=false\n","[mcp_servers.blender]\nenabled=false\n",
                "[mcp_servers.custom]\ncommand='anything'\n[mcp_servers.design_studio]\ndisabled_tools=['run_batch']\n"):
            self.cfg.write_text(entry,"utf8")
            prev=self.cfg.read_bytes()
            self.call("install")
            self.assertFalse(self.base.exists())
            self.assertEqual(prev,self.cfg.read_bytes())
    def test_disabled_skill(self):
        self.cfg.write_text('[[skills.config]]\npath="'+self.skill.as_posix()+'"\nenabled=false\n',"utf8")
        self.call("install",code=1)
        self.assertFalse(self.skill.exists())
    def test_interactive_policy_is_opt_in_and_inherits_denials(self):
        policy=self.cd/(NAME+".json")
        for key in ("skill","max","design_studio","live","interactive"):
            with self.subTest(key=key):
                policy.write_text(json.dumps({"blocked":[key]}),"utf8")
                plan=json.loads(self.call("plan"))
                self.assertEqual(plan["interactive"],"blocked")
                self.assertIn("interactive",plan["blocked"])
                if key=="interactive":
                    self.assertNotIn("live",plan["blocked"])
                    self.assertNotIn("max",plan["blocked"])
        policy.write_text('{"provided":["interactive"]}',"utf8")
        self.assertIn("external",json.loads(self.call("plan"))["interactive"])
        policy.write_text('{}',"utf8")
        self.assertIn("opt-in",json.loads(self.call("plan"))["interactive"])
        self.assertFalse(self.skill.exists())
        self.assertFalse(self.base.exists())
    def test_external_policy(self):
        alt=self.home/"client.json"
        alt.write_text('{"mcpServers":{"blender-mcp":{"command":"keep"}}}')
        out=self.call("install","--client-config",str(alt))
        self.assertIn("external: verify",out)
        self.assertFalse(self.cfg.exists())
        self.assertFalse(self.base.exists())
    def test_ambiguous_empty(self):
        self.call("install")
        f=self.base/"studio/apps.json"
        f.write_bytes(b'{"blender":""}')
        self.assertIn("empty setting",self.call("install"))
        self.assertEqual(f.read_bytes(),b'{"blender":""}')
        (self.cd/(NAME+".json")).write_text('{"blocked":["blender"],"confirmed_missing":["blender"]}')
        self.call("install")
        self.assertEqual(f.read_bytes(),b'{"blender":""}')
    def test_bad_config(self):
        self.cfg.write_bytes(b"[bad")
        self.call("install",code=1)
        self.assertFalse(self.skill.exists())
        self.assertEqual(self.cfg.read_bytes(),b"[bad")
    def test_standalone(self):
        self.assertIn("Handshake:",self.call("install","--standalone"))
        self.assertFalse(self.cfg.exists())
        self.assertTrue((self.base/"deploy/mcp-config.json").is_file())
    def test_modified_skill(self):
        self.skill.mkdir(parents=True)
        (self.skill/"SKILL.md").write_bytes(b"mine")
        self.call("install",code=1)
        self.assertEqual((self.skill/"SKILL.md").read_bytes(),b"mine")
        self.assertFalse(self.base.exists())
    def test_project_disables_server(self):
        nested=self.home/"project"/".codex"
        nested.mkdir(parents=True)
        (nested/"config.toml").write_text("[mcp_servers.design_studio]\nenabled=false\n",encoding="utf8")
        self.call("install","--project",str(nested.parent))
        self.assertFalse(self.base.exists())
        self.assertFalse(self.cfg.exists())
    def test_existing_restricted_service(self):
        self.call("install")
        cfg=self.cfg.read_bytes().replace(b"[mcp_servers.design_studio]","[mcp_servers.design_studio]\ndisabled_tools=['run_batch']".encode())
        self.cfg.write_bytes(cfg)
        f=self.base/"studio/apps.json"
        f.write_bytes(b"{}")
        self.assertIn("run_batch",self.call("install"))
        self.assertEqual(f.read_bytes(),b"{}")
        self.assertEqual(self.cfg.read_bytes(),cfg)
    def test_missing_only_with_specific_consent(self):
        self.call("install")
        f=self.base/"studio/apps.json"
        f.write_bytes(b'{"blender":"","max":"kept"}')
        (self.cd/(NAME+".json")).write_text('{"confirmed_missing":["blender"]}')
        self.call("install")
        self.assertEqual(json.loads(f.read_text("utf8")),{"max":"kept","blender":str(self.blender)})
if __name__=="__main__":unittest.main(verbosity=2)
