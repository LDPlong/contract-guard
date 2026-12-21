// Find spans on the original text. A replacement must not invalidate another selection.
export function maskText(text:string, values:string[]) {
  const spans:[number,number][]=[]
  for(const value of values) {
    if (!value) continue
    let pos=text.indexOf(value)
    while(pos>=0) {
      spans.push([pos,pos+value.length])
      pos=text.indexOf(value,pos+1)
    }
  }
  spans.sort(([a],[b])=>a-b)
  let cursor=0
  let output=''
  for(const [start,end] of spans) {
    if(start>=cursor) output+=text.slice(cursor,start)+'【已遮盖】'
    cursor=Math.max(cursor,end)
  }
  return output+text.slice(cursor)
}
