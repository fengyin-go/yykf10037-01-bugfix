<template>
  <section class="page">
    <header class="page-head">
      <div>
        <h2>运营概览</h2>
        <p class="page-desc">汇总各业务模块的关键指标，展示跨模块数据流影响链。</p>
      </div>
    </header>
    <div class="stat-row">
      <article v-for="card in cards" :key="card.label" class="stat-card">
        <span class="stat-label">{{ card.label }}</span>
        <strong class="stat-value">{{ card.value }}</strong>
      </article>
    </div>

    <!-- 跨模块数据流说明 -->
    <section class="dashboard-section">
      <h3>跨模块数据流</h3>
      <div class="dataflow-grid">
        <div class="flow-card">
          <h4>灾害事件 → 队伍调度 + 物资调配</h4>
          <p>确认响应后自动创建关联队伍调度单和物资调配单，实现一体化应急响应</p>
        </div>
        <div class="flow-card">
          <h4>损失评估 → 恢复重建</h4>
          <p>损失汇总完成后驱动恢复重建方案自动创建，形成评估-重建闭环</p>
        </div>
        <div class="flow-card">
          <h4>预警发布 → 避难场所</h4>
          <p>预警发布后推进关联避难场所为待准备状态，确保人员安置衔接</p>
        </div>
        <div class="flow-card">
          <h4>物资储备 → 物资调配</h4>
          <p>物资调配消费储备站储量数据，通过储量查询接口验证调配可行性</p>
        </div>
      </div>
    </section>

    <!-- 活跃灾害事件影响链 -->
    <section v-if="eventImpacts.length" class="dashboard-section">
      <h3>活跃灾害事件影响链</h3>
      <div v-for="ei in eventImpacts" :key="ei.id" class="event-impact-card">
        <div class="event-header">
          <h4>{{ ei.name }}（{{ ei.status }}）</h4>
          <span>{{ ei.location }}</span>
        </div>
        <div class="cross-module-chain">
          <span v-for="(mod, idx) in ei.modules" :key="mod.module">
            <span class="chain-node">{{ mod.module }}（{{ mod.count }}）</span>
            <span v-if="idx < ei.modules.length - 1" class="chain-arrow">→</span>
          </span>
        </div>
      </div>
    </section>

    <table class="data-table">
      <thead>
        <tr><th>业务模块</th><th>记录数</th><th>待处理</th><th>异常量</th></tr>
      </thead>
      <tbody>
        <tr v-for="row in moduleRows" :key="row.name">
          <td>
            <RouterLink :to="`/${row.name}`" class="module-link">{{ moduleNames.get(row.name) || row.name }}</RouterLink>
          </td>
          <td>{{ row.created }}</td>
          <td>{{ row.pending }}</td>
          <td>{{ row.abnormal }}</td>
        </tr>
      </tbody>
    </table>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import { fetchJson } from '@/api/client'
import { MODULE_BY_KEY } from '@/data/modules'

type Overview = {
  cards: { label: string; value: number }[]
  modules: { name: string; created: number; pending: number; abnormal: number }[]
}

const cards = ref<Overview['cards']>([])
const moduleRows = ref<Overview['modules']>([])

const moduleNames = new Map<string, string>()
for (const [key, meta] of MODULE_BY_KEY) {
  moduleNames.set(key, meta.name)
}

// 活跃事件影响链
const eventImpacts = ref<Array<{
  id: number
  name: string
  status: string
  location: string
  modules: Array<{ module: string; count: number }>
}>>([])

onMounted(async () => {
  try {
    const payload = await fetchJson<Overview>('/api/overview')
    cards.value = payload.cards
    moduleRows.value = payload.modules
  } catch {
    cards.value = [{ label: '业务模块', value: 0 }, { label: '今日新增', value: 0 }]
    moduleRows.value = [{ name: 'disaster_event', created: 0, pending: 0, abnormal: 0 }]
  }

  // 查询处置中灾害事件的影响链
  try {
    const eventsResp = await fetch('/api/disaster_event?status=处置中')
    if (eventsResp.ok) {
      const eventsData = await eventsResp.json()
      for (const event of eventsData.items.slice(0, 3)) {
        try {
          const impactResp = await fetch(`/api/cross-module/event-impact/${event.id}`)
          if (impactResp.ok) {
            const impact = await impactResp.json()
            eventImpacts.value.push({
              id: event.id,
              name: impact['灾害事件'],
              status: impact['事件状态'],
              location: impact['发生地点'],
              modules: impact['关联模块'].map((m: { module: string; count: number }) => ({
                module: m.module,
                count: m.count,
              })),
            })
          }
        } catch { /* 单个事件影响查询失败不影响整体 */ }
      }
    }
  } catch { /* 静默处理 */ }
})
</script>

<style scoped>
.dashboard-section {
  margin-top: 24px;
  margin-bottom: 24px;
}
.dashboard-section h3 {
  margin-bottom: 12px;
  color: var(--text-primary, #1a1a2e);
}
.dataflow-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(250px, 1fr));
  gap: 12px;
}
.flow-card {
  background: var(--card-bg, #f8f9fa);
  border: 1px solid var(--border-color, #e0e0e0);
  border-radius: 8px;
  padding: 12px;
}
.flow-card h4 {
  margin: 0 0 6px;
  font-size: 15px;
  color: var(--primary-color, #2563eb);
}
.flow-card p {
  margin: 0;
  font-size: 13px;
  color: var(--text-secondary, #666);
}
.event-impact-card {
  background: var(--card-bg, #f8f9fa);
  border: 1px solid var(--border-color, #e0e0e0);
  border-radius: 8px;
  padding: 12px 16px;
  margin-bottom: 12px;
}
.event-header {
  display: flex;
  justify-content: space-between;
  margin-bottom: 8px;
}
.event-header h4 {
  margin: 0;
}
.cross-module-chain {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  align-items: center;
}
.chain-node {
  background: var(--primary-color, #2563eb);
  color: white;
  padding: 2px 8px;
  border-radius: 4px;
  font-size: 12px;
}
.chain-arrow {
  color: var(--text-secondary, #666);
  font-weight: bold;
  font-size: 14px;
  margin: 0 2px;
}
.module-link {
  color: var(--primary-color, #2563eb);
  text-decoration: none;
}
.module-link:hover {
  text-decoration: underline;
}
</style>