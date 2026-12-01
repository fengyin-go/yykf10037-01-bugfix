<template>
  <section class="page" :data-module="meta.key">
    <header class="page-head">
      <div>
        <h2>{{ meta.name }}</h2>
        <p class="page-desc">{{ meta.desc }}</p>
      </div>
      <div class="page-actions">
        <button class="btn primary" data-testid="open-create" type="button" @click="openCreate">
          登记{{ meta.entity }}
        </button>
        <button class="btn" data-testid="export" type="button" @click="exportRows">
          导出{{ meta.name }}清单
        </button>
      </div>
    </header>

    <div class="stat-row">
      <article v-for="item in stats" :key="item.label" class="stat-card">
        <span class="stat-label">{{ item.label }}</span>
        <strong class="stat-value">{{ item.value }}</strong>
      </article>
    </div>

    <p class="status-legend">
      <span v-for="item in statusSummary" :key="item.status" class="legend-item">
        {{ item.status }}：{{ item.count }}
      </span>
    </p>

    <form class="filter-bar" @submit.prevent="reload">
      <label v-for="field in filterFields" :key="field" class="filter-item">
        <span>{{ field }}</span>
        <input v-model="filters[field]" :data-testid="`filter-${field}`" :placeholder="`按${field}检索`" />
      </label>
      <button class="btn" data-testid="query" type="submit">查询</button>
      <button class="btn ghost" data-testid="reset" type="button" @click="resetFilters">重置条件</button>
    </form>

    <table class="data-table">
      <thead>
        <tr>
          <th v-for="column in meta.fields" :key="column">{{ column }}</th>
          <th>当前状态</th>
          <th v-if="hasReceiptColumn">确认回执</th>
          <th>可执行动作</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="row in rows" :key="String(row.id)" :data-testid="`row-${row.id}`" :data-status="String(row.status)">
          <td v-for="column in meta.fields" :key="column">{{ row[column] ?? '—' }}</td>
          <td>{{ row.status }}</td>
          <td v-if="hasReceiptColumn" class="receipt-cell">
            <template v-if="isEventModule">
              <span
                class="badge"
                :class="receiptForEvent(row) ? badgeClass(receiptForEvent(row)!) : 'badge-muted'"
                :data-testid="`event-receipt-${row.id}`"
              >
                {{ receiptForEvent(row) ? receiptForEvent(row)!.status : '未确认' }}
              </span>
            </template>
            <template v-else>
              <span
                class="badge"
                :class="receiptForOrder(row) ? badgeClass(receiptForOrder(row)!) : 'badge-muted'"
                :data-testid="`order-receipt-${row.id}`"
              >
                {{ orderReceiptLabel(row) }}
              </span>
            </template>
            <button
              class="link"
              type="button"
              :data-testid="`receipt-${row.id}`"
              @click="openReceipt(row)"
            >
              详情
            </button>
          </td>
          <td class="row-actions">
            <button
              v-for="action in meta.actions"
              :key="action"
              class="link"
              type="button"
              :data-testid="`action-${row.id}-${action}`"
              :disabled="Boolean(blockedReason(action, row))"
              :title="blockedReason(action, row)"
              @click="runAction(action, row)"
            >
              {{ action }}
            </button>
            <button
              v-if="isPairedModule && row.source === 'auto'"
              class="link"
              type="button"
              :data-testid="`detail-${row.id}`"
              @click="openReceipt(row)"
            >
              派单详情
            </button>
          </td>
        </tr>
        <tr v-if="!rows.length">
          <td :colspan="meta.fields.length + 2 + (hasReceiptColumn ? 1 : 0)" class="empty-state">
            暂无{{ meta.name }}数据，可先登记{{ meta.entity }}
          </td>
        </tr>
      </tbody>
    </table>

    <div v-if="showCreate" class="modal-backdrop" data-testid="create-modal">
      <form class="modal" @submit.prevent="submitCreate">
        <h3>登记{{ meta.entity }}</h3>
        <label v-for="field in meta.fields" :key="field" class="create-field">
          <span>{{ field }}</span>
          <input v-model="createValues[field]" :data-testid="`create-${field}`" required />
        </label>
        <div class="page-actions">
          <button class="btn" type="button" @click="showCreate = false">取消</button>
          <button class="btn primary" data-testid="submit-create" type="submit" :disabled="creating">
            {{ creating ? '提交中…' : '确认登记' }}
          </button>
        </div>
      </form>
    </div>

    <div
      v-if="showReceipt"
      class="modal-backdrop"
      data-testid="receipt-modal"
      @click.self="showReceipt = false"
    >
      <section class="modal receipt-modal" role="dialog" aria-label="确认回执">
        <header class="receipt-head">
          <h3>确认回执</h3>
          <button class="btn ghost" type="button" data-testid="close-receipt" @click="showReceipt = false">
            关闭
          </button>
        </header>

        <div v-if="activeReceipt" class="receipt-body" :data-receipt-status="activeReceipt.status">
          <p class="receipt-line">
            <span>回执号</span>
            <strong data-testid="receipt-id">{{ activeReceipt.receipt_id }}</strong>
            <span class="badge" :class="badgeClass(activeReceipt)" data-testid="receipt-status">
              {{ activeReceipt.status }}
            </span>
            <span v-if="activeReceipt.closed" class="badge badge-muted">灾害已解除</span>
          </p>
          <p class="receipt-line">
            <span>确认次数</span><strong>{{ activeReceipt.attempts }}</strong>
            <span>关联灾害</span><strong>{{ activeReceipt.disaster_event_id }}</strong>
          </p>
          <p v-if="activeReceipt.last_error" class="error-text" data-testid="receipt-last-error">
            {{ activeReceipt.last_error }}
          </p>
          <p v-if="activeReceipt.mismatch_side" class="error-text" data-testid="receipt-mismatch">
            确认错位：{{ sideLabel(activeReceipt.mismatch_side) }}未带上本次回执
          </p>

          <div class="paired-grid">
            <article class="paired-card" data-testid="paired-team">
              <h4>队伍调度单</h4>
              <template v-if="activeReceipt.orders.team_deploy">
                <p>单号：{{ activeReceipt.orders.team_deploy.id }}</p>
                <p>状态：{{ activeReceipt.orders.team_deploy.status }}</p>
                <p>回执：{{ activeReceipt.orders.team_deploy.receipt_status ?? '—' }}</p>
                <p v-if="activeReceipt.orders.team_deploy.withdrawn" class="error-text">已撤回</p>
                <button
                  v-if="isEventModule"
                  class="link"
                  type="button"
                  :data-testid="`goto-team-${activeReceipt.receipt_id}`"
                  @click="goToOrder('team_deploy', activeReceipt.orders.team_deploy.id)"
                >
                  查看原始队伍单
                </button>
              </template>
              <p v-else class="error-text">尚未生成</p>
            </article>
            <article class="paired-card" data-testid="paired-material">
              <h4>物资调配单</h4>
              <template v-if="activeReceipt.orders.material_alloc">
                <p>单号：{{ activeReceipt.orders.material_alloc.id }}</p>
                <p>状态：{{ activeReceipt.orders.material_alloc.status }}</p>
                <p>回执：{{ activeReceipt.orders.material_alloc.receipt_status ?? '—' }}</p>
                <p v-if="activeReceipt.orders.material_alloc.withdrawn" class="error-text">已撤回</p>
                <button
                  v-if="isEventModule"
                  class="link"
                  type="button"
                  :data-testid="`goto-material-${activeReceipt.receipt_id}`"
                  @click="goToOrder('material_alloc', activeReceipt.orders.material_alloc.id)"
                >
                  查看原始调配单
                </button>
              </template>
              <p v-else class="error-text">尚未生成</p>
            </article>
          </div>

          <footer class="receipt-actions">
            <template v-if="isEventModule && !activeReceipt.accepted && !activeReceipt.closed">
              <button
                class="btn primary"
                type="button"
                data-testid="retry-receipt"
                :disabled="busy"
                @click="retryCurrentReceipt"
              >
                {{ busy ? '提交中…' : '凭原回执继续确认' }}
              </button>
            </template>
            <template v-if="isPairedModule">
              <button
                v-if="meta.key === 'team_deploy'"
                class="btn primary"
                type="button"
                data-testid="confirm-departure"
                :disabled="busy || !activeReceipt.can_team_depart || activeReceipt.closed"
                @click="executeFromReceipt('确认出动')"
              >
                确认出动
              </button>
              <button
                v-if="meta.key === 'material_alloc'"
                class="btn primary"
                type="button"
                data-testid="confirm-approval"
                :disabled="busy || !activeReceipt.can_material_approve || activeReceipt.closed"
                @click="executeFromReceipt('审批调配')"
              >
                审批调配
              </button>
            </template>
          </footer>
        </div>
        <p v-else class="empty-state" data-testid="receipt-empty">
          该单为现场手工单，没有确认回执，继续按原流程单独办理。
        </p>
      </section>
    </div>

    <footer class="page-foot">
      <span>共 {{ total }} 条{{ meta.name }}记录</span>
      <span v-if="errorMessage" class="error-text" data-testid="error-message">{{ errorMessage }}</span>
    </footer>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import {
  createEntry,
  downloadEntries,
  getEventReceipt,
  getOrderReceipt,
  listEntries,
  moduleMeta,
  retryReceipt,
  runAction as applyAction,
} from '@/api/backend-service'
import type { DispatchReceipt, EntryRow } from '@/data/types'

