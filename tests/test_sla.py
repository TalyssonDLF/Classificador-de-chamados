import unittest
from sla import calculate

class SLATests(unittest.TestCase):
    def test_on_track(self):
        self.assertEqual(calculate(1000, 1, now=1001)["resolution_status"], "on_track")

    def test_warning(self):
        self.assertEqual(calculate(1000, 0, now=1000+3*3600+1)["resolution_status"], "warning")

    def test_breach(self):
        self.assertEqual(calculate(1000, 0, now=1000+5*3600)["resolution_status"], "breached")

    def test_completed_late(self):
        self.assertEqual(calculate(1000, 0, first_response=1000+3601,
                                   resolved=1000+2*3600, now=1000+10*3600)["response_status"], "breached")
        self.assertEqual(calculate(1000, 0, resolved=1000+2*3600,
                                   now=1000+10*3600)["resolution_status"], "met")

if __name__ == "__main__":
    unittest.main()
