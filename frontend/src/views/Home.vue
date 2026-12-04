<template>
  <div class="home-container">
    <!-- 背景装饰 -->
    <div class="bg-decoration">
      <div class="circle circle-1"></div>
      <div class="circle circle-2"></div>
      <div class="circle circle-3"></div>
    </div>

    <!-- 顶部操作区: 登录态 + 历史入口 -->
    <div class="top-actions">
      <template v-if="isLoggedIn">
        <span class="user-badge">👤 {{ username }}</span>
        <a-button class="history-entry" @click="router.push('/account/security')">账号安全</a-button>
        <a-button class="history-entry" @click="router.push('/account/data')">我的数据</a-button>
        <a-button class="history-entry" @click="router.push('/feedback')">问题反馈</a-button>
        <a-button v-if="admin" class="history-entry" @click="router.push('/admin/operations')">运营管理</a-button>
        <a-button class="history-entry" @click="router.push('/community')">🌏 行程广场</a-button>
        <a-button class="history-entry" @click="router.push('/explore')">🧭 景点发现</a-button>
        <a-button class="history-entry" @click="goHistory">
          ✨ 我的行程 · 问答与修改
        </a-button>
        <a-button class="history-entry" @click="goKnowledge">
          📚 投稿攻略
        </a-button>
        <a-button class="history-entry" @click="goResearch">
          🔎 旅行资料研究
        </a-button>
        <a-button v-if="admin" class="history-entry" @click="goKnowledgeAdmin">
          🛡️ 知识审核
        </a-button>
        <a-button v-if="admin" class="history-entry" @click="router.push('/community/admin')">
          🧾 行程审核
        </a-button>
        <a-button class="logout-btn" @click="handleLogout">
          退出
        </a-button>
      </template>
      <template v-else>
        <a-button class="history-entry" @click="router.push('/community')">🌏 行程广场</a-button>
        <a-button class="history-entry" @click="router.push('/explore')">🧭 景点发现</a-button>
        <a-button class="history-entry" @click="goLogin">
          🔐 登录
        </a-button>
      </template>
    </div>

    <!-- 页面标题 -->
    <div class="page-header">
      <div class="brand-badge">⚡ LangChain AI 驱动</div>
      <div class="icon-wrapper">
        <span class="icon">✈️</span>
      </div>
      <h1 class="page-title">AI 旅行规划 Agent</h1>
      <p class="page-subtitle">首页创建新行程，历史记录中继续问攻略或让 Agent 修改</p>
      <a-alert v-if="capabilities.agent==='unavailable'" type="warning" show-icon class="capability-alert"
        message="Agent 暂不可用，行程创建、景点发现、攻略问答和智能修改暂时无法执行。" />
      <a-alert v-else-if="capabilities.rag==='disabled'" type="info" show-icon class="capability-alert"
        message="攻略资料检索已关闭；行程仍可生成，本次不会使用知识库增强。需要资料检索时请启用并配置 RAG。" />
      <a-alert v-else-if="capabilities.rag==='unavailable'||capabilities.rag==='waiting_for_agent'" type="warning" show-icon class="capability-alert"
        message="攻略资料检索暂不可用；行程生成仍可使用，但我的行程问答可能缺少资料来源。" />
      <!-- 热门目的地快捷选择 -->
      <div class="hot-cities">
        <span class="hot-label">热门目的地</span>
        <a-tag
          v-for="city in hotCities"
          :key="city"
          class="hot-city-tag"
          :class="{ active: formData.city === city }"
          @click="selectCity(city)"
        >
          {{ city }}
        </a-tag>
      </div>
    </div>

    <a-card class="form-card" :bordered="false">
      <a-form
        :model="formData"
        layout="vertical"
        @finish="handleSubmit"
      >
        <!-- 第一步:目的地和日期 -->
        <div class="form-section">
          <div class="section-header">
            <span class="section-icon">📍</span>
            <span class="section-title">目的地与日期</span>
          </div>

          <a-row :gutter="24">
            <a-col :span="8">
              <a-form-item name="city" :rules="[{ required: true, message: '请输入目的地城市' }]">
                <template #label>
                  <span class="form-label">目的地城市</span>
                </template>
                <a-input
                  v-model:value="formData.city"
                  placeholder="例如: 北京"
                  size="large"
                  class="custom-input"
                >
                  <template #prefix>
                    <span style="color: #1890ff;">🏙️</span>
                  </template>
                </a-input>
              </a-form-item>
            </a-col>
            <a-col :span="6">
              <a-form-item name="start_date" :rules="[{ required: true, message: '请选择开始日期' }]">
                <template #label>
                  <span class="form-label">开始日期</span>
                </template>
                <a-date-picker
                  v-model:value="formData.start_date!"
                  style="width: 100%"
                  size="large"
                  class="custom-input"
                  placeholder="选择日期"
                />
              </a-form-item>
            </a-col>
            <a-col :span="6">
              <a-form-item name="end_date" :rules="[{ required: true, message: '请选择结束日期' }]">
                <template #label>
                  <span class="form-label">结束日期</span>
                </template>
                <a-date-picker
                  v-model:value="formData.end_date!"
                  style="width: 100%"
                  size="large"
                  class="custom-input"
                  placeholder="选择日期"
                />
              </a-form-item>
            </a-col>
            <a-col :span="4">
              <a-form-item>
                <template #label>
                  <span class="form-label">旅行天数</span>
                </template>
                <div class="days-display-compact">
                  <span class="days-value">{{ formData.travel_days }}</span>
                  <span class="days-unit">天</span>
                </div>
              </a-form-item>
            </a-col>
          </a-row>
          <a-row :gutter="24">
            <a-col :span="8">
              <a-form-item name="departure_city" label="出发地（可选）">
                <a-input v-model:value="formData.departure_city" placeholder="仅在需要考虑跨城出发时填写" size="large" />
              </a-form-item>
            </a-col>
            <a-col :span="5">
              <a-form-item name="traveler_count" label="同行人数">
                <a-input-number v-model:value="formData.traveler_count" :min="1" :max="20" style="width:100%" size="large" />
              </a-form-item>
            </a-col>
            <a-col :span="5">
              <a-form-item name="room_count" label="房间数">
                <a-input-number v-model:value="formData.room_count" :min="1" :max="Math.min(10, formData.traveler_count)" style="width:100%" size="large" />
              </a-form-item>
            </a-col>
            <a-col :span="6">
              <a-form-item name="budget_total" label="整段总预算（元，可选）">
                <a-input-number v-model:value="formData.budget_total!" :precision="2" :step="0.01" placeholder="100 元起" style="width:100%" size="large" />
              </a-form-item>
            </a-col>
          </a-row>
        </div>

        <!-- 第二步:偏好设置 -->
        <div class="form-section">
          <div class="section-header">
            <span class="section-icon">⚙️</span>
            <span class="section-title">偏好设置</span>
          </div>

          <a-row :gutter="24">
            <a-col :span="8">
              <a-form-item name="transportation">
                <template #label>
                  <span class="form-label">交通方式</span>
                </template>
                <a-select v-model:value="formData.transportation" size="large" class="custom-select">
                  <a-select-option value="公共交通">🚇 公共交通</a-select-option>
                  <a-select-option value="自驾">🚗 自驾</a-select-option>
                  <a-select-option value="步行">🚶 步行</a-select-option>
                  <a-select-option value="混合">🔀 混合</a-select-option>
                </a-select>
              </a-form-item>
            </a-col>
            <a-col :span="8">
              <a-form-item name="accommodation">
                <template #label>
                  <span class="form-label">住宿偏好</span>
                </template>
                <a-select v-model:value="formData.accommodation" size="large" class="custom-select">
                  <a-select-option value="经济型酒店">💰 经济型酒店</a-select-option>
                  <a-select-option value="舒适型酒店">🏨 舒适型酒店</a-select-option>
                  <a-select-option value="豪华酒店">⭐ 豪华酒店</a-select-option>
                  <a-select-option value="民宿">🏡 民宿</a-select-option>
                </a-select>
              </a-form-item>
            </a-col>
            <a-col :span="8">
              <a-form-item name="preferences">
                <template #label>
                  <span class="form-label">旅行偏好</span>
                </template>
                <div class="preference-tags">
                  <a-checkbox-group v-model:value="formData.preferences" class="custom-checkbox-group">
                    <a-checkbox value="历史文化" class="preference-tag">🏛️ 历史文化</a-checkbox>
                    <a-checkbox value="自然风光" class="preference-tag">🏞️ 自然风光</a-checkbox>
                    <a-checkbox value="美食" class="preference-tag">🍜 美食</a-checkbox>
                    <a-checkbox value="购物" class="preference-tag">🛍️ 购物</a-checkbox>
                    <a-checkbox value="艺术" class="preference-tag">🎨 艺术</a-checkbox>
                    <a-checkbox value="休闲" class="preference-tag">☕ 休闲</a-checkbox>
                  </a-checkbox-group>
                </div>
              </a-form-item>
            </a-col>
          </a-row>
        </div>

        <div class="form-section">
          <div class="section-header"><span class="section-title">时间、预约与跨城安排</span></div>
          <PlanningInputEditor ref="planningEditor" v-model="planningInput" :days="formData.travel_days" :start-date="formData.start_date?.format('YYYY-MM-DD')" hide-budget-amount />
        </div>

        <!-- 第三步:额外要求 -->
        <div class="form-section">
          <div class="section-header">
            <span class="section-icon">💬</span>
            <span class="section-title">额外要求</span>
          </div>

          <a-form-item label="必去景点（支持常用名称）">
            <a-select v-model:value="planningConstraints.must_visit" mode="tags" :token-separators="[',', '，', '、', ';', '；']" :max-tag-count="8" placeholder="如：故宫、天安门；用逗号或回车分隔，最多8项" />
          </a-form-item>
          <a-form-item label="不去景点（完整名称）">
            <a-select v-model:value="planningConstraints.avoid" mode="tags" :token-separators="[',', '，', '、', ';', '；']" :max-tag-count="8" placeholder="如：故宫、天安门；用逗号或回车分隔，最多8项" />
          </a-form-item>
          <a-form-item label="每日安排上限（分钟，含交通与用餐预留）">
            <a-input-number v-model:value="planningConstraints.daily_minutes" :min="120" :max="900" :step="30" />
          </a-form-item>
          <a-form-item label="景点间步行上限（公里，不含景区内部，可留空）">
            <a-input-number v-model:value="planningConstraints.max_inter_stop_walking_km!" :min="0.1" :max="30" :step="0.5" />
          </a-form-item>
          <a-form-item name="free_text_input">
            <a-textarea
              v-model:value="formData.free_text_input"
              placeholder="请输入您的额外要求,例如:想去看升旗、需要无障碍设施、对海鲜过敏等..."
              :rows="3"
              size="large"
              class="custom-textarea"
            />
          </a-form-item>
          <p>额外要求会发送给配置的文本模型。启用攻略检索时，检索词也可能发送给配置的向量模型。请只填写规划所需的信息，避免填写姓名、证件号或联系方式。</p>
          <a-checkbox v-if="isLoggedIn" v-model:checked="rememberPreferences">
            保存交通、住宿和旅行标签，用于下次填表（不保存额外要求）
          </a-checkbox>
        </div>

        <!-- 提交按钮 -->
        <a-form-item>
          <a-button
            type="primary"
            html-type="submit"
            :loading="loading"
            :disabled="capabilities.agent==='unavailable'"
            size="large"
            block
            class="submit-button"
          >
            <template v-if="!loading">
              <span class="button-icon">🚀</span>
              <span>开始规划我的旅行</span>
            </template>
            <template v-else>
              <span>正在生成中...</span>
            </template>
          </a-button>
        </a-form-item>

        <!-- 加载进度条 -->
        <a-form-item v-if="loading">
          <div class="loading-container">
            <a-progress
              :percent="loadingProgress"
              status="active"
              :stroke-color="{
                '0%': '#667eea',
                '100%': '#764ba2',
              }"
              :stroke-width="10"
            />
            <p class="loading-status">
              {{ loadingStatus }}
            </p>
          </div>
        </a-form-item>
      </a-form>
    </a-card>

    <!-- 底部品牌信息 -->
    <div class="home-footer">
      <span>Powered by Spring Boot · Python Agent · LangGraph · 高德地图</span>
    </div>
    <a-modal v-model:open="reviewOpen" title="确认旅行需求" ok-text="确认并生成" cancel-text="返回修改"
      :ok-button-props="{ disabled: !!countError }" @ok="confirmGeneration">
      <template v-if="reviewRequest">
        <p><strong>{{ reviewRequest.city }}</strong> · {{ reviewRequest.start_date }} 至 {{ reviewRequest.end_date }}</p>
        <p>交通偏好 {{ reviewRequest.transportation }} · {{ reviewRequest.traveler_count }} 人</p>
        <p>总预算 {{ reviewRequest.planning_input?.budget_cents == null ? '未设置' : `¥${(reviewRequest.planning_input.budget_cents / 100).toFixed(2)}` }}</p>
        <p v-if="reviewRequest.constraints?.must_visit?.length">必去 {{ reviewRequest.constraints.must_visit.join('、') }}</p>
        <p v-if="reviewRequest.planning_input?.arrival_at">抵达 {{ reviewTime(reviewRequest.planning_input.arrival_at) }}</p>
        <p v-if="reviewRequest.planning_input?.departure_at">离开 {{ reviewTime(reviewRequest.planning_input.departure_at) }}</p>
        <ul v-if="reviewRequest.planning_input?.commitments.length">
          <li v-for="item in reviewRequest.planning_input.commitments" :key="item.id">
            第 {{ item.day_index + 1 }} 天 · {{ item.title }} · {{ item.start_at ? reviewTime(item.start_at) : '未填写固定时间' }}
          </li>
        </ul>
        <p v-if="countNeedsScope">「只去 {{ countValue }} 个景点」是指每天还是全程？</p>
        <div class="count-fields">
          <label>景点数量<input v-model.number="countValue" type="number" min="1" step="1" placeholder="不限制" /></label>
          <template v-if="countValue !== '' && countValue !== null">
            <label>数量范围<select v-model="countScope"><option value="" disabled>请选择范围</option><option value="daily">每天</option><option value="trip">全程</option></select></label>
            <label>数量规则<select v-model="countMode"><option value="exact">指定数量</option><option value="maximum">最多数量</option></select></label>
          </template>
        </div>
        <a-alert v-if="countError" type="warning" :message="countError" />
        <p v-if="reviewRequest.free_text_input">文字偏好 {{ reviewRequest.free_text_input }}</p>
        <p>生成时，规划需求会发送给配置的文本模型。启用攻略检索时，相关攻略片段也会发送给文本模型，检索词可能发送给配置的向量模型。</p>
      </template>
    </a-modal>
  </div>
