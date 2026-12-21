import type { Clause } from '../types/index'

export interface Pair {
  left: string[]
  right: string[]
  state: '未变' | '位置变化' | '内容有变' | '待核对' | '仅原稿有' | '仅修改稿有' | '手动配对'
  reason: string
  score?: number
}

function describe(c: Clause) {
  const full = c.text.normalize('NFKC').trimStart()
  const heading = c.clause_no?.normalize('NFKC')
  const raw = heading && full.startsWith(heading)
    ? full.slice(heading.length).replace(/^[、.．：:\s]+/,'') : full
  const title = raw.match(/^([\u4e00-\u9fff]{2,14})[\s:：]/)?.[1]
  const body = raw.replace(/\s/g,'')
  const tokens = new Set<string>()
  for (let i = 1; i < body.length; i++) tokens.add(body.slice(i-1,i+1))
  return {c, body, title, tokens}
}
type Part = ReturnType<typeof describe>

function ratio(a: Part,b: Part) {
  const [x,y] = a.tokens.size <= b.tokens.size ? [a.tokens,b.tokens] : [b.tokens,a.tokens]
  let shared = 0
  for (const token of x) if (y.has(token)) shared++
  return 2 * shared / Math.max(1,x.size+y.size)
}

function index(parts: Part[]) {
  const groups = new Map<string,Part[]>()
  for (const p of parts) {
    if (!groups.has(p.body)) groups.set(p.body,[])
    groups.get(p.body)!.push(p)
  }
  return groups
}

export function compareClauses(a: Clause[],b: Clause[]): Pair[] {
  const left = a.map(describe), right = b.map(describe)
  const ag = index(left), bg = index(right)
  const used = new Set<Part>()
  const rows = new Map<Part,Pair>()
  for (const x of left) {
    const y = bg.get(x.body)?.[0]
    if (x.body && y && ag.get(x.body)?.length === 1 && bg.get(x.body)?.length === 1) {
      used.add(y)
      rows.set(x,{left:[x.c.id],right:[y.c.id],state:x.c.seq===y.c.seq && x.c.clause_no===y.c.clause_no ? '未变':'位置变化',reason:'正文一致',score:1})
    }
  }
  const candidates = new Map<Part,{part:Part,score:number}[]>()
  function record(x:Part,y:Part,score:number) {
    const best = candidates.get(x) ?? []
    best.push({part:y,score})
    candidates.set(x,best.sort((i,j)=>j.score-i.score).slice(0,2))
  }
  const available = right.filter(y=>!used.has(y))
  for (const x of left) {
    if (rows.has(x)) continue
    for (const y of available) {
      const score = ratio(x,y)
      if (score >= 0.22 || (x.title && x.title === y.title) ||
         (x.c.clause_no && x.c.clause_no === y.c.clause_no) ||
         (Math.min(x.body.length,y.body.length) >= 3 && (x.body.includes(y.body)||y.body.includes(x.body)))) {
        record(x,y,score)
        record(y,x,score)
      }
    }
  }
  const unique = (p:Part) => {
    const list = candidates.get(p)!
    return list.length===1 || list[0].score-list[1].score>=0.15
  }
  for (const x of left) {
    const hit = candidates.get(x)?.[0]
    if (!hit) continue
    const y = hit.part
    if (candidates.get(y)?.[0].part!==x || !unique(x) || !unique(y)) continue
    const sameTitle = x.title && x.title === y.title
    const sure = x.body !== y.body && hit.score >= (sameTitle ? .45 : .80)
    rows.set(x,{left:[x.c.id],right:[y.c.id],state:sure?'内容有变':'待核对',
      reason:sure?'双向匹配':'可能改写或拆分，请核对',score:hit.score})
    used.add(y)
  }
  function single(x:Part,isLeft:boolean):Pair {
    const check = candidates.has(x)
    return {left:isLeft?[x.c.id]:[],right:isLeft?[]:[x.c.id],
      state:check?'待核对':isLeft?'仅原稿有':'仅修改稿有',reason:check?'无法唯一匹配':'未找到对应条款'}
  }
  return [...left.map(x=>rows.get(x) ?? single(x,true)),...available.filter(y=>!used.has(y)).map(y=>single(y,false))]
}

/** 只标出两端共同部分之间的变化。保留原文和否定词，不推断法律效果。 */
export function changedRange(a:string,b:string) {
  let start=0, end=0
  while(start<a.length && a[start]===b[start]) start++
  while(end<a.length-start && end<b.length-start && a[a.length-1-end]===b[b.length-1-end]) end++
  return [a.slice(0,start),a.slice(start,a.length-end),a.slice(a.length-end)]
}

export function confirmPair(rows: Pair[],left: string[],right: string[]): Pair[] {
  if (!left.length || !right.length) throw Error('请选择两侧条款')
  const rest: Pair[]=[]
  let position=-1
  let matched=0
  for(const row of rows) {
    const a=row.left.filter(id=>!left.includes(id))
    const b=row.right.filter(id=>!right.includes(id))
    const count=row.left.length+row.right.length-a.length-b.length
    if (!count) {rest.push(row);continue}
    if (row.state==='手动配对') throw Error('条款已占用，请先解除配对')
    matched+=count
    if(position===-1) position=rest.length
    if(a.length || b.length) rest.push({left:a,right:b,state:'待核对',reason:'原有配对已调整'})
  }
  if(matched!==left.length+right.length) throw Error('条款已失效或重复')
  rest.splice(position,0,{left:[...left],right:[...right],state:'手动配对',reason:'用户已核对位置'})
  return rest
}
