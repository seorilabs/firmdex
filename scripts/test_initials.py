import unittest

from initials import GROUPS, initial


class InitialTest(unittest.TestCase):
    def test_korean(self):
        self.assertEqual(initial("삼성전자"), "ㅅ")
        self.assertEqual(initial("가온칩스"), "ㄱ")
        self.assertEqual(initial("힘스"), "ㅎ")
        self.assertEqual(initial("힣"), "ㅎ")

    def test_tense_consonants_join_plain_ones(self):
        self.assertEqual(
            [initial(n) for n in ("까뮤", "따봉", "빵집", "쌍용", "짜장")],
            ["ㄱ", "ㄷ", "ㅂ", "ㅅ", "ㅈ"],
        )

    def test_latin_and_digits(self):
        for name in ("SK하이닉스", "３S", "3S", "NAVER"):
            self.assertEqual(initial(name), "영문·숫자")

    def test_company_prefix(self):
        for name in ("㈜한화", "(주)한화", "주식회사 한화", " 한화"):
            self.assertEqual(initial(name), "ㅎ")

    def test_every_result_has_a_page(self):
        self.assertEqual(len(GROUPS), 15)
        self.assertEqual(len(set(GROUPS)), 15)
        for code in range(ord("가"), ord("힣") + 1, 588):
            self.assertIn(initial(chr(code)), GROUPS)


if __name__ == "__main__":
    unittest.main()
