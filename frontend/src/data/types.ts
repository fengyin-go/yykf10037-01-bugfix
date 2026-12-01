/** 纯前端数据层的公共类型：与全栈版后端返回的结构保持一致，换回后端时页面不用改。 */

export type EntryRow = {
  id: number
  status: string
  pending: boolean
  abnormal: boolean
  [field: string]: string | number | boolean
}

export type ModuleMeta = {
  key: string
  name: string
  entity: string
  desc: string
  fields: string[]
  statuses: string[]
  actions: string[]
  actionTargets: Record<string, string>
  metrics: string[]
}

export type PageResult = {
  items: EntryRow[]
  total: number
  page: number
  size: number
}

/** 确认回执视图：一次灾害响应成对的那两张自动派单。 */
export type OrderSide = {
  module: string
  id: number
  status: string
  receipt_status: string | null
  withdrawn: boolean
  source: string
  paired_order_id: number | null
}

export type DispatchReceipt = {
  id: number
  receipt_id: number
  disaster_event_id: number
  status: '办理中' | '已受理'
  accepted: boolean
  closed: boolean
  attempts: number
  created_at: string
  updated_at: string
  last_error: string | null
  team_deploy_id: number | null
  material_alloc_id: number | null
  orders: { team_deploy: OrderSide | null; material_alloc: OrderSide | null }
  missing_sides: string[]
  mismatch_side: string | null
  withdrawn_sides: string[]
  executed_sides: string[]
  can_team_depart: boolean
  can_material_approve: boolean
}

export type ActionResult = {
  ok: boolean
  message: string
  entry?: EntryRow | null
  receipt?: DispatchReceipt | null
}

export type DispatchSummary = {
  event_id: number
  receipt: DispatchReceipt | null
  auto_orders: Record<string, { id: number; status: string; receipt_status: string | null }[]>
}

export type OverviewResult = {
  cards: { label: string; value: number }[]
  modules: { name: string; created: number; pending: number; abnormal: number }[]
}