const props = defineProps<{ moduleKey: string }>()
const meta = moduleMeta(props.moduleKey)
const router = useRouter()
const route = useRoute()
const rows = ref<EntryRow[]>([])
const total = ref(0)
const errorMessage = ref('')
const filters = ref<Record<string, string>>({})
const filterFields = meta.fields.slice(0, 3)
const showCreate = ref(false)
const creating = ref(false)
const createValues = ref<Record<string, string>>({})
const eventReceipts = ref<Record<number, DispatchReceipt | null>>({})
const orderReceipts = ref<Record<number, DispatchReceipt | null>>({})
const showReceipt = ref(false)
const activeReceipt = ref<DispatchReceipt | null>(null)
const activeRow = ref<EntryRow | null>(null)
const busy = ref(false)

const isEventModule = meta.key === 'disaster_event'
const isPairedModule = meta.key === 'team_deploy' || meta.key === 'material_alloc'
const hasReceiptColumn = isEventModule || isPairedModule

const stats = computed(() => [
  { label: meta.metrics[0], value: total.value },
  { label: meta.metrics[1], value: rows.value.filter((row) => row.status === meta.statuses[1]).length },
  {
    label: meta.metrics[2],
    value: rows.value.filter((row) => row.status === meta.statuses[meta.statuses.length - 1]).length,
  },
])
const statusSummary = computed(() =>
  meta.statuses.map((status) => ({
    status,
    count: rows.value.filter((row) => String(row.status) === status).length,
  })),
)

