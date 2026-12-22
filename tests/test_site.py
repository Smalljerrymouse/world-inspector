from unittest import TestCase
from tools.site_demo import scenarios


class OnlineExample(TestCase):
    def test_outcomes(self):
        reports = scenarios()
        self.assertEqual(reports['unsafe']['plan']['stats']['rescue'], 64)
        self.assertEqual(reports['unsafe']['diff']['stats']['decreased'], 64)
        self.assertEqual(reports['safe']['diff']['stats']['decreased'], 0)
        self.assertEqual(reports['safe']['diff']['stats']['possible'], 64)
        self.assertEqual(reports['safe']['package']['stats']['errors'], 0)