</template>

<script setup lang="ts">
import { Alert as AAlert, Button as AButton, Card as ACard, Checkbox as ACheckbox, CheckboxGroup as ACheckboxGroup, Col as ACol, DatePicker as ADatePicker, Form as AForm, FormItem as AFormItem, Input as AInput, InputNumber as AInputNumber, Modal as AModal, Progress as AProgress, Row as ARow, Select as ASelect, SelectOption as ASelectOption, Tag as ATag, Textarea as ATextarea, message } from 'ant-design-vue'

import { computed, ref, reactive, watch, onMounted, onBeforeUnmount } from 'vue'
import { useRouter } from 'vue-router'
import { fetchCapabilities, fetchTravelPreferences, generateTripPlanStream, storeTripResult, saveTravelPreferences, logout } from '@/services/api'
import { isAuthenticated, getUsername, isAdmin } from '@/services/auth'
import type { AttractionCount, TripFormData, PlanningInput } from '@/types'
import { defaultPlanningInput } from '@/utils/planningInput'
import PlanningInputEditor from '@/components/trip/PlanningInputEditor.vue'
import type { Dayjs } from 'dayjs'

const router = useRouter()
const loading = ref(false)
const loadingProgress = ref(0)
const loadingStatus = ref('')
const capabilities = reactive({ agent: 'checking', rag: 'checking', map: 'checking', vision: 'checking' })
const generationConnection = new AbortController()
onBeforeUnmount(() => generationConnection.abort())

