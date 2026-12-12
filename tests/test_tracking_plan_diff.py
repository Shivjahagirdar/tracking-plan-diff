import json, os, subprocess, sys, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import tracking_plan_diff as tpd  # noqa: E402

FX = os.path.join(HERE, "fixtures")
APP = os.path.join(FX, "app")
PLAN = os.path.join(FX, "plan.json")
SCRIPT = os.path.join(ROOT, "tracking_plan_diff.py")


def run():
    calls, dyn = tpd.scan(APP)
    return tpd.compare(tpd.load_plan(PLAN), calls, dyn, "snake")


class Plan(unittest.TestCase):
    def test_json_and_csv_plans_match(self):
        self.assertEqual(tpd.load_plan(PLAN), tpd.load_plan(os.path.join(FX, "plan.csv")))

    def test_mapping_and_list_shapes(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "p.json")
            json.dump({"a_b": ["x"], "c_d": []}, open(p, "w"))
            self.assertEqual(tpd.load_plan(p), {"a_b": {"x"}, "c_d": set()})
            json.dump(["a_b", {"name": "c_d", "properties": [{"name": "y"}]}], open(p, "w"))
            self.assertEqual(tpd.load_plan(p), {"a_b": set(), "c_d": {"y"}})

    def test_csv_without_event_column_errors(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "p.csv"); open(p, "w").write("foo,bar\n1,2\n")
            with self.assertRaises(ValueError):
                tpd.load_plan(p)


class Scan(unittest.TestCase):
    def setUp(self):
        self.calls, self.dyn = tpd.scan(APP)
        self.events = sorted(c["event"] for c in self.calls)

    def test_finds_literal_calls_across_sdks_and_languages(self):
        self.assertEqual(self.events, sorted(["signup_started", "signup_completed", "Signup Completed",
            "checkout_started", "checkout_complete", "add_to_cart", "subscription_cancelled"]))

    def test_top_level_property_keys_only(self):
        c = next(c for c in self.calls if c["event"] == "checkout_started")
        self.assertEqual(c["properties"], ["cart_value", "currency", "items"])
        s = next(c for c in self.calls if c["event"] == "signup_started")
        self.assertEqual(s["properties"], ["experiment", "plan", "source"])
        p = next(c for c in self.calls if c["event"] == "subscription_cancelled")
        self.assertEqual(p["properties"], ["reason"])

    def test_dynamic_calls_reported_not_guessed(self):
        snippets = " ".join(d["snippet"] for d in self.dyn)
        self.assertIn("track(name", snippets)
        self.assertIn("page_${slug}", snippets)
        self.assertEqual(len(self.dyn), 2)  # definitions of track() are not calls

    def test_line_numbers(self):
        c = next(c for c in self.calls if c["event"] == "add_to_cart")
        self.assertEqual((c["file"].replace(os.sep, "/"), c["line"]), ("src/checkout.js", 4))


class Compare(unittest.TestCase):
    def setUp(self):
        self.r = run()
        self.s = self.r["summary"]

    def test_unplanned(self):
        self.assertEqual([u["event"] for u in self.r["unplanned"]], ["Signup Completed", "add_to_cart", "checkout_complete"])

    def test_did_you_mean(self):
        u = {x["event"]: x for x in self.r["unplanned"]}
        self.assertEqual(u["Signup Completed"]["did_you_mean"], ["signup_completed"])
        self.assertEqual(u["checkout_complete"]["did_you_mean"], [])

    def test_unimplemented(self):
        self.assertEqual([u["event"] for u in self.r["unimplemented"]], ["report_exported"])

    def test_near_duplicates(self):
        self.assertIn(["Signup Completed", "signup_completed"], [n["names"] for n in self.r["near_duplicate"]])

    def test_naming_convention(self):
        self.assertEqual([n["event"] for n in self.r["naming"]], ["Signup Completed"])
        calls, dyn = tpd.scan(APP)
        self.assertEqual(tpd.compare(tpd.load_plan(PLAN), calls, dyn, "any")["naming"], [])

    def test_unplanned_properties(self):
        self.assertEqual([(p["event"], p["unplanned_properties"]) for p in self.r["unplanned_property"]],
                         [("checkout_started", ["items"]), ("signup_started", ["experiment"])])

    def test_coverage(self):
        self.assertEqual((self.s["matched"], self.s["planned_events"], self.s["coverage_pct"]), (4, 5, 80.0))


class CLI(unittest.TestCase):
    def cli(self, *a):
        return subprocess.run([sys.executable, SCRIPT, *a], capture_output=True, text=True)

    def test_markdown(self):
        out = self.cli(PLAN, APP).stdout
        self.assertIn("# Tracking Plan Diff", out)
        self.assertIn("**4 of 5**", out)

    def test_json(self):
        d = json.loads(self.cli(PLAN, APP, "--json").stdout)
        self.assertEqual(d["summary"]["unplanned"], 3)

    def test_fail_on(self):
        self.assertEqual(self.cli(PLAN, APP, "--fail-on", "unplanned").returncode, 1)
        self.assertEqual(self.cli(PLAN, APP).returncode, 0)
        self.assertEqual(self.cli(PLAN, APP, "--fail-on", "bogus").returncode, 2)

    def test_missing_path(self):
        self.assertEqual(self.cli("/nope.json", APP).returncode, 2)

    def test_clean_repo_passes(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "plan.json"); json.dump(["a_b"], open(p, "w"))
            os.makedirs(os.path.join(d, "src"))
            open(os.path.join(d, "src", "x.js"), "w").write('analytics.track("a_b");\n')
            self.assertEqual(self.cli(p, os.path.join(d, "src"), "--fail-on", ",".join(tpd.CHECKS)).returncode, 0)


if __name__ == "__main__":
    unittest.main()
