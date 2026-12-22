from types import SimpleNamespace
import pytest
from app.services.rent import calculate_rent


def clause(i, text):
    return SimpleNamespace(id=str(i), text=text, clause_no=f"第{i}条")


@pytest.mark.parametrize("rent,text,expected", [
    ("月租金人民币3,200元", "退租支付两个月租金作为违约金", 640000),
    ("月租3500元", "违约金为2个月租金", 700000),
    ("月租金3000元", "押金为一个月租金", 300000),
    ("月租金3000元", "押一付三", 300000),
    ("月租金3000元", "违约金为月租金的25%", 75000),
    ("", "管理费每月180元", 18000),
    ("", "违约金每天20元，共计5天", 10000),
    ("", "押金为1234.56元", 123456),
    ("月租2000元，月租3000元", "押金为一个月租金", None),
    ("", "违约金为两个月租金", None),
    ("月租3000元", "违约金为10%", None),
    ("月租3000元", "违约金按天计算", None),
    ("月租3000元", "押金为一个月租金，即2500元", None),
    ("月租3000元", "押金暂未明确", None),
    ("月租金1000元", "违约金不超过两个月租金", None),
    ("月租金1000元", "押金不予退还", None),
])
def test_rent_examples(rent,text,expected):
    rows=calculate_rent([clause(1,rent),clause(2,text)],"2")
    assert rows[0]["cents"] == expected
    assert rows[0]["sources"] and (rows[0]["formula"] if expected else rows[0]["reason"])
    assert rows[0]["unit"] == ("元/月" if "管理费每月" in text else "元")
    assert rows[0]["sources"][0] == {"id": "2", "no": "第2条"}
    if expected is not None and rent:
        assert {"id": "1", "no": "第1条"} in rows[0]["sources"]

def test_deposit_reference_and_conflict():
    rows = [clause(1,"月租金3200元，押金一个月租金。"), clause(2,"提前退租扣留全部押金，押金不予退还。")]
    outcome = calculate_rent(rows, "2")[0]
    assert outcome["cents"] == 320000
    assert {s["id"] for s in outcome["sources"]} == {"1","2"}
    rows.append(clause(3,"押金为5000元。"))
    assert calculate_rent(rows, "2")[0]["cents"] is None


def test_negative_or_ambiguous_penalty():
    for text in ["不收违约金两个月租金", "违约金为一个月租金或两个月租金",
                 "押金为一个月租金，违约金另行约定", "不按两个月租金收违约金"]:
        assert calculate_rent([clause(1,"月租金2000元"),clause(2,text)],"2")[0]["cents"] is None

def test_payment_count_is_not_a_penalty():
    rent = clause(1, "月租金3000元")
    assert calculate_rent([rent,clause(2,"押一付三，违约金另行约定")],"2")[0]["cents"] is None
    assert calculate_rent([rent,clause(2,"押一付十二")],"2")[1]["cents"] == 3600000