// 登录态
const isLoggedIn = ref(isAuthenticated())
const username = ref(getUsername() || '')
const admin = computed(() => isAdmin())
const rememberPreferences = ref(false)

const goLogin = () => {
  router.push('/login')
}

const handleLogout = async () => {
  try { await logout() } catch { message.error('服务器退出失败，请重试'); return }
  generationConnection.abort()
  isLoggedIn.value = false
  username.value = ''
  message.success('已退出登录')
}

// Ant Design 4 的可清空控件运行时接受 null，但 value 声明未包含它；模板中的 ! 仅补齐该类型缺口，保留受控 null 和清空事件。
// 表单数据类型: 日期在表单里是 Dayjs 对象, 提交时再格式化为字符串
type FormDataType = Omit<TripFormData, 'start_date' | 'end_date'> & {
  start_date: Dayjs | null
  end_date: Dayjs | null
}

const planningConstraints = reactive({ must_visit: [] as string[], avoid: [] as string[], daily_minutes: 600,
  max_inter_stop_walking_km: null as number | null })
const planningInput = ref<PlanningInput>(defaultPlanningInput())
const planningEditor = ref<InstanceType<typeof PlanningInputEditor>>()
const reviewOpen = ref(false)
const reviewRequest = ref<TripFormData>()
const countValue = ref<number | '' | null>(null)
const countScope = ref<AttractionCount['scope'] | ''>('')
const countMode = ref<AttractionCount['mode']>('exact')
const countNeedsScope = ref(false)
const countError = computed(() => {
  if (countValue.value === null || countValue.value === '') return ''
  if (!countScope.value) return '请选择景点数量的范围。'
  const limit = 20 * (countScope.value === 'trip' ? reviewRequest.value!.travel_days : 1)
  return Number.isInteger(countValue.value) && countValue.value >= 1 && countValue.value <= limit
    ? '' : `景点数量请输入 1 至 ${limit} 的整数。`
})
function reviewTime(value: string) {
  return new Intl.DateTimeFormat('zh-CN', {
    timeZone: reviewRequest.value?.planning_input?.timezone || 'Asia/Shanghai',
    dateStyle: 'medium', timeStyle: 'short'
  }).format(new Date(value))
}
const formData = reactive<FormDataType>({
  city: '',
  departure_city: '',
  start_date: null,
  end_date: null,
  travel_days: 1,
  transportation: '公共交通',
  accommodation: '经济型酒店',
  traveler_count: 1,
  room_count: 1,
  budget_total: null,
  preferences: [],
  free_text_input: ''
})

