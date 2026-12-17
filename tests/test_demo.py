import os, unittest

ROOT = os.path.join(os.path.dirname(__file__), "..")

class TestDemoInSync(unittest.TestCase):
    def test_demo_runs_the_real_agent(self):
        # The demo page runs demo/agent.py in the browser; it must be the repo's code.
        # If this fails, run: python3 demo/build.py
        for name in ("agent.py", "llm.py"):
            with open(os.path.join(ROOT, "app", name)) as a, open(os.path.join(ROOT, "demo", name)) as d:
                self.assertEqual(a.read(), d.read(), name)

if __name__ == "__main__":
    unittest.main()
