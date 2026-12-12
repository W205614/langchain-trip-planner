<template>
  <div class="history-container">
    <!-- 页面头部 -->
    <div class="page-header">
      <a-button class="back-button" size="large" @click="goBack">
        ← 返回首页
      </a-button>
      <div class="header-title">
        <div><h1>我的行程</h1><p>查看任务进度，或选择行程继续问答与改排。</p></div>
      </div>
      <a-button @click="$router.push('/inbox')">同行邀请 · 通知 · 用量</a-button>
      <div v-if="activeTab === 'trips'" class="header-search">
        <a-input
          v-model:value="cityFilter"
          placeholder="按城市筛选"
          allow-clear
          style="width: 180px"
          @change="handleSearch"
        >
          <template #prefix>🏙️</template>
        </a-input>
      </div>
    </div>

    <a-tabs v-model:activeKey="activeTab" class="workspace-tabs" centered @change="handleTabChange">
      <a-tab-pane key="trips" tab="行程记录">
        <div v-if="loading" class="loading-wrapper">
          <a-spin size="large" tip="加载行程记录中..." />
        </div>

        <div v-else-if="records.length > 0" class="record-list">
          <a-card
            v-for="record in records"
            :key="record.id"
            class="record-card"
            :bordered="false"
          >
            <div class="record-main">
              <div class="record-city">
                <span class="city-name">{{ record.city }}</span>
                <a-tag>行程 #{{ record.id }}</a-tag>
                <a-tag color="blue">{{ record.travel_days }} 天</a-tag>
                <a-tag v-if="record.assistant_proposal_status === 'pending'" color="cyan">助手方案待确认</a-tag>
                <a-tag v-else-if="record.assistant_proposal_status === 'confirmed'" color="green">助手方案已确认</a-tag>
                <a-tag v-else-if="record.assistant_proposal_status === 'discarded'">助手方案已放弃</a-tag>
                <a-tag v-else-if="record.outcome === 'draft'" color="orange">未完成草稿</a-tag>
              </div>
              <div class="record-meta">
                <span class="meta-item">📅 {{ record.start_date }} ~ {{ record.end_date }}</span>
                <span class="meta-item">🎯 {{ record.attraction_count }} 个景点</span>
                <span class="meta-item" v-if="record.budget_total">💰 ¥{{ record.budget_total.toLocaleString() }}</span>
                <span class="meta-item" v-if="record.budget_limit">预算上限 ¥{{ record.budget_limit.toLocaleString() }}</span>
                <span class="meta-item">🕐 {{ formatDateTime(record.created_at) }}</span>
              </div>
              <div class="record-prefs" v-if="record.preferences && record.preferences.length">
                <a-tag v-for="p in record.preferences" :key="p" class="pref-tag">{{ p }}</a-tag>
              </div>
            </div>
            <div class="record-actions">
              <a-button v-if="!record.assistant_proposal_status" @click="$router.push(`/trips/${record.id}/operations`)">📋 行程执行</a-button>
              <a-button v-if="!record.assistant_proposal_status" @click="openAgent(record)">AI 问答与改排</a-button>
              <a-button v-if="!record.assistant_proposal_status && record.outcome !== 'draft'" :loading="publishingId===record.id" @click="publishRecord(record)">🌏 投稿广场</a-button>
              <a-button v-if="!record.assistant_proposal_status" :loading="verifyingId===record.id" @click="reverifyRecord(record)">🧭 重新核验路线</a-button>
              <a-button type="primary" @click="viewRecord(record.id)">👁️ 查看行程</a-button>
              <a-popconfirm v-if="record.assistant_proposal_status !== 'pending'" title="确定删除这条历史记录吗?" @confirm="removeRecord(record.id)">
                <a-button danger>🗑️ 删除</a-button>
              </a-popconfirm>
            </div>
          </a-card>

          <div class="pagination-wrapper" v-if="total > pageSize">
            <a-pagination
              v-model:current="page"
              :total="total"
              :page-size="pageSize"
              :show-total="(t: number) => `共 ${t} 条行程`"
              @change="loadRecords"
            />
          </div>
        </div>

        <a-empty v-else class="empty-wrapper">
          <template #image><div style="font-size: 64px;">🗺️</div></template>
          <template #description><span>还没有行程记录，快去生成你的第一个旅行计划吧</span></template>
          <a-button type="primary" @click="goBack">返回首页创建行程</a-button>
        </a-empty>
      </a-tab-pane>

      <a-tab-pane key="tasks" tab="任务状态">
        <div class="task-panel">
          <a-alert
            type="info"
            show-icon
            :message="taskFilter === 'actionable' ? '当前显示需要操作的任务' : '当前显示全部任务，包括已保存结果与未完成草稿'"
            description="排队中和生成中的任务可以取消；全部任务中可打开结果或恢复普通草稿。助手方案请先查看并确认或放弃。恢复会创建关联执行，过期信息可能需要重新查询。"
          />
          <div class="task-toolbar">
            <a-radio-group v-model:value="taskFilter" aria-label="任务筛选" :disabled="taskLoading" @change="changeTaskFilter">
              <a-radio-button value="actionable">需要操作</a-radio-button>
              <a-radio-button value="all">全部任务</a-radio-button>
            </a-radio-group>
            <a-button :loading="taskLoading" @click="loadTasks()">刷新任务状态</a-button>
          </div>
          <a-alert v-if="taskError" type="error" :message="taskError" show-icon />
          <div v-if="taskLoading && !tasks.length" class="loading-wrapper">
            <a-spin size="large" tip="加载任务状态中..." />
          </div>
          <a-list v-else-if="tasks.length" :data-source="tasks" class="task-list">
            <template #renderItem="{ item }">
              <a-list-item :data-testid="`task-${item.id}`">
                <a-list-item-meta :title="item.city">
                  <template #description>
                    <div>{{ `${item.message || ''} ${item.error_code || ''}`.trim() }}</div>
                    <div v-if="item.payload_expired && ['failed', 'cancelled', 'needs_attention'].includes(item.status)">恢复资料已超过保留期，请重新规划。</div>
                    <div v-if="item.recovery?.route_lookup_limit" data-testid="task-recovery">
                      <div v-if="item.recovery.draft_reused">已复用有效草稿</div>
                      <div v-if="item.recovery.schedule_days_reused?.length">
                        已复用第 {{ item.recovery.schedule_days_reused.map((day: number) => day + 1).join('、') }} 天排程
                      </div>
                      <div>有效路线复用 {{ item.recovery.routes_reused }} · 过期后重查 {{ item.recovery.expired_rechecked }} · 供应商发起 {{ item.recovery.provider_dispatches }}</div>
                      <div>预算不足未发送 {{ item.recovery.budget_unsent }} · 发起后失败 {{ item.recovery.sent_failed }} · 发送结果未知 {{ item.recovery.dispatch_outcome_unknown }}</div>
                      <div v-if="item.recovery.not_dispatched">未进入供应商调用 {{ item.recovery.not_dispatched }}</div>
                      <div>每次执行最多查询 {{ item.recovery.route_lookup_limit }} 条路线，排程预算 {{ item.recovery.solve_budget_seconds }} 秒</div>
                    </div>
                  </template>
                </a-list-item-meta>
                <template #actions>
                  <a-tag :color="taskColors[item.status] || 'default'">{{ item.detailsUnavailable ? '待查看' : isAssistantTask(item) ? '助手方案' : taskLabels[item.status] || item.status }}</a-tag>
                  <a-button v-if="['queued', 'running'].includes(item.status)" :disabled="taskBusy === item.id" @click="cancelTaskItem(item.id)">取消任务</a-button>
                  <a-button v-if="canRestartTask(item)" type="primary" :disabled="taskBusy === item.id" @click="retryTaskItem(item.id)">重新提交</a-button>
                  <a-button v-if="canResumeTask(item)" :disabled="taskBusy === item.id" @click="resumeTaskItem(item.id)">恢复有效阶段</a-button>
                  <a-button v-if="['succeeded', 'needs_attention'].includes(item.status) && (item.result?.id || item.record_id)" :disabled="taskBusy === item.id" @click="viewRecord(Number(item.result?.id || item.record_id))">{{ isAssistantTask(item) ? '查看助手方案' : '查看结果' }}</a-button>
                </template>
              </a-list-item>
            </template>
          </a-list>
          <a-empty v-else class="task-empty" :description="taskFilter === 'actionable' ? '当前没有进行中、失败或已取消的任务；可切换全部任务查看结果与草稿' : '当前没有任务记录'" />
          <div class="pagination-wrapper" v-if="taskTotal > taskPageSize">
            <a-pagination v-model:current="taskPage" :total="taskTotal" :page-size="taskPageSize" :show-size-changer="false" @change="loadTasks()" />
          </div>
        </div>
      </a-tab-pane>
    </a-tabs>

    <a-modal v-model:open="agentOpen" :closable="!agentSending" :mask-closable="!agentSending" :keyboard="!agentSending" :footer="null" width="720px" @cancel="resetAgent">
      <template #title>{{ activeRecord?.city }}行程 · AI 问答与改排</template>
      <div v-if="activeRecord" class="agent-panel">
        <div class="agent-context">
          <div><strong>{{ activeRecord.city }}</strong><span>{{ activeRecord.start_date }} 至 {{ activeRecord.end_date }} · {{ activeRecord.travel_days }} 天</span></div>
          <a-tag color="cyan">行程 #{{ activeRecord.id }}</a-tag>
        </div>
        <div class="mode-controls">
          <a-radio-group v-model:value="agentMode" aria-label="助手模式" :disabled="agentSending || clarificationState.status === 'pending'">
            <a-radio-button value="auto">自动识别</a-radio-button>
            <a-radio-button value="research">只问攻略</a-radio-button>
            <a-radio-button value="revise">指定改排</a-radio-button>
          </a-radio-group>
          <select v-if="agentMode === 'revise'" v-model="agentDay" aria-label="改排日期" :disabled="agentSending">
            <option disabled :value="null">请选择日期</option>
            <option v-for="day in activeRecord.travel_days" :key="day" :value="day - 1">第 {{ day }} 天</option>
          </select>
        </div>
        <p class="mode-note" v-if="agentMode === 'auto'">可以问攻略，也可以调整某一天。日期不明确时我会追问，回复“取消”可结束调整。</p>
        <p class="mode-note" v-else-if="agentMode === 'research'">只查询攻略和当前行程，不创建改排任务。</p>
        <p class="mode-note" v-else>以所选日期为准。先生成候选方案，确认后才会更新原行程。</p>
        <a-alert v-if="clarificationState.status === 'pending'" type="info" show-icon :message="`正在补充：${clarificationState.original_request}`" :description="`请补充日期。状态有效至 ${clarificationState.expires_at}，不会自动修改原行程。`" />
        <a-alert v-else-if="clarificationState.status === 'expired'" type="warning" show-icon message="上次调整澄清已过期，请重新描述完整需求。" />
        <section v-if="agentMessages.length" class="agent-history" aria-label="当前行程对话记录">
          <div v-for="item in agentMessages" :key="item.id" class="conversation-turn">
            <b>{{ item.role === 'user' ? '你' : item.role === 'system_event' ? '任务' : '助手' }}</b><pre>{{ item.content }}</pre>
            <small v-if="item.action_type === 'research'">引用校验仅检查原句支持；语义真实性未独立评估。</small>
          </div>
        </section>
        <div v-if="clarificationState.status !== 'pending'" class="quick-prompts"><button v-for="prompt in quickPrompts" :key="prompt" @click="agentInput=prompt">{{ prompt }}</button></div>
        <a-textarea v-model:value="agentInput" :rows="3" :maxlength="300" show-count :placeholder="agentMode === 'revise' ? '例如：别太累，多留点时间给故宫' : '例如：这份行程里的故宫如何预约？哪一天安排最合适？'" />
        <div class="agent-submit"><span>{{ agentProgress || '不经确认，不会覆盖原行程。' }}</span><a-button type="primary" size="large" :loading="agentSending" :disabled="!conversationId || agentInput.trim().length < 2 || (agentMode === 'revise' && agentDay === null)" @click="sendToAgent">{{ agentMode === 'revise' ? '生成待确认方案' : '发送给助手' }}</a-button></div>
        <a-alert v-if="agentError" type="error" :message="agentError" show-icon />
        <section v-if="agentReply" class="agent-answer"><strong>{{ taskAccepted ? '改排进度' : '助手回答' }}</strong>
          <a-button v-if="taskAccepted" @click="showAssistantTasks">查看全部任务</a-button><div>{{ agentReply }}</div>
          <small v-if="agentAnswerStatus">{{ agentAnswerStatus }} · 真实性未独立评估</small>
          <div v-if="agentSources.length" class="answer-sources"><b>参考来源（等级为资料声明）</b><span v-for="source in agentSources" :key="source.index">[{{ source.index }}] {{ source.source }}<template v-if="source.page"> · 第 {{ source.page }} 页</template> · {{ source.source_tier }} · {{ source.freshness || '时效未核验' }}<template v-if="source.data_classification === 'demonstration'"> · 演示资料</template></span></div>
        </section>
      </div>
    </a-modal>
  </div>
