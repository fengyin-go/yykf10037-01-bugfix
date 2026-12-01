# 应急救灾协同台

指挥部、救援队和物资中心协同管理灾害事件、调度救援队伍、调配应急物资、跟踪人员搜救并记录灾后损失与恢复进展。

这是一个前后端分离的管理平台：前端 Vue 3 + Vite + TypeScript，后端 FastAPI（Python）。
两边各自独立启动，前端 dev server 已关掉自动打开页面，启动后按终端打印的地址手工打开。

## 目录结构

```text
.
├── frontend/                 Vue 3 + Vite + TypeScript 前端
│   ├── src/views/WorkbenchView.vue|tsx  全部模块共享工作台
│   ├── src/data/modules.ts              18个业务模块配置
│   ├── src/api/              统一请求封装
│   └── vite.config.ts        dev server 配置（open: false）
├── backend/                  FastAPI（Python） 后端
│   ├── app/routers/resource.py  通用查询/导出/登记/动作接口
│   ├── app/services/<key>.py    每个模块独立领域逻辑
│   ├── app/services/base.py     共享服务骨架
│   └── app/store.py          内存数据仓库与示例数据
├── .gitignore
└── docker-compose.yml
```

## 启动

### 后端

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./run.sh
```

健康检查：`curl http://127.0.0.1:8000/api/health`

### 前端

```bash
cd frontend
npm ci
npm run dev
```

前端默认监听 `http://127.0.0.1:5173/`，dev server 不会自动打开浏览器，
需要自己访问。`/api` 由 vite 代理到后端 `http://127.0.0.1:8000`。

## 业务模块

| 模块 | 目录 | 业务对象 | 主要字段 |
| --- | --- | --- | --- |
| 灾害事件 | `disaster_event` | 灾害 | 灾害名称、灾害类型、发生地点 |
| 队伍调度 | `team_deploy` | 调度单 | 队伍名称、出动人数、装备清单 |
| 物资调配 | `material_alloc` | 调配单 | 物资名称、调配数量、来源站点 |
| 搜救跟踪 | `search_rescue` | 搜救记录 | 搜救区域、搜救对象、搜救状态 |
| 物资储备 | `supply_station` | 储备站 | 站点名称、站点位置、物资品类 |
| 医疗救治 | `first_aid` | 救治记录 | 伤者姓名、伤情类别、救治措施 |
| 通信保障 | `comm_tower` | 通信站 | 站点位置、覆盖范围、设备类型 |
| 灾民安置 | `affiliate` | 安置记录 | 安置点名称、容纳人数、已安置人数 |
| 损失评估 | `damage` | 损失单 | 评估区域、评估对象、损失类型 |
| 恢复重建 | `restore` | 重建方案 | 方案编号、重建区域、重建内容 |
| 志愿者调配 | `volunteer` | 志愿者 | 姓名、特长、调配岗位 |
| 预警发布 | `warning` | 预警 | 预警编号、预警类型、发布范围 |
| 区域巡逻 | `patrol` | 巡逻记录 | 巡逻区域、巡逻人员、巡逻时间 |
| 社会捐赠 | `donation` | 捐赠记录 | 捐赠方、捐赠内容、评估价值 |
| 避难场所 | `shelter` | 场所 | 场所名称、场所类型、容纳人数 |
| 交通调度 | `transport` | 交通单 | 车辆编号、车辆类型、出发地点 |
| 善后工作 | `aftermath` | 善后记录 | 涉及家庭、善后事项、处理进展 |
| 演练管理 | `training` | 演练记录 | 演练主题、参演单位、演练日期 |
| 技术支撑 | `tech_support` | 支撑记录 | 技术类型、支撑事项、投入设备 |
| 对外联络 | `liaison` | 联络记录 | 联络对象、联络事项、联络方式 |

## 约定

- 全部模块共享`frontend/src/views/WorkbenchView.vue|tsx`和一套资源路由。
- 每个模块仍保留独立`backend/app/services/<模块>.py`；纯前端保留
  `frontend/src/domain/<模块>.ts`，用于承载业务逻辑。
- 列表接口统一返回 `{ items, total, page, size }`，动作接口统一返回
  `{ ok, message }`；跨模块动作额外返回 `receipt`（确认回执）。
- 状态流转只允许在 `app/services` 里改，路由层不做业务判断。

## 确认回执与自动派单

灾害事件「确认响应」不再每次直接建单，而是收敛成一张**确认回执**
（`backend/app/services/dispatch.py`），一次响应只对应一对自动派单：

- 一张队伍调度单（`source=auto`）+ 一张物资调配单（`source=auto`），
  两张单互指对方、盖同一枚回执章。
- 回执状态只有 **办理中** / **已受理**：两张单未成对或回执未送达为办理中。
- 重复点击、断网重试、接班重提都按灾害事件复用同一张回执，只补齐缺失的一侧，
  不会重复建单。现场手工单（`source=manual`）不参与配对，继续单独办理。
- 队伍「确认出动」、物资「审批调配」必须携带同一张已受理回执，且另一侧
  配套单就绪；只有单张单就绪时不能办理。
- 解除灾害只撤回尚未出动/发货的自动派单，已执行一侧仍可按原单归建/签收。
- 回执里带有 `mismatch_side`，可识别哪张单的确认错位。

相关接口：

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/cross-module/dispatch-receipt/{event_id}` | 按事件找回归执与成对派单 |
| GET | `/api/cross-module/dispatch-receipt/id/{receipt_id}` | 按回执号查回执 |
| POST | `/api/cross-module/dispatch-receipt/{receipt_id}/retry` | 凭原回执续办 |
| GET | `/api/team_deploy/{id}/receipt`、`/api/material_alloc/{id}/receipt` | 从单据找原始回执 |

确认响应动作可带 `interrupt_after`（`team_deploy` 表示只建成队伍单，
`ack` 表示两张单都建成但回执未送达）来模拟确认中断，便于联调与回归。

