"""Synthetic examples. Serve stable bytes so duplicate uploads reuse the document."""
from functools import lru_cache

import pymupdf as fitz

_LEASE = [
    "云栖公寓房屋租赁合同",
    "第一条 房屋信息  出租人甲方将云栖公寓出租给承租人乙方居住。",
    "第二条 租赁期限  双方约定租赁期限为十二个月，自交付之日起计算。",
    "第三条 租金及支付方式  月租金人民币3,200元，按季度支付。租赁押金为一个月租金。",
]
SAMPLES = {
    "lease": _LEASE + [
        "第四条 押金退还  乙方提前退租，甲方有权扣留全部押金，押金不予退还。",
        "第五条 提前退租  乙方提前退租的，应另向甲方支付两个月租金作为违约金。",
        "第六条 维修责任  房屋及设备发生损坏，乙方承担全部维修费用。",
    ],
    "revised": _LEASE + [
        "第四条 押金退还  退租时凭费用明细扣除应付未付款项，余款在交房后7日内退还。",
        "第五条 提前退租  乙方提前30日通知甲方的，仍应支付两个月租金作为违约金。",
        "第六条 维修责任  房屋及设备发生损坏，自然损耗由甲方维修，人为损坏由乙方承担。",
        "第七条 管理费用  乙方另付管理费每月180元。",
    ],
    "labor": [
        "星河工作室劳动合同",
        "第一条 双方  甲方为用人单位，乙方为劳动者。",
        "第二条 期限  本合同期限为三年，入职后试用期为三个月。",
        "第三条 转正条件  乙方能否通过试用期，由甲方自行决定。",
        "第四条 劳动报酬  乙方每月工资5000元，包含全部加班费用。",
        "第五条 工作地点  甲方可随时变更乙方工作地点，乙方不得拒绝跨市调动。",
    ],
    "prepaid": [
        "晴空培训课程预付服务协议",
        "第一条 培训服务  甲方为培训机构，乙方为学员。",
        "第二条 课程费用  本课程共30课时，乙方一次性预付4500元。",
        "第三条 退费  开课后无论任何原因，已缴费用一律不退。",
        "第四条 有效期  付款之日起六个月内有效，逾期未用课时自动作废。",
        "第五条 调整  机构可随时调整授课教师与课程内容，学员须接受。",
    ],
}


@lru_cache(maxsize=4)
def sample_pdf(key: str) -> bytes:
    title, *lines = SAMPLES[key]
    with fitz.open() as pdf:
        page = pdf.new_page()
        for i, line in enumerate([title, *lines]):
            area = fitz.Rect(53, 72 + 88*i, 542, 154 + 88*i)
            page.insert_textbox(area, line, fontname="china-s", fontsize=19 if not i else 12,
                                color=(0.08, 0.23, 0.19), lineheight=1.65)
        return pdf.tobytes(no_new_id=True)