function receiptForEvent(row: EntryRow): DispatchReceipt | null {
  return eventReceipts.value[Number(row.id)] ?? null
}

function receiptForOrder(row: EntryRow): DispatchReceipt | null {
  return orderReceipts.value[Number(row.id)] ?? null
}

function orderReceiptLabel(row: EntryRow): string {
  if (row.source !== 'auto') return '现场手工单'
  const receipt = receiptForOrder(row)
  if (!receipt) return '无回执'
  if (receipt.mismatch_side) return `确认错位（${sideLabel(receipt.mismatch_side)}）`
  return receipt.status
}

function sideLabel(side: string): string {
  return side === 'team_deploy' ? '队伍调度单' : side === 'material_alloc' ? '物资调配单' : side
}

function badgeClass(receipt: DispatchReceipt): string {
  if (receipt.mismatch_side) return 'badge-danger'
  return receipt.accepted ? 'badge-ok' : 'badge-warn'
}

/** 未拿到已受理回执或配套单未就绪时，禁用两个跨模块动作。 */
function blockedReason(action: string, row: EntryRow): string {
  if (!isPairedModule || row.source !== 'auto') return ''
  if (row.withdrawn) return '该单已随灾害解除撤回'
  const receipt = receiptForOrder(row)
  if (action === '确认出动') {
    if (row.status === '已出动' || row.status === '已归建') return ''
    if (!receipt) return '尚未取得确认回执'
    if (!receipt.accepted) return '确认回执仍在办理中，不能确认出动'
    if (!receipt.can_team_depart) return '配套物资调配单尚未就绪'
  }
  if (action === '审批调配') {
    if (row.status === '运输中' || row.status === '已签收') return ''
    if (!receipt) return '尚未取得确认回执'
    if (!receipt.accepted) return '确认回执仍在办理中，不能审批调配'
    if (!receipt.can_material_approve) return '配套队伍调度单尚未就绪'
  }
  return ''
}

function resetFilters() {
  filters.value = {}
  void reload()
}

async function exportRows() {
  errorMessage.value = ''
  try {
    await downloadEntries(meta.key, filters.value)
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '导出失败'
  }
}

function openCreate() {
  createValues.value = Object.fromEntries(meta.fields.map((field) => [field, '']))
  errorMessage.value = ''
  showCreate.value = true
}

async function submitCreate() {
  creating.value = true
  errorMessage.value = ''
  try {
    const result = await createEntry(meta.key, createValues.value)
    if (!result.ok) throw new Error(result.message)
    showCreate.value = false
    await reload()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '登记失败'
  } finally {
    creating.value = false
  }
}