// 热门目的地快捷选择
const hotCities = ['北京', '上海', '杭州', '成都', '西安', '桂林', '丽江', '重庆']

onMounted(async () => {
  try { Object.assign(capabilities, await fetchCapabilities()) }
  catch { capabilities.agent = 'unavailable'; capabilities.rag = 'waiting_for_agent' }
  const signal = generationConnection.signal
  if (!isLoggedIn.value || signal.aborted) return
  const pending = JSON.parse(sessionStorage.getItem('pendingTripTask') || 'null')
  if (pending) {
    loading.value = true
    try {
      const response = await generateTripPlanStream(pending.body, progress => {
        loadingProgress.value = progress.percent
        loadingStatus.value = progress.message
      }, signal)
      if (signal.aborted) return
      storeTripResult(response)
      await router.push('/result')
    } catch (error: any) {
      if (!signal.aborted) message.error(error.message || '恢复连接失败，可刷新后重试')
    } finally { loading.value = false }
  }
  if (signal.aborted) return
  try {
    const response = await fetchTravelPreferences()
    const saved = response.data
    if (!saved?.saved) return
    formData.transportation = saved.transportation || formData.transportation
    formData.accommodation = saved.accommodation || formData.accommodation
    formData.preferences = Array.isArray(saved.preferences) ? saved.preferences : []
    rememberPreferences.value = true
  } catch {
    // 偏好是增强体验，读取失败不阻止行程规划。
  }
})

