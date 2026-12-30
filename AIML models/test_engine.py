import unittest
from demo import cases,normal
from ml import analyze_activity

class Tests(unittest.TestCase):
    def test_levels(self):
        for name,expected in zip(cases,['Low','Moderate','High','Critical','Moderate']):
            with self.subTest(name=name):
                self.assertEqual(analyze_activity(cases[name])['risk_level'],expected)

    def test_approval(self):
        event=cases['Approved backup']
        original=analyze_activity(dict(event,approved_activity=False))
        self.assertLess(analyze_activity(event)['risk_score'],original['risk_score'])

    def test_conflicting_evidence(self):
        event=cases['Bulk download']
        self.assertEqual(analyze_activity(event),analyze_activity(dict(event,approved_activity=True)))

    def test_bad_input(self):
        for change in [dict(files_accessed=-1),dict(download_mb=float('nan')),dict(user_id='unknown'),
                       dict(approved_activity='false'),dict(sensitive_files=11)]:
            with self.assertRaises(ValueError):
                analyze_activity(dict(normal,**change))

    def test_device_history(self):
        self.assertGreater(analyze_activity(dict(normal,device_id='NEW'))['risk_score'],
                           analyze_activity(normal)['risk_score'])

    def test_repeatable(self):
        self.assertEqual(analyze_activity(normal),analyze_activity(normal))
