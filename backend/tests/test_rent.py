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