const selectCity = (city: string) => {
  formData.city = city
}

// 跳转历史记录页
const goHistory = () => {
  router.push('/history')
}

const goKnowledge = () => {
  router.push('/knowledge')
}

const goResearch = () => {
  router.push('/research')
}

const goKnowledgeAdmin = () => {
  router.push('/knowledge/admin')
}

// 监听日期变化,自动计算旅行天数
watch([() => formData.start_date, () => formData.end_date], ([start, end]) => {
  if (start && end) {
    const days = end.diff(start, 'day') + 1
    if (days > 0 && days <= 30) {
      formData.travel_days = days
    } else if (days > 30) {
      message.warning('旅行天数不能超过30天')
      formData.end_date = null
    } else {
      message.warning('结束日期不能早于开始日期')
      formData.end_date = null
    }
  }
})

watch(() => formData.traveler_count, count => {
  if (formData.room_count > count) formData.room_count = count
})

const handleSubmit = () => {
  if (loading.value) return
  const planningError = planningEditor.value?.validate()
  if (planningError) { message.warning(planningError); return }
  if (!formData.start_date || !formData.end_date) {
    message.error('请选择日期')
    return
  }
  const budget = formData.budget_total
  if (budget != null && (!Number.isFinite(budget) || budget < 100 || budget > 10_000_000)) {
    message.warning('整段总预算须为 100 至 10,000,000 元，或留空。')
    return
  }
  const budgetCents = budget == null ? null : Math.round(budget * 100)

  const requestData: TripFormData = {
    city: formData.city,
    departure_city: formData.departure_city,
    start_date: formData.start_date.format('YYYY-MM-DD'),
    end_date: formData.end_date.format('YYYY-MM-DD'),
    travel_days: formData.travel_days,
    transportation: formData.transportation,
    accommodation: formData.accommodation,
    traveler_count: formData.traveler_count,
    room_count: formData.room_count,
    budget_total: budgetCents == null ? null : Math.floor(budgetCents / 100),
    preferences: formData.preferences,
    free_text_input: formData.free_text_input,
    constraints: { ...planningConstraints },
    planning_input: { ...planningInput.value, budget_cents: budgetCents }
  }

  reviewRequest.value = JSON.parse(JSON.stringify(requestData))
  const words = formData.free_text_input || ''
  const counts = [...words.matchAll(/(?:^|[，。；！？,;!?\s])(?:(每天|每日|全程|一共)\s*)?(?:(只|仅|恰好|最多|不超过)\s*)?(?:安排|游览|参观|去)?\s*([0-9]{1,3}|[一二两三四五六七八九十]{1,3})\s*[个处][^0-9一二两三四五六七八九十到至或及和与，。；！？,;!?]{0,20}?景点/g)]
    .filter(match => match[1] || match[2])
  const match = counts.length === 1 ? counts[0] : undefined
  const digits = '零一二三四五六七八九'
  const numeral = match?.[3].replace('两', '二') || ''
  const [tens, units] = numeral.split('十')
  const parsed = /^\d+$/.test(numeral) ? Number(numeral) : units !== undefined
    ? (tens ? digits.indexOf(tens) : 1) * 10 + (units ? digits.indexOf(units) : 0)
    : digits.indexOf(numeral)
  countValue.value = match && parsed > 0 ? parsed : null
  countNeedsScope.value = !!match && !match[1] && requestData.travel_days > 1
  countScope.value = countNeedsScope.value ? '' : match && ['全程', '一共'].includes(match[1]) ? 'trip' : 'daily'
  countMode.value = match && ['最多', '不超过'].includes(match[2]) ? 'maximum' : 'exact'
  reviewOpen.value = true
}

