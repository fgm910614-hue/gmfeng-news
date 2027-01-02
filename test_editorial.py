import unittest
from editorial_checks import review
from news_quality import editorial_score

class Editorial(unittest.TestCase):
    def test_jan1_duration(self):
        row=dict(summary="The war will mark its fifth anniversary in February with no sign the fighting is coming to an end, despite occasional compromises.",summary_zh="战争将在2月的五周年之际结束")
        review(row)
        self.assertIn('仍无结束迹象',row['summary_zh'])

    def test_jan2(self):
        for title,expected in [
            ('Trump Meets National-Security Team on Iran as Potential Strikes Loom','美国国家安全团队'),
            ('Russia Doubles Attacks on Naftogaz Facilities to 506 in 2026','增至506次'),
            ("Magnitude 6 earthquake strikes off Indonesia's Java island",'附近海域'),
            ('A Page in the History Book Kazakhstan Would Have Us Forget','希望我们忘记'),
            ('One killed and two injured in Russian attack on car in Sloviansk during New Year ceasefire','斯洛维扬斯克')]:
            row=dict(title=title)
            review(row)
            self.assertIn(expected,row['title_zh'])
        row=dict(summary="President Donald Trump warned Tehran the U.S. would obliterate its infrastructure if the regime retaliates by targeting regional energy assets.")
        review(row)
        self.assertIn('如果伊朗',row['summary_zh'])
        self.assertIn('美国将摧毁伊朗',row['summary_zh'])
