"""Conservative CNY estimates. Never add conditional liabilities together."""
import re
import unicodedata
from decimal import Decimal

NUMBER = r"(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]{1,9})(?:\.[0-9]{1,2})?"
RMB = rf"(?:人民币|￥|¥)?({NUMBER})元"
MONTH = re.compile(rf"(?:每月租金|月租金?|租金每月)(?:为|是|[:：])?{RMB}")
COUNT = r"十[一二三四五六七八九]?|[一二两三四五六七八九]|[1-9][0-9]?"
WORDS = dict(zip("一二三四五六七八九十两", [*range(1,11),2]))


def _num(value):
    if len(value) == 2 and value.startswith("十"):
        return 10 + WORDS[value[1]]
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
            payment = re.search(rf"押({COUNT})付({COUNT})(?![零一二两三四五六七八九十百0-9.])", sentence)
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
            if (payment and kind != "押金") or len(set(re.findall("违约金|押金|管理费", sentence))) > 1:
                reason = "多项费用混合，需分别核对"
            elif re.search(r"不收|不按|不应|不付|不再|不需|不承担|不超过|不高于|不低于|至多|至少|上限|最高|最低|暂定|分档|免收|无需|不支付|不收取|不另付|或者|按比例", sentence):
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
    rows = list(_calculate(clauses, None))
    keys = {c.id: _clean(c.text) for c in clauses}
    known = [r for r in rows if r["label"] == "押金" and r["cents"] is not None]
    if known:
        if len({r["cents"] for r in known}) > 1:
            for row in known:
                row.update(cents=None, formula="", reason="押金约定不一致，请核对")
        else:
            for row in rows:
                if (row["label"] == "押金" and row["cents"] is None
                        and re.search("扣留全部押金|押金全额不退|扣除全部押金", keys[row["clause_id"]])
                        and row["reason"] == "缺少明确的金额或计费条件"):
                    row.update(cents=known[0]["cents"], formula="可能扣留全部已约定押金", reason="")
                    row["sources"].extend(known[0]["sources"])
    return [r for r in rows if clause_id is None or r["clause_id"] == clause_id]
