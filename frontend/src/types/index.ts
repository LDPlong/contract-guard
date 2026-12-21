/**
 * 与后端 schema 一一对应的类型（文档 8 节接口契约）。
 * 改动此处必须同步改 backend/app/schemas/，禁止前端私自扩展字段。
 */

export interface Envelope<T> {
  code: number
  message: string
  data: T
}

export type ContractType = 'lease' | 'labor' | 'prepaid' | 'unknown'
export type RiskLevel = 'high' | 'medium' | 'low' | 'none'
/** 谈判优先级：只给沟通次序，不代表可直接修改条文（文档 1.2） */
export type Priority = 'must' | 'negotiable' | 'yieldable'
export type DocumentStatus = 'uploaded' | 'parsing' | 'parsed' | 'failed'
export type ReviewStatus = 'pending' | 'running' | 'done' | 'partial' | 'failed'

/** 8.10 健康检查（不走 Envelope 包装） */
export interface HealthStatus {
  status: 'ok' | 'degraded'
  db: boolean
  vector: boolean
  index_built: boolean
  embedding_dim: number | null
  llm: boolean
  ocr_enabled: boolean
  demo_mode: boolean
  env: string
}

/** 8.1 上传响应 */
export interface UploadResult {
  document_id: string
  status: DocumentStatus
  contract_type: ContractType
  type_source: 'rule' | 'llm' | 'user' | 'unknown'
  page_count: number
  clause_count: number
}

export interface PageInfo {
  page_no: number
  width: number
  height: number
}

/**
 * bbox 约定（文档 9.2）：PDF point、左上原点、y 向下、绝对坐标 [x0,y0,x1,y1]。
 * 后端给的已经是"左上原点"坐标，前端按 cssScale 直接缩放即可，无需再做 y 翻转
 * （ClauseViewer.rectOf 的实现与本约定一致）。
 */
export interface Clause {
  id: string
  seq: number
  clause_no: string | null
  page_no: number
  bbox: [number, number, number, number] | null
  text: string
}

/** 8.2 文档详情 */
export interface DocumentDetail {
  id: string
  filename: string
  /** 原始文件类型；图片合同不支持 PDF 渲染 */
  mime_type: string
  contract_type: ContractType
  status: DocumentStatus
  pages: PageInfo[]
  clauses: Clause[]
}

export interface LegalBasis {
  source: string
  article: string
  quote: string
  chunk_id: string
}

/** 8.5 结论 */
export interface Finding {
  item_id?: string | null
  id: string
  clause_id: string | null
  /** 条款编号，SSE 与回查接口都会带；缺失时为 null */
  clause_no?: string | null
  risk_level: RiskLevel
  category: string
  title: string
  reason: string
  legal_basis: LegalBasis[]
  /** 修改方向说明，非可直接签署的条文（文档 1.2） */
  suggestion: string
  negotiation_tip: string | null
  confidence: number
  /** v1.2：谈判优先级 / 白话影响 / 是否需人工复核，SSE 与回查接口都会带 */
  priority?: Priority
  impact?: string
  needs_review?: boolean
}

/** 8.5 审查结果 */
export interface ReviewDetail {
  id: string
  document_id: string
  status: ReviewStatus
  /** 0-100，越高越安全 */
  safety_score: number | null
  summary: string | null
  checklist_version: string
  findings: Finding[]
}

/** 8.6 历史列表项 */
export interface DocumentListItem {
  document_id: string
  filename: string
  contract_type: ContractType
  safety_score: number | null
  /** 文档未审查过时是 DocumentStatus（如 parsed），审查过则是 ReviewStatus */
  status: ReviewStatus | 'parsed' | 'uploaded' | 'failed'
  created_at: string
}

/** SSE 事件（文档 8.4） */
export type StreamStep = 'plan' | 'gate' | 'retrieve' | 'judge' | 'aggregate' | 'persist'

export interface StreamEvent {
  event: 'step' | 'finding' | 'progress' | 'done' | 'error'
  data: Record<string, unknown>
}

/** 答疑助手返回的法条（字段来自检索层，与 LegalBasis 不同：有 chunk_id 与原文） */
export interface LawRef {
  chunk_id: string
  content: string
  score: number
  article_no: string
  source: string
  effective_date: string | null
}

/** 答疑流事件：refs 先到，answer 后到 */
export type AssistantEvent =
  | { event: 'refs'; data: { refs: LawRef[] } }
  | {
      event: 'answer'
      data: {
        answer: string
        scope_ok: boolean
        refs: LawRef[]
        reason?: string
        needs_review?: boolean
        prompt_version?: string
        model?: string
      }
    }
