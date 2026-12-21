"""Conservative CNY estimates. Never add conditional liabilities together."""
import re
import unicodedata
from decimal import Decimal

NUMBER = r"(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]{1,9})(?:\.[0-9]{1,2})?"
RMB = rf"(?:人民币|￥|¥)?({NUMBER})元"
MONTH = re.compile(rf"(?:每月租金|月租金?|租金每月)(?:为|是|[:：])?{RMB}")
COUNT = r"[一二两三四五六七八九十]|[1-9][0-9]?"
WORDS = dict(zip("一二三四五六七八九十两", [*range(1,11),2]))


def _num(value):
    return WORDS[value] if value in WORDS else int(value)


def _cents(value):
    return int(Decimal(value.replace(",", "")) * 100)


def _clean(text):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", text))


def _calculate(clauses, selected):
    bases = {}
    for c in clauses:
        for value in MONTH.findall(_clean(c.text)):
            bases[_cents(value)] = c
    base = next(iter(bases)) if len(bases) == 1 else None
    for c in clauses:
        if selected is not None and c.id != selected:
            continue
        text = _clean(c.text)
        # 费用表达以标点分隔，月租和押金可同条出现。
        for sentence in re.split(r"[。;！？]", text):
            payment = re.search(rf"押({COUNT})付({COUNT})", sentence)
            kind = next((k for k in ("违约金", "押金", "管理费") if k in sentence), None)
            if not kind and not payment:
                continue
            kind = kind or "押金"
            sources = [c]
            cents = None
            formula = ""
            unit = "元"
            period = None
            reason = "缺少明确的金额或计费条件"
            amounts = [_cents(x) for x in re.findall(RMB, MONTH.sub("", sentence))]
            months = re.findall(rf"(?<![零一二两三四五六七八九十\d.])({COUNT})个?月(?:的)?租金", sentence)
            percent = re.findall(r"月租金?的?(\d{1,3}(?:\.\d{1,2})?)%", sentence)
            daily = re.search(rf"每[天日]{RMB},?共计?(\d{{1,3}})[天日]", sentence)
            if re.search(r"不超过|不高于|不低于|至多|至少|上限|最高|最低|暂定|分档|免收|无需|不支付|不收取|不另付|或者|按比例", sentence):
                reason = "约定含上限、例外或不确定条件"
            elif months or payment or percent:
                if not base:
                    reason = "未找到唯一明确的月租金"
                elif len(months) + len(percent) + bool(payment) != 1:
                    reason = "存在多种计算条件"
                else:
                    if bases[base].id != c.id:
                        sources.append(bases[base])
                    if percent:
                        factor = Decimal(percent[0])/100
                        label = percent[0] + "%"
                    else:
                        factor = _num(payment[1] if payment else months[0])
                        label = str(factor)
                    computed = base * factor
                    if computed != int(computed) or any(a != computed for a in amounts):
                        reason = "金额冲突或精度不足，请核对原文"
                    else:
                        cents = int(computed)
                        formula = f"月租 {base/100:,.2f} × {label}"
            elif daily and len(amounts) == 1:
                cents = amounts[0] * int(daily[2])
                formula = f"每天 {daily[1]} × {daily[2]} 天"
            elif len(amounts) == 1 and re.search(rf"{kind}(?:每月|为|是|:|共计|合计|金额为)?{RMB}", sentence):
                cents = amounts[0]
                formula = "条款明示金额"
                if "每月" in sentence:
                    unit = "元/月"
                    term = re.search(r"共计?(\d{1,3})个月", sentence)
                    if term:
                        period = int(term[1])
            result = dict(clause_id=c.id, label=kind, unit=unit, cents=cents, formula=formula,
                          reason="" if cents is not None else reason,
                          sources=[dict(id=s.id, no=s.clause_no) for s in sources])
            yield result
            if payment and cents is not None and base:
                count = _num(payment[2])
                yield dict(result, label="首期租金", cents=base*count, formula=f"月租 {base/100:,.2f} × {count}")
            if period and cents is not None:
                yield dict(result, label=kind+"（约定周期）", cents=cents*period, unit="元",
                           formula=f"每月 {cents/100:,.2f} × {period} 个月")


def calculate_rent(clauses, clause_id=None):
    return list(_calculate(clauses, clause_id))
