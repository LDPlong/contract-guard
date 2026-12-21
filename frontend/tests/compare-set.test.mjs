import {test} from 'node:test'
import assert from 'node:assert/strict'
import {compareClauses} from '../src/lib/compare.ts'

const cases=[
 ['公寓租赁','押金退还 退租后由出租方在七个工作日内退还押金。','七','五','管理费用 另收清洁费每月八十元。'],
 ['商住租赁','设备维护 空调正常损耗造成的维修费用由承租人承担。','承租人','出租人','门卡费用 补卡费用每次二十元。'],
 ['劳动合同','工资发放 单位应当在每月十五日前发放上月工资。','十五','二十','加班时长 加班需事先提出申请。'],
 ['实习协议','考核标准 转正考核的书面目标由双方共同确认。','双方','甲方','交通补助 每月报销公交费用。'],
 ['课程预付','退款条件 未开课课时可以在申请后十日内退款。','可以','不可以','教材费用 每期另收教材费二百元。'],
 ['健身预付','服务期限 会员资格可以免费顺延一次。','免费','付费','柜子租用 单独申请储物柜。'],
]
test('six holdout pairs · 30 annotated correspondences, insertions and removals',()=>{
  let matched=0, automatic=0
  for(const [title,line,from,to,addition] of cases) {
    const stable=[title+' 双方共同签署','联系地址 变更时及时通知对方','附录 附件经双方核对无误。','争议处理 遇到争议先协商。']
    const pack=(list,side)=>list.map((text,i)=>({text,id:side+i,seq:i+1}))
    const a=pack([...stable,line,'其他说明 本条在新版中删去。'],'a')
    const b=pack([stable[1],stable[0],addition,stable[3],stable[2],line.replace(from,to)],'b')
    const truth=['b1','b0','b4','b3','b5']
    const rows=compareClauses(a,b)
    for(const row of rows) {
      if(row.state==='待核对'||!row.left.length||!row.right.length)continue
      automatic++
      if(truth[Number(row.left[0].slice(1))]===row.right[0])matched++
    }
    assert.equal(rows.find(r=>r.right[0]==='b2').state,'仅修改稿有')
    assert.equal(rows.find(r=>r.left[0]==='a5').state,'仅原稿有')
    assert.notEqual(rows.find(r=>r.left[0]==='a4').state,'未变')
  }
  console.log({matched,automatic,expected:30})
  assert.ok(matched/automatic>=.95 && automatic/30>=.80)
})