async function confirmGeneration() {
  const requestData = reviewRequest.value
  const signal = generationConnection.signal
  if (!requestData || countError.value || loading.value || signal.aborted) return
  if (requestData.planning_input && typeof countValue.value === 'number' && countScope.value) {
    requestData.planning_input.attraction_count = { scope: countScope.value, mode: countMode.value, count: countValue.value }
  }
  reviewOpen.value = false
  loading.value = true
  loadingProgress.value = 0
  loadingStatus.value = '正在初始化...'

  try {
    const response = await generateTripPlanStream(requestData, (progress) => {
      // 数据节点已并行，事件到达顺序不固定；进度条不应因较早节点晚到而倒退。
      loadingProgress.value = Math.max(loadingProgress.value, progress.percent)
      loadingStatus.value = progress.message
    }, signal)
    if (signal.aborted) return

    loadingProgress.value = 100
    loadingStatus.value = '✅ 完成!'

    if (response.success && response.data) {
      if (isLoggedIn.value && rememberPreferences.value) {
        try {
          await saveTravelPreferences({
            preferences: formData.preferences,
            transportation: formData.transportation,
            accommodation: formData.accommodation
          })
        } catch {
          if (!signal.aborted) message.warning('行程已生成，但偏好保存失败')
        }
      }
      if (signal.aborted) return
      // 保存到sessionStorage (并清除历史编辑标识, 新规划不受历史影响)
      storeTripResult(response)

      response.quality?.outcome === 'draft' ? message.warning('已保存未完成草稿，请查看缺口') : message.success('旅行计划已生成，请核对降级说明')

      await router.push('/result')
    } else {
      message.error(response.message || '生成失败')
    }
  } catch (error: any) {
    if (!signal.aborted) message.error(error.message || '生成旅行计划失败,请稍后重试')
  } finally {
    loading.value = false
    loadingProgress.value = 0
    loadingStatus.value = ''
  }
}
</script>

<style scoped>
.count-fields { display: flex; flex-wrap: wrap; gap: 12px; margin-bottom: 12px; }
.count-fields label { display: grid; gap: 4px; min-width: 110px; }
.count-fields input, .count-fields select { padding: 6px; border: 1px solid #aebbd0; border-radius: 4px; max-width: 130px; }
.home-container {
  min-height: 100vh;
  background: transparent;
  padding: 60px 20px;
  position: relative;
  overflow: hidden;
}

.capability-alert {
  max-width: 760px;
  margin: 18px auto 0;
  text-align: left;
}

/* 顶部操作区 (登录态 + 历史入口) */
.top-actions {
  position: fixed;
  top: 20px;
  right: 24px;
  z-index: 10;
  display: flex;
  align-items: center;
  gap: 10px;
}

@media (max-width: 768px) {
  .home-container {
    padding-top: 20px;
  }

  .top-actions {
    position: relative;
    top: auto;
    right: auto;
    flex-wrap: wrap;
    justify-content: center;
    gap: 8px;
    width: 100%;
    margin-bottom: 24px;
  }

  .top-actions .ant-btn {
    height: auto;
    min-height: 32px;
    white-space: normal;
  }
}

.user-badge {
  padding: 6px 16px;
  border-radius: 20px;
  background: rgba(255, 255, 255, 0.92);
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.2);
  font-weight: 600;
  color: #667eea;
  backdrop-filter: blur(10px);
}

.logout-btn {
  border-radius: 20px;
  background: rgba(255, 255, 255, 0.92);
  border: none;
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.2);
  backdrop-filter: blur(10px);
  transition: all 0.3s ease;
}

