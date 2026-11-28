<template>
  <div class="page">
    <div class="page-card">
      <div class="toolbar">
        <el-select v-model="domain" style="width: 180px" @change="syncText">
          <el-option
            v-for="item in domains"
            :key="item.domain"
            :value="item.domain"
            :label="DOMAIN_LABELS[item.domain] || item.domain"
          />
        </el-select>
        <el-button @click="fillDefault">填入默认词表</el-button>
        <el-button type="primary" :loading="saving" @click="save">保存</el-button>
        <span class="muted">共 {{ keywords.length }} 个关键词</span>
      </div>

      <el-input
        v-model="text"
        type="textarea"
        :rows="14"
        placeholder="每行一个关键词，也可以用逗号、顿号分隔"
      />

      <div class="muted hint">
        保存后立即生效，新增关键词不需要改代码发版。未命中任何关键词的问题会在运行看板里按频次列出，可按真实问法补词。
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'

import { agentApi } from '@/api'

const DOMAIN_LABELS = {
  business: '业务单据',
  finance: '财务数据',
  operations: '经营数据',
  knowledge: '知识库',
  work_order: '工单',
  calculator: '计算器',
  vehicle: '车辆运输',
}

const domains = ref([])
const defaults = ref({})
const domain = ref('business')
const text = ref('')
const saving = ref(false)

const keywords = computed(() => splitKeywords(text.value))

function splitKeywords(value) {
  return value
    .split(/[\n,，、;；]+/)
    .map((item) => item.trim())
    .filter(Boolean)
}

function syncText() {
  const current = domains.value.find((item) => item.domain === domain.value)
  text.value = (current?.keywords || []).join('\n')
}

function fillDefault() {
  text.value = (defaults.value[domain.value] || []).join('\n')
}

async function load() {
  try {
    const data = await agentApi.routeKeywords()
    domains.value = data.domains || []
    defaults.value = data.defaults || {}
    if (domains.value.length && !domains.value.some((item) => item.domain === domain.value)) {
      domain.value = domains.value[0].domain
    }
    syncText()
  } catch {
    domains.value = []
  }
}

async function save() {
  saving.value = true
  try {
    const data = await agentApi.updateRouteKeywords({
      domain: domain.value,
      keywords: keywords.value,
    })
    const current = domains.value.find((item) => item.domain === domain.value)
    if (current) current.keywords = data.keywords || []
    syncText()
    ElMessage.success(`已保存 ${data.keywords?.length ?? 0} 个关键词`)
  } catch {
    // 错误提示由请求拦截器统一处理
  } finally {
    saving.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.toolbar {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 14px;
}

.hint {
  margin-top: 10px;
  font-size: 12px;
  line-height: 1.6;
}
</style>
