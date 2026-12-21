import { fetchDocument, uploadDocument } from '@/api/review'

export const examples = [
  ['lease', '房屋租赁', '押金退还、提前退租、维修责任', '云栖公寓租赁合同'],
  ['labor', '劳动合同', '转正条件、加班工资、异地调岗', '星河工作室劳动合同'],
  ['prepaid', '预付消费', '剩余课时、过期清零、变更课程', '晴空培训课程协议'],
  ['revised', '租赁修改稿', '退款期限、维修责任、新增费用', '云栖公寓租赁合同（修改稿）'],
] as const

export async function sampleFile(index: number) {
  const [key,,,name] = examples[index]
  const res = await fetch('/api/v1/documents/samples/' + key)
  if (!res.ok || !res.headers.get('content-type')?.includes('application/pdf')) {
    throw new Error('暂时无法读取示例，请检查后端服务。')
  }
  return new File([await res.blob()], name + '.pdf', { type: 'application/pdf' })
}

export async function prepareFile(file: File) {
  if (!/\.(pdf|png|jpe?g)$/i.test(file.name)) throw new Error('请选择 PDF、JPG 或 PNG 文件。')
  if (!file.size || file.size > 20 * 1024 * 1024) throw new Error('文件为空或超过 20 MB。')
  const data = await uploadDocument(file)
  for (let i = 0; i < 45; i++) {
    const doc = await fetchDocument(data.document_id)
    if (doc.status === 'parsed' && doc.clauses.length) return doc
    if (doc.status === 'failed' || doc.status === 'parsed') throw new Error('没有可读条款，请换用文本 PDF 或单页图片。')
    await new Promise(resolve => setTimeout(resolve, 1000))
  }
  throw new Error('解析尚未完成，请稍后从历史记录重新打开。')
}