.logout-btn:hover {
  transform: translateY(-2px);
  box-shadow: 0 6px 20px rgba(0, 0, 0, 0.3);
}

/* 我的行程入口按钮 */
.history-entry {
  border-radius: 20px;
  background: rgba(255, 255, 255, 0.92);
  border: none;
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.2);
  font-weight: 500;
  transition: all 0.3s ease;
  backdrop-filter: blur(10px);
}

.history-entry:hover {
  transform: translateY(-2px);
  box-shadow: 0 6px 20px rgba(0, 0, 0, 0.3);
}

/* 背景装饰 */
.bg-decoration {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  pointer-events: none;
  overflow: hidden;
}

.circle {
  position: absolute;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.1);
  animation: float 20s infinite ease-in-out;
}

.circle-1 {
  width: 320px;
  height: 320px;
  top: -100px;
  left: -100px;
  animation-delay: 0s;
  background: radial-gradient(circle, rgba(139, 92, 246, 0.28), transparent 70%);
}

.circle-2 {
  width: 240px;
  height: 240px;
  top: 50%;
  right: -60px;
  animation-delay: 5s;
  background: radial-gradient(circle, rgba(59, 130, 246, 0.24), transparent 70%);
}

.circle-3 {
  width: 180px;
  height: 180px;
  bottom: -60px;
  left: 30%;
  animation-delay: 10s;
  background: radial-gradient(circle, rgba(16, 185, 129, 0.2), transparent 70%);
}

@keyframes float {
  0%, 100% {
    transform: translateY(0) rotate(0deg);
  }
  50% {
    transform: translateY(-30px) rotate(180deg);
  }
}

/* 页面标题 */
.page-header {
  text-align: center;
  margin-bottom: 40px;
  animation: fadeInDown 0.8s ease-out;
  position: relative;
  z-index: 1;
}

/* 品牌徽标 */
.brand-badge {
  display: inline-block;
  padding: 6px 18px;
  margin-bottom: 24px;
  border-radius: 20px;
  font-size: 13px;
  font-weight: 600;
  letter-spacing: 1px;
  color: #667eea;
  background: rgba(255, 255, 255, 0.92);
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.15);
}

/* 热门目的地快捷选择 */
.hot-cities {
  margin-top: 24px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-wrap: wrap;
  gap: 10px;
}

.hot-label {
  font-size: 14px;
  color: rgba(255, 255, 255, 0.9);
  margin-right: 4px;
}

.hot-city-tag {
  padding: 4px 16px;
  border-radius: 18px;
  font-size: 14px;
  background: rgba(255, 255, 255, 0.15);
  color: #fff;
  border: 1px solid rgba(255, 255, 255, 0.35);
  cursor: pointer;
  transition: all 0.25s ease;
  user-select: none;
}

.hot-city-tag:hover {
  background: rgba(255, 255, 255, 0.3);
  transform: translateY(-2px);
}

.hot-city-tag.active {
  background: #fff;
  color: #667eea;
  font-weight: 600;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.2);
}

.icon-wrapper {
  margin-bottom: 20px;
}

.icon {
  font-size: 80px;
  display: inline-block;
  animation: bounce 2s infinite;
}

@keyframes bounce {
  0%, 100% {
    transform: translateY(0);
  }
  50% {
    transform: translateY(-20px);
  }
}

