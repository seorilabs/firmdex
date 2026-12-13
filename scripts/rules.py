import re
def estimate(month,n,amount):
    if n<10:return None
    if not '2025-07'<=month<='2027-06':raise ValueError('기준 갱신 필요')
    rate=90 if month<'2026' else 95 if month<'2027' else 100
    low,high=(400000,6370000) if month<'2026-07' else (410000,6590000)
    monthly=amount*1000/(n*rate)
    if low<=monthly<=high:return round(monthly*12/1e6)
def public_name(s):
    return s and not re.search(r'@|01[016789]\d{7,8}|\d{6}[1-4]\d{6}',re.sub(r'[.()\s-]','',s))
