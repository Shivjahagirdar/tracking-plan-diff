"""The browser demo runs a JavaScript port of the scanner. This checks it gives the same summary as the CLI."""
import json, os, re, shutil, subprocess, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import tracking_plan_diff as tpd  # noqa: E402

FX = os.path.join(HERE, "fixtures")
APP = os.path.join(FX, "app")


@unittest.skipUnless(shutil.which("node"), "node not installed")
class DemoParity(unittest.TestCase):
    def test_same_summary_as_cli(self):
        html = open(os.path.join(ROOT, "demo", "index.html"), encoding="utf-8").read()
        core = re.search(r"// CORE START.*?// CORE END", html, re.S).group(0)
        files = []
        for d, _, fs in os.walk(APP):
            for f in sorted(fs):
                p = os.path.join(d, f)
                files.append([os.path.relpath(p, APP), open(p, encoding="utf-8").read()])
        js = core + """
const files = %s; const plan = CORE.planFromCsv(%s);
let calls = [], dyn = []; for (const [f, t] of files) { const s = CORE.scan(t, f); calls = calls.concat(s.calls); dyn = dyn.concat(s.dyn); }
console.log(JSON.stringify(CORE.compare(plan, calls, dyn, "snake").summary));
""" % (json.dumps(files), json.dumps(open(os.path.join(FX, "plan.csv")).read()))
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as fh:
            fh.write(js)
        try:
            out = subprocess.run(["node", fh.name], capture_output=True, text=True, check=True).stdout
        finally:
            os.unlink(fh.name)
        calls, dyn = tpd.scan(APP)
        py = tpd.compare(tpd.load_plan(os.path.join(FX, "plan.csv")), calls, dyn, "snake")["summary"]
        self.assertEqual(json.loads(out), py)


if __name__ == "__main__":
    unittest.main()