</template>

<script setup lang="ts">
import { Alert as AAlert, Button as AButton, Card as ACard, Empty as AEmpty, Input as AInput, List as AList, ListItem as AListItem, ListItemMeta as AListItemMeta, Modal as AModal, Pagination as APagination, Popconfirm as APopconfirm, RadioButton as ARadioButton, RadioGroup as ARadioGroup, Spin as ASpin, TabPane as ATabPane, Tabs as ATabs, Tag as ATag, Textarea as ATextarea, message } from 'ant-design-vue'

import { computed, ref, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { formatDateTime } from '@/utils/datetime'
import { fetchHistory, fetchHistoryDetail, deleteHistory, createAssistantConversation, fetchAssistantMessages, sendAssistantMessage, reverifyTrip, fetchTasks, fetchTask, cancelTask, retryTask, resumeTask, submitCommunityCard } from '@/services/api'

const router = useRouter()
const route = useRoute()
const activeTab = ref(route.query.tab === 'tasks' ? 'tasks' : 'trips')

const records = ref<any[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = 10
const cityFilter = ref('')
const loading = ref(false)
const agentOpen = ref(false)
const activeRecord = ref<any>()
const conversationId = ref('')
const agentInput = ref('')
const agentMode = ref<'auto' | 'research' | 'revise'>('auto')
const agentDay = ref<number | null>(null)
const taskAccepted = ref(false)
const agentReply = ref('')
const agentSources = ref<any[]>([])
const agentMessages = ref<any[]>([])
const clarificationState = ref<any>({ status: 'none' })
const agentAnswerStatus = ref('')
const agentError = ref('')
const agentProgress = ref('')
const agentSending = ref(false)
const verifyingId = ref(0)
const publishingId = ref(0)
const tasks = ref<any[]>([])
const taskTotal = ref(0)
const taskPage = ref(1)
const taskPageSize = 20
const taskLoading = ref(false)
let taskLoadRequest = 0
const taskError = ref('')
const taskBusy = ref('')
const taskKeys = new Map<string, string>()
const taskFilter = ref<'actionable' | 'all'>('actionable')
const taskLabels: Record<string, string> = { queued: '排队中', running: '生成中', failed: '失败', cancelled: '已取消', succeeded: '已完成', needs_attention: '未完成草稿' }
const taskColors: Record<string, string> = { queued: 'blue', running: 'processing', failed: 'red', cancelled: 'default', succeeded: 'green', needs_attention: 'orange' }
const isAssistantTask = (item: any) => Boolean(item.result?.quality?.assistant_confirmation_required || item.result?.quality?.assistant_proposal_status)
const canRestartTask = (item: any) => !item.payload_expired && ['failed', 'cancelled'].includes(item.status) && item.error_code !== 'RESULT_DELETED' && !isAssistantTask(item)
const canResumeTask = (item: any) => canRestartTask(item) || (!item.payload_expired && item.status === 'needs_attention' && item.result?.quality?.outcome === 'draft' && !!item.result?.id && !isAssistantTask(item))
const quickPrompts = computed(() => {
  if (agentMode.value === 'research') return ['这份行程有哪些预约事项？', '怎样减少排队和步行？']
  if (agentMode.value === 'revise') return ['别太累，少走一点路', '晚餐想吃火锅', '加一个公园']
  return ['这份行程有哪些预约事项？', '第一天别太累', '第一天想吃火锅']
})
let taskTimer: ReturnType<typeof setInterval> | undefined

onMounted(() => {
  loadRecords()
  if (activeTab.value === 'tasks') loadTasks()
  taskTimer = setInterval(() => {
    if (activeTab.value === 'tasks' && !taskLoading.value && tasks.value.some(item => ['queued', 'running'].includes(item.status))) loadTasks()
  }, 5000)
})

onUnmounted(() => {
  if (taskTimer) clearInterval(taskTimer)
})

const handleTabChange = (key: string | number) => {
  activeTab.value = String(key)
  router.replace({ path: '/history', query: key === 'tasks' ? { tab: 'tasks' } : {} })
  if (key === 'tasks') loadTasks()
}

const loadTasks = async () => {
  const request = ++taskLoadRequest
  taskLoading.value = true
  taskError.value = ''
  try {
    const result = await fetchTasks(taskPage.value, taskFilter.value === 'actionable')
    if (request !== taskLoadRequest) return
    const items = await Promise.all((result.data || []).map(async (item: any) => {
      if (item.status !== 'needs_attention') return item
      try { return { ...item, ...await fetchTask(item.id) } }
      catch { return { ...item, message: '任务详情暂不可用，请刷新后查看；恢复入口暂不开放。', detailsUnavailable: true } }
    }))
    if (request !== taskLoadRequest) return
    tasks.value = items
    taskTotal.value = result.total || 0
  } catch (error: any) {
    if (request === taskLoadRequest) taskError.value = error.response?.data?.message || '读取任务状态失败'
  } finally {
    if (request === taskLoadRequest) taskLoading.value = false
  }
}

const changeTaskFilter = () => { taskPage.value = 1; loadTasks() }

const cancelTaskItem = async (id: string) => {
  taskBusy.value = id
  try {
    await cancelTask(id)
    await loadTasks()
  } catch (error: any) {
    taskError.value = error.response?.data?.message || '取消失败，请重试'
  } finally {
    taskBusy.value = ''
  }
}

const retryTaskItem = async (id: string) => {
  taskBusy.value = id
  if (!taskKeys.has(id)) taskKeys.set(id, crypto.randomUUID())
  try {
    await retryTask(id, taskKeys.get(id)!)
    taskPage.value = 1
    await loadTasks()
  } catch (error: any) {
    taskError.value = error.response?.data?.message || '重新提交失败，请重试'
  } finally {
    taskBusy.value = ''
  }
}
const resumeTaskItem = async (id: string) => {
  taskBusy.value = id
  const key = `resume:${id}`
  if (!taskKeys.has(key)) taskKeys.set(key, crypto.randomUUID())
  try { await resumeTask(id, taskKeys.get(key)!); taskPage.value = 1; taskError.value = ''; await loadTasks(); message.success('已创建关联执行，将校验可复用阶段') }
  catch (error: any) { taskError.value = error.response?.data?.message || '恢复失败，当前阶段可能不兼容，请查看任务说明。' }
  finally { taskBusy.value = '' }
}

const goBack = () => {
  router.push('/')
}

// 城市筛选 (防抖由 input change 触发)
let searchTimer: ReturnType<typeof setTimeout> | null = null
const handleSearch = () => {
  if (searchTimer) clearTimeout(searchTimer)
  searchTimer = setTimeout(() => {
    page.value = 1
    loadRecords()
  }, 400)
}

// 加载列表
const loadRecords = async () => {
  loading.value = true
  try {
    const resp = await fetchHistory(page.value, pageSize, cityFilter.value.trim())
    if (resp.success) {
      records.value = resp.data
      total.value = resp.total
    }
  } catch (error: any) {
    message.error(error.message || '加载历史记录失败')
  } finally {
    loading.value = false
  }
}

// 查看行程: 拉详情后跳转结果页渲染 (记录 id, 供结果页编辑保存写回数据库)
const viewRecord = async (id: number) => {
  try {
    const resp = await fetchHistoryDetail(id)
    if (resp.success && resp.data.plan) {
      sessionStorage.setItem('tripPlan', JSON.stringify(resp.data.plan))
      sessionStorage.setItem('tripPlanId', String(id))
        sessionStorage.setItem('tripPlanVersion', String(resp.data.version))
        sessionStorage.setItem('tripQuality', JSON.stringify(resp.data.quality || {}))
        sessionStorage.removeItem('tripUnsaved')
      router.push({ path: '/result', query: { from: 'history' } })
    } else {
      message.error('记录数据异常')
    }
  } catch (error: any) {
    message.error(error.message || '加载行程详情失败')
  }
}

const showAssistantTasks = () => {
  agentOpen.value = false
  resetAgent()
  taskFilter.value = 'all'
  taskPage.value = 1
  handleTabChange('tasks')
}

const resetAgent = () => {
  agentMode.value = 'auto'
  agentDay.value = null
  taskAccepted.value = false
  activeRecord.value = undefined
  conversationId.value = ''
  agentInput.value = ''
  agentReply.value = ''
  agentSources.value = []
  agentError.value = ''
  agentProgress.value = ''
  agentMessages.value = []
  clarificationState.value = { status: 'none' }
  agentAnswerStatus.value = ''
}

const openAgent = async (record: any) => {
  resetAgent()
  activeRecord.value = record
  agentInput.value = ''
  agentReply.value = ''
  agentSources.value = []
  agentError.value = ''
  agentProgress.value = ''
  agentOpen.value = true
  try {
    const response = await createAssistantConversation({ active_trip_id: record.id, title: `${record.city}行程` })
    conversationId.value = response.id
    await loadAgentConversation()
  } catch (error: any) {
    agentError.value = error?.response?.data?.message || 'Agent 会话创建失败，请稍后重试'
  }
}

const loadAgentConversation = async (restoreReply = true) => {
  const response = await fetchAssistantMessages(conversationId.value)
  agentMessages.value = response.data || []
  clarificationState.value = response.clarification || { status: 'none' }
  const latest = [...agentMessages.value].reverse().find(item => item.role === 'assistant')
  if (latest && restoreReply) {
    agentReply.value = latest.content
    try {
      const result = JSON.parse(latest.result_json || '{}')
      agentSources.value = result.sources || []
      agentAnswerStatus.value = result.answer_status || ''
    } catch { agentSources.value = []; agentAnswerStatus.value = '' }
  }
}

const sendToAgent = async () => {
  if (!activeRecord.value || !conversationId.value || agentInput.value.trim().length < 2) return
  if (agentMode.value === 'revise' && agentDay.value === null) return
  taskAccepted.value = false
  agentAnswerStatus.value = ''
  agentSending.value = true
  agentError.value = ''
  agentReply.value = ''
  agentSources.value = []
  try {
    agentProgress.value = '正在识别意图并处理'
    const result = await sendAssistantMessage(conversationId.value, {
      mode: agentMode.value, content: agentInput.value.trim(), city: activeRecord.value.city,
      ...(agentMode.value === 'revise' && {
        day_index: agentDay.value, record_id: activeRecord.value.id, version: activeRecord.value.version
      })
    })
    if (result.status === 'accepted') {
      taskAccepted.value = true
      agentReply.value = `已创建局部改排任务 ${result.task_id}。方案完成后请到“任务”页查看并确认。`
      await loadTasks()
    } else {
      agentReply.value = result.message || result.data?.answer || 'Agent 已处理'
      agentSources.value = result.data?.sources || []
      agentAnswerStatus.value = result.data?.answer_status || ''
    }
    await loadAgentConversation(false)
    agentInput.value = ''
  } catch (error: any) {
    agentError.value = error?.response?.data?.message || error?.response?.data?.detail || 'Agent 暂不可用，请稍后重试'
  } finally {
    agentProgress.value = ''
    agentSending.value = false
  }
}

const reverifyRecord = async (record: any) => {
  verifyingId.value = record.id
  try {
    const response = await reverifyTrip(record.id, record.version)
    const routeMissing = (response.quality?.issues || []).some((issue: any) => issue.code === 'ROUTE_UNAVAILABLE')
    if (routeMissing) message.warning('部分路线仍不可用，行程已保留，可进入具体行程继续调整')
    else message.success('路线已重新核验，时间统计已更新')
    await loadRecords()
  } catch (error: any) {
    message.error(error?.response?.data?.message || '路线重新核验失败')
  } finally {
    verifyingId.value = 0
  }
}

const publishRecord = async (record: any) => {
  publishingId.value = record.id
  try {
    await submitCommunityCard(record.id, `${record.city}${record.travel_days}日行程`)
    message.success('已提交审核，通过后会出现在行程广场')
  } catch (error: any) {
    message.error(error.response?.data?.message || error.response?.data?.detail || '投稿失败')
  } finally {
    publishingId.value = 0
  }
}

// 删除记录
const removeRecord = async (id: number) => {
  try {
    const resp = await deleteHistory(id)
    if (resp.success) {
      message.success('删除成功')
      // 当前页删空后回退一页
      if (records.value.length === 1 && page.value > 1) {
        page.value -= 1
      }
      loadRecords()
    }
  } catch (error: any) {
    message.error(error.message || '删除失败')
  }
}
</script>

<style scoped>
.history-container {
  min-height: 100vh;
  background: #f2f7f5;
  padding: 40px 20px;
  color: var(--trip-text-on-light);
}

.page-header {
  max-width: 900px;
  margin: 0 auto 30px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  animation: fadeInDown 0.6s ease-out;
}

.back-button {
  border-radius: 8px;
  font-weight: 500;
}

.header-title {
  display: flex;
  align-items: center;
  gap: 8px;
}

.header-title h1 {
  margin: 0;
  font-size: 28px;
  color: #143931;
}

.workspace-tabs {
  max-width: 900px;
  margin: 0 auto;
  padding: 8px 26px 28px;
  border: 1px solid rgba(255, 255, 255, 0.65);
  border-radius: 20px;
  background: rgba(255, 255, 255, 0.96);
  box-shadow: 0 6px 24px #204d430e;
  color: var(--trip-text-on-light);
}

.workspace-tabs :deep(.ant-tabs-tab-btn) { color: #40506a; font-weight: 600; }
.workspace-tabs :deep(.ant-tabs-tab-active .ant-tabs-tab-btn) { color: #08695e; }

.task-panel {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.task-toolbar {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
  justify-content: flex-end;
}

.task-list {
  padding: 4px 18px;
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.93);
  box-shadow: 0 6px 24px #204d430e;
}

.task-empty {
  padding: 54px 20px;
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.9);
}

.header-title p { margin: 4px 0 0; color: #48685f; font-size: 13px; }

.header-icon {
  font-size: 28px;
}

.record-list {
  max-width: 900px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.record-card {
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.93) !important;
  backdrop-filter: blur(16px) saturate(140%);
  border: 1px solid rgba(255, 255, 255, 0.5) !important;
  box-shadow: 0 6px 24px #204d430e;
  transition: all 0.3s ease;
  animation: fadeInUp 0.5s ease-out;
}

.record-card:hover {
  transform: translateY(-4px);
  box-shadow: 0 6px 24px #204d430e;
}

.record-main {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.record-city {
  display: flex;
  align-items: center;
  gap: 10px;
}

.city-name {
  font-size: 22px;
  font-weight: 700;
  color: #333;
}

.record-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
}

.meta-item {
  font-size: 14px;
  color: #666;
}

.record-prefs {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.pref-tag {
  border-radius: 12px;
}

.record-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 6px;
}

.pagination-wrapper {
  display: flex;
  justify-content: center;
  padding: 20px 0;
}

.loading-wrapper {
  display: flex;
  justify-content: center;
  padding: 80px 0;
}

.empty-wrapper {
  padding: 78px 20px;
}

.empty-wrapper :deep(.ant-empty-description) {
  color: var(--trip-text-on-light);
  font-size: 16px;
  line-height: 1.6;
}

.agent-panel { display: flex; flex-direction: column; gap: 18px; padding-top: 8px; }
.agent-history { max-height: 280px; overflow-y: auto; border: 1px solid #e5e7eb; padding: 12px; border-radius: 10px; }
.conversation-turn + .conversation-turn { margin-top: 12px; }
.conversation-turn pre { white-space: pre-wrap; overflow-wrap: anywhere; font: inherit; margin: 4px 0; }
.agent-context { display: flex; align-items: center; justify-content: space-between; gap: 16px; padding: 15px 17px; border-radius: 14px; background: #edf6f3; }
.agent-context div { display: flex; flex-direction: column; gap: 3px; }
.agent-context strong { color: #1d2939; font-size: 18px; }
.agent-context span { color: #667085; font-size: 13px; }
.mode-note { margin: 0; color: #667085; line-height: 1.7; }
.mode-controls { display: flex; gap: 10px; flex-wrap: wrap; }
.mode-controls select { padding: 5px 10px; border: 1px solid #b3cbc4; border-radius: 6px; }
.quick-prompts button:hover { background: #e6f5f1; }
.quick-prompts { display: flex; flex-wrap: wrap; gap: 8px; margin-top: -6px; }
.quick-prompts button { padding: 6px 10px; border: 1px solid #d0d5dd; border-radius: 999px; background: #fff; color: #475467; cursor: pointer; }
.agent-submit { display: flex; align-items: center; justify-content: space-between; gap: 18px; }
.agent-submit > span { color: #667085; font-size: 13px; }
.agent-answer { padding: 18px; border: 1px solid #bbf7d0; border-radius: 14px; background: #f0fdf4; }
.agent-answer > strong { color: #15803d; }
.agent-answer > div { margin-top: 9px; color: #1f2937; white-space: pre-wrap; line-height: 1.8; }
.answer-sources { display: flex; flex-direction: column; gap: 5px; padding-top: 12px; border-top: 1px solid #dcfce7; font-size: 13px; }

@media (max-width: 720px) {
  .history-container { padding: 20px 14px; }
  .page-header { display: grid; grid-template-columns: auto auto; gap: 16px 8px; margin-bottom: 18px; }
  .header-title, .header-search { grid-column: 1 / -1; }
  .header-title { grid-row: 2; }
  .header-search :deep(.ant-input-affix-wrapper) { width: 100% !important; }
  .agent-context { padding: 12px; gap: 6px; flex-wrap: wrap; }
  .mode-controls :deep(.ant-radio-button-wrapper) { padding-inline: 9px; }
  .record-card :deep(.ant-card-body) { padding: 16px; }
  .workspace-tabs { padding: 4px 16px 22px; }
  .record-actions { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
  .record-actions :deep(.ant-btn) { padding-inline: 4px; }
  .agent-submit { align-items: stretch; flex-direction: column; }
}

@keyframes fadeInDown {
  from {
    opacity: 0;
    transform: translateY(-20px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

@keyframes fadeInUp {
  from {
    opacity: 0;
    transform: translateY(20px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}
</style>
