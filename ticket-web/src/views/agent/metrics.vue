<template>
  <div class="page">
    <div class="page-card">
      <div class="toolbar">
        <el-select v-model="days" style="width: 130px" @change="load">
          <el-option :value="7" label="近 7 天" />
          <el-option :value="14" label="近 14 天" />
          <el-option :value="30" label="近 30 天" />
        </el-select>
        <el-button type="primary" :loading="loading" @click="load">刷新</el-button>
        <span class="muted">统计口径：agent_logs 工具调用与领域回答</span>
      </div>

      <div class="stat-row">
        <div v-for="card in cards" :key="card.label" class="stat-card">
          <div class="stat-label">{{ card.label }}</div>
          <div class="stat-value" :style="{ color: card.color }">{{ card.value }}</div>
        </div>
      </div>
    </div>

    <el-row :gutter="12" class="mt-12">
      <el-col :span="15">
        <div class="page-card">
          <div class="card-title">各域请求量与失败数</div>
          <div ref="barRef" class="chart"></div>
        </div>
      </el-col>
      <el-col :span="9">
        <div class="page-card">
          <div class="card-title">回答反馈</div>
          <div class="stat-row feedback-row">
            <div class="stat-card">
              <div class="stat-label">反馈条数</div>
              <div class="stat-value">{{ data?.feedback?.total ?? 0 }}</div>
            </div>
            <div class="stat-card">
              <div class="stat-label">标记没用</div>
              <div class="stat-value" style="color: #e0443e">
                {{ data?.feedback?.negative ?? 0 }}
              </div>
            </div>
          </div>
          <div class="muted hint">差评集中出现时，优先看下方各域失败与兜底问题。</div>
        </div>
      </el-col>
    </el-row>

    <div class="page-card mt-12">
      <div class="card-title">各域明细</div>
      <el-table :data="data?.by_agent || []" size="small">
        <el-table-column prop="agent_name" label="领域" min-width="160" />
        <el-table-column prop="total" label="请求量" width="100" />
        <el-table-column prop="failed" label="失败" width="90" />
        <el-table-column label="成功率" width="110">
          <template #default="{ row }">{{ percent(row.success_rate) }}</template>
        </el-table-column>
        <el-table-column label="平均耗时" width="120">
          <template #default="{ row }">{{ row.avg_latency_ms }} ms</template>
        </el-table-column>
        <template #empty>暂无数据</template>
      </el-table>
    </div>

    <el-row :gutter="12" class="mt-12">
      <el-col :span="12">
        <div class="page-card">
          <div class="card-title">工具失败 Top 10</div>
          <el-table :data="data?.by_tool || []" size="small">
            <el-table-column prop="tool_name" label="工具" min-width="180" />
            <el-table-column prop="total" label="调用" width="90" />
            <el-table-column prop="failed" label="失败" width="90" />
            <template #empty>暂无数据</template>
          </el-table>
        </div>
      </el-col>
      <el-col :span="12">
        <div class="page-card">
          <div class="card-title">未命中关键词的问题（兜底到工单域）</div>
          <el-table :data="data?.route_misses || []" size="small">
            <el-table-column prop="question" label="问题" min-width="220" show-overflow-tooltip />
            <el-table-column prop="count" label="频次" width="90" />
            <template #empty>暂无，说明现有词表覆盖了近期问法</template>
          </el-table>
        </div>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import * as echarts from 'echarts'
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'

import { agentApi } from '@/api'

const loading = ref(false)
const days = ref(7)
const data = ref(null)
const barRef = ref()

let barChart = null

function percent(value) {
  return `${Math.round((value ?? 0) * 100)}%`
}

const cards = computed(() => [
  { label: '总调用', value: data.value?.total ?? 0, color: '#1f4fc4' },
  { label: '成功率', value: percent(data.value?.success_rate), color: '#16a34a' },
  {
    label: '平均耗时',
    value: `${data.value?.avg_latency_ms ?? 0} ms`,
    color: '#2f6feb',
  },
  { label: '失败', value: data.value?.failed ?? 0, color: '#e0443e' },
  { label: '模型降级', value: data.value?.degraded ?? 0, color: '#d98a0b' },
])

function renderChart() {
  if (!barRef.value) return
  barChart?.dispose()
  barChart = echarts.init(barRef.value)
  const rows = data.value?.by_agent || []
  barChart.setOption({
    grid: { left: 40, right: 20, top: 20, bottom: 40 },
    tooltip: { trigger: 'axis' },
    legend: { bottom: 0 },
    xAxis: { type: 'category', data: rows.map((row) => row.agent_name) },
    yAxis: { type: 'value' },
    series: [
      {
        name: '请求量',
        type: 'bar',
        barWidth: 26,
        itemStyle: { color: '#2f6feb', borderRadius: [6, 6, 0, 0] },
        data: rows.map((row) => row.total),
      },
      {
        name: '失败',
        type: 'bar',
        barWidth: 26,
        itemStyle: { color: '#e0443e', borderRadius: [6, 6, 0, 0] },
        data: rows.map((row) => row.failed),
      },
    ],
  })
}

function handleResize() {
  barChart?.resize()
}

async function load() {
  loading.value = true
  try {
    data.value = await agentApi.metrics(days.value)
    await nextTick()
    renderChart()
  } catch {
    data.value = null
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  load()
  window.addEventListener('resize', handleResize)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  barChart?.dispose()
})
</script>

<style scoped>
.toolbar {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 14px;
}

.stat-row {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 12px;
}

.feedback-row {
  grid-template-columns: repeat(2, minmax(0, 1fr));
}

.stat-card {
  padding: 14px 16px;
  background: #fafbfc;
  border: 1px solid #eef0f4;
  border-radius: 6px;
}

.stat-label {
  font-size: 13px;
  color: #8a919f;
}

.stat-value {
  margin-top: 6px;
  font-size: 24px;
  font-weight: 600;
}

.card-title {
  font-size: 14px;
  font-weight: 600;
  margin-bottom: 10px;
}

.chart {
  height: 280px;
}

.hint {
  margin-top: 12px;
  font-size: 12px;
  line-height: 1.6;
}
</style>
