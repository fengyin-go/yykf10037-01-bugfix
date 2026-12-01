import { request } from './client'
import { moduleMeta } from '@/data/modules'
import type {
  ActionResult,
  DispatchReceipt,
  DispatchSummary,
  EntryRow,
  OverviewResult,
  PageResult,
} from '@/data/types'

export { moduleMeta }

export async function listEntries(
  key: string,
  filters: Record<string, string> = {},
): Promise<PageResult> {
  const query = new URLSearchParams(filters).toString()
  const response = await request(`/api/${key}?${query}`)
  if (!response.ok) throw new Error('业务数据读取失败')
  return await response.json()
}

export async function createEntry(
  key: string,
  values: Record<string, string>,
): Promise<ActionResult> {
  const response = await request(`/api/${key}`, {
    method: 'POST',
    body: JSON.stringify({ values }),
  })
  return await response.json()
}

export async function runAction(
  key: string,
  id: number,
  action: string,
  options: { receiptId?: number; interruptAfter?: string } = {},
): Promise<ActionResult> {
  const body: Record<string, string | number> = { action }
  if (options.receiptId !== undefined) body.receipt_id = options.receiptId
  if (options.interruptAfter) body.interrupt_after = options.interruptAfter
  const response = await request(`/api/${key}/${id}/actions`, {
    method: 'POST',
    body: JSON.stringify(body),
  })
  return await response.json()
}

// 确认回执：凭灾害事件找回归属这次响应的成对派单。

export async function getEventReceipt(eventId: number): Promise<DispatchSummary> {
  const response = await request(`/api/cross-module/dispatch-receipt/${eventId}`)
  if (!response.ok) throw new Error('确认回执读取失败')
  return await response.json()
}

export async function getReceipt(receiptId: number): Promise<DispatchReceipt> {
  const response = await request(`/api/cross-module/dispatch-receipt/id/${receiptId}`)
  if (!response.ok) throw new Error('确认回执读取失败')
  return await response.json()
}

export async function getOrderReceipt(
  key: string,
  id: number,
): Promise<DispatchReceipt | null> {
  const response = await request(`/api/${key}/${id}/receipt`)
  if (response.status === 404) return null
  if (!response.ok) throw new Error('确认回执读取失败')
  return await response.json()
}

export async function retryReceipt(receiptId: number): Promise<ActionResult> {
  const response = await request(
    `/api/cross-module/dispatch-receipt/${receiptId}/retry`,
    { method: 'POST', body: JSON.stringify({}) },
  )
  return await response.json()
}

export async function downloadEntries(
  key: string,
  filters: Record<string, string> = {},
): Promise<void> {
  const query = new URLSearchParams(filters).toString()
  const response = await request(`/api/${key}/export?${query}`)
  if (!response.ok) throw new Error('业务数据导出失败')
  const url = URL.createObjectURL(await response.blob())
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = `${key}.csv`
  document.body.appendChild(anchor)
  anchor.click()
  document.body.removeChild(anchor)
  URL.revokeObjectURL(url)
}

export async function loadOverview(): Promise<OverviewResult> {
  const response = await request('/api/overview')
  if (!response.ok) throw new Error('运营概览读取失败')
  return await response.json()
}

// 跨模块协同接口

export interface EventImpactResult {
  灾害事件: string
  事件状态: string
  发生地点: string
  影响范围: string
  关联模块: Array<{
    module: string
    count: number
    entries: Array<{
      id: number
      模块: string
      标识: string
      状态: string
      待处理: boolean
      异常: boolean
    }>
  }>
  总关联记录数: number
}

export async function getEventImpact(eventId: number): Promise<EventImpactResult> {
  const response = await request(`/api/cross-module/event-impact/${eventId}`)
  if (!response.ok) throw new Error('灾害影响链查询失败')
  return await response.json()
}

export interface StockCheckResult {
  请求数量: number
  可用储量: number
  是否充足: boolean
  匹配站点: Array<{
    站点名称: string
    现存数量: number
  }>
  短缺数量: number
}

export async function checkStock(material: string, quantity: number): Promise<StockCheckResult> {
  const response = await request(`/api/cross-module/stock-check?material_name=${encodeURIComponent(material)}&quantity=${quantity}`)
  if (!response.ok) throw new Error('储量查询失败')
  return await response.json()
}