.page-title {
  font-size: 56px;
  font-weight: 800;
  margin-bottom: 16px;
  letter-spacing: 2px;
  /* 霓虹渐变文字 */
  background: linear-gradient(135deg, #a5b4fc 0%, #e0e7ff 40%, #c4b5fd 70%, #99f6e4 100%);
  -webkit-background-clip: text;
  background-clip: text;
  -webkit-text-fill-color: transparent;
  filter: drop-shadow(0 4px 18px rgba(139, 92, 246, 0.45));
}

.page-subtitle {
  font-size: 20px;
  color: rgba(226, 232, 255, 0.85);
  margin: 0;
  font-weight: 300;
}

/* 表单卡片 (玻璃拟态) */
.form-card {
  max-width: 1000px;
  margin: 0 auto;
  border-radius: 24px;
  box-shadow: 0 30px 80px rgba(2, 6, 23, 0.5);
  animation: fadeInUp 0.8s ease-out;
  position: relative;
  z-index: 1;
  backdrop-filter: blur(20px) saturate(150%);
  background: rgba(255, 255, 255, 0.93) !important;
  border: 1px solid rgba(255, 255, 255, 0.55) !important;
}

/* 底部品牌信息 */
.home-footer {
  text-align: center;
  margin-top: 40px;
  color: rgba(255, 255, 255, 0.75);
  font-size: 13px;
  letter-spacing: 0.5px;
  position: relative;
  z-index: 1;
}

/* 表单分区 */
.form-section {
  margin-bottom: 32px;
  padding: 24px;
  background: linear-gradient(135deg, #f5f7fa 0%, #ffffff 100%);
  border-radius: 16px;
  border: 1px solid #e8e8e8;
  transition: all 0.3s ease;
}

.form-section:hover {
  box-shadow: 0 8px 24px rgba(102, 126, 234, 0.15);
  transform: translateY(-2px);
}

.section-header {
  display: flex;
  align-items: center;
  margin-bottom: 20px;
  padding-bottom: 12px;
  border-bottom: 2px solid #667eea;
}

.section-icon {
  font-size: 24px;
  margin-right: 12px;
}

.section-title {
  font-size: 18px;
  font-weight: 600;
  color: #333;
}

/* 表单标签 */
.form-label {
  font-size: 15px;
  font-weight: 500;
  color: #555;
}

/* 自定义输入框 */
.custom-input :deep(.ant-input),
.custom-input :deep(.ant-picker) {
  border-radius: 12px;
  border: 2px solid #e8e8e8;
  transition: all 0.3s ease;
}

.custom-input :deep(.ant-input:hover),
.custom-input :deep(.ant-picker:hover) {
  border-color: #667eea;
}

.custom-input :deep(.ant-input:focus),
.custom-input :deep(.ant-picker-focused) {
  border-color: #667eea;
  box-shadow: 0 0 0 3px rgba(102, 126, 234, 0.1);
}

/* 自定义选择框 */
.custom-select :deep(.ant-select-selector) {
  border-radius: 12px !important;
  border: 2px solid #e8e8e8 !important;
  transition: all 0.3s ease;
}

.custom-select:hover :deep(.ant-select-selector) {
  border-color: #667eea !important;
}

.custom-select :deep(.ant-select-focused .ant-select-selector) {
  border-color: #667eea !important;
  box-shadow: 0 0 0 3px rgba(102, 126, 234, 0.1) !important;
}

/* 天数显示 - 紧凑版 */
.days-display-compact {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 40px;
  padding: 8px 16px;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  border-radius: 12px;
  color: white;
}

.days-display-compact .days-value {
  font-size: 24px;
  font-weight: 700;
  margin-right: 4px;
}

.days-display-compact .days-unit {
  font-size: 14px;
}

/* 偏好标签 */
.preference-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.custom-checkbox-group {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  width: 100%;
}

.preference-tag :deep(.ant-checkbox-wrapper) {
  margin: 0 !important;
  padding: 8px 16px;
  border: 2px solid #e8e8e8;
  border-radius: 20px;
  transition: all 0.3s ease;
  background: white;
  font-size: 14px;
}

.preference-tag :deep(.ant-checkbox-wrapper:hover) {
  border-color: #667eea;
  background: #f5f7ff;
}

.preference-tag :deep(.ant-checkbox-wrapper-checked) {
  border-color: #667eea;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  color: white;
}

/* 自定义文本域 */
.custom-textarea :deep(.ant-input) {
  border-radius: 12px;
  border: 2px solid #e8e8e8;
  transition: all 0.3s ease;
}

.custom-textarea :deep(.ant-input:hover) {
  border-color: #667eea;
}

.custom-textarea :deep(.ant-input:focus) {
  border-color: #667eea;
  box-shadow: 0 0 0 3px rgba(102, 126, 234, 0.1);
}

/* 提交按钮 */
.submit-button {
  height: 56px;
  border-radius: 28px;
  font-size: 18px;
  font-weight: 600;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  border: none;
  box-shadow: 0 8px 24px rgba(102, 126, 234, 0.4);
  transition: all 0.3s ease;
}

.submit-button:hover {
  transform: translateY(-2px);
  box-shadow: 0 12px 32px rgba(102, 126, 234, 0.5);
}

.submit-button:active {
  transform: translateY(0);
}

.button-icon {
  margin-right: 8px;
  font-size: 20px;
}

/* 加载容器 */
.loading-container {
  text-align: center;
  padding: 24px;
  background: linear-gradient(135deg, #f5f7fa 0%, #ffffff 100%);
  border-radius: 16px;
  border: 2px dashed #667eea;
}

.loading-status {
  margin-top: 16px;
  color: #667eea;
  font-size: 18px;
  font-weight: 500;
}

/* 动画 */
@keyframes fadeInDown {
  from {
    opacity: 0;
    transform: translateY(-30px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

@keyframes fadeInUp {
  from {
    opacity: 0;
    transform: translateY(30px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}
</style>
