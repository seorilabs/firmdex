"""First-letter groups for the filing lists. The order fixes each page address."""

import re
import unicodedata

LEADS = "ㄱㄱㄴㄷㄷㄹㅁㅂㅂㅅㅅㅇㅈㅈㅊㅋㅌㅍㅎ"
OTHER = "영문·숫자"
GROUPS = [*dict.fromkeys(LEADS), OTHER]


def initial(name):
    name = unicodedata.normalize("NFKC", name)
    first = re.sub(r"주식회사|\(주\)|\s", "", name)[:1]
    if "가" <= first <= "힣":
        return LEADS[(ord(first) - ord("가")) // 588]
    return OTHER