async function runAction(action: string, row: EntryRow) {
  const reason = blockedReason(action, row)
  if (reason) {
    errorMessage.value = reason
    return
  }
  errorMessage.value = ''
  try {
    const receiptId = isEventModule
      ? receiptForEvent(row)?.receipt_id
      : isPairedModule
        ? receiptForOrder(row)?.receipt_id
        : undefined
    const result = await applyAction(meta.key, Number(row.id), action, { receiptId })
    if (!result.ok) {
      if (result.receipt) {
        eventReceipts.value[Number(row.id)] = result.receipt
        activeReceipt.value = result.receipt
      }
      throw new Error(result.message)
    }
    if (isEventModule && result.receipt) {
      eventReceipts.value[Number(row.id)] = result.receipt
      activeReceipt.value = result.receipt
      activeRow.value = row
    }
    await reload()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '操作失败'
  }
}

async function openReceipt(row: EntryRow) {
  errorMessage.value = ''
  activeRow.value = row
  if (isEventModule) {
    activeReceipt.value = eventReceipts.value[Number(row.id)] ?? null
  } else if (isPairedModule) {
    activeReceipt.value = orderReceipts.value[Number(row.id)] ?? null
  } else {
    activeReceipt.value = null
  }
  showReceipt.value = true
}

async function retryCurrentReceipt() {
  if (!activeReceipt.value) return
  busy.value = true
  errorMessage.value = ''
  try {
    const result = await retryReceipt(activeReceipt.value.receipt_id)
    if (result.receipt) {
      activeReceipt.value = result.receipt
      eventReceipts.value[result.receipt.disaster_event_id] = result.receipt
    }
    if (!result.ok) throw new Error(result.message)
    await reload()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '重试确认失败'
  } finally {
    busy.value = false
  }
}

async function executeFromReceipt(action: string) {
  if (!activeReceipt.value) return
  const order = meta.key === 'team_deploy'
    ? activeReceipt.value.orders.team_deploy
    : activeReceipt.value.orders.material_alloc
  if (!order) {
    errorMessage.value = '未找到本次回执下的单据'
    return
  }
  busy.value = true
  errorMessage.value = ''
  try {
    const result = await applyAction(meta.key, order.id, action, {
      receiptId: activeReceipt.value.receipt_id,
    })
    if (!result.ok) throw new Error(result.message)
    await reload()
    activeReceipt.value = orderReceipts.value[order.id] ?? activeReceipt.value
    showReceipt.value = false
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '操作失败'
  } finally {
    busy.value = false
  }
}

function goToOrder(key: string, id: number) {
  void router.push({ path: `/${key}`, query: { focus: String(id) } })
}

async function loadReceipts() {
  if (isEventModule) {
    const entries = await Promise.all(
      rows.value.map(async (row) => {
        try {
          const summary = await getEventReceipt(Number(row.id))
          return [Number(row.id), summary.receipt] as const
        } catch {
          return [Number(row.id), null] as const
        }
      }),
    )
    eventReceipts.value = Object.fromEntries(entries)
  } else if (isPairedModule) {
    const entries = await Promise.all(
      rows.value.map(async (row) => {
        try {
          return [Number(row.id), await getOrderReceipt(meta.key, Number(row.id))] as const
        } catch {
          return [Number(row.id), null] as const
        }
      }),
    )
    orderReceipts.value = Object.fromEntries(entries)
  }
}

async function reload() {
  errorMessage.value = ''
  try {
    const payload = await listEntries(meta.key, filters.value)
    rows.value = payload.items
    total.value = payload.total
    await loadReceipts()
    const focusId = Number(route.query.focus || 0)
    if (focusId) {
      const target = rows.value.find((row) => Number(row.id) === focusId)
      if (target) await openReceipt(target)
    }
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '业务列表读取失败'
  }
}

onMounted(reload)
</script>

<style scoped>
.badge {
  display: inline-block;
  border-radius: 999px;
  padding: 1px 8px;
  font-size: 12px;
  margin-right: 6px;
}
.badge-ok { background: #dcfce7; color: #166534; }
.badge-warn { background: #fef3c7; color: #92400e; }
.badge-danger { background: #fee2e2; color: #991b1b; }
.badge-muted { background: #e2e8f0; color: #475569; }
.receipt-cell { white-space: nowrap; }
.receipt-modal { width: min(720px, 100%); }
.receipt-head { display: flex; justify-content: space-between; align-items: center; }
.receipt-line { display: flex; align-items: center; gap: 10px; font-size: 13px; }
.receipt-line > span:first-child { color: var(--muted); }
.paired-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin: 12px 0; }
.paired-card { border: 1px solid var(--border); border-radius: 8px; padding: 10px 12px; background: #fafbfc; }
.paired-card h4 { margin: 0 0 6px; font-size: 14px; }
.paired-card p { margin: 2px 0; font-size: 13px; }
.receipt-actions { display: flex; gap: 8px; justify-content: flex-end; }
.link:disabled { color: #94a3b8; cursor: not-allowed; }
</style>
