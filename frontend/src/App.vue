<template>
  <div class="app-shell">
    <aside class="app-side">
      <h1 class="app-title">应急救灾协同台</h1>
      <nav class="nav-list">
        <RouterLink v-for="item in navItems" :key="item.path" :to="item.path" class="nav-item">
          {{ item.label }}
        </RouterLink>
      </nav>
    </aside>
    <main class="app-main">
      <header class="app-head">
        <span class="head-desc">指挥部、救援队和物资中心协同管理灾害事件、调度救援队伍、调配应急物资、跟踪人员搜救并记录灾后损失与恢复进展。</span>
        <span class="head-user">当前值班：应用开发组</span>
      </header>
      <RouterView />
    </main>
  </div>
</template>

<script setup lang="ts">
const navItems = [{ label: "运营概览", path: "/" }, { label: "灾害事件", path: "/disaster_event" }, { label: "队伍调度", path: "/team_deploy" }, { label: "物资调配", path: "/material_alloc" }, { label: "搜救跟踪", path: "/search_rescue" }, { label: "物资储备", path: "/supply_station" }, { label: "医疗救治", path: "/first_aid" }, { label: "通信保障", path: "/comm_tower" }, { label: "灾民安置", path: "/affiliate" }, { label: "损失评估", path: "/damage" }, { label: "恢复重建", path: "/restore" }, { label: "志愿者调配", path: "/volunteer" }, { label: "预警发布", path: "/warning" }, { label: "区域巡逻", path: "/patrol" }, { label: "社会捐赠", path: "/donation" }, { label: "避难场所", path: "/shelter" }, { label: "交通调度", path: "/transport" }, { label: "善后工作", path: "/aftermath" }, { label: "演练管理", path: "/training" }, { label: "技术支撑", path: "/tech_support" }, { label: "对外联络", path: "/liaison" }]
</script>
