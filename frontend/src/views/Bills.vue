<template>
  <div>
    <el-row justify="space-between" class="mb-4">
      <el-select v-model="filter.status" placeholder="状态" clearable style="width: 140px" @change="load">
        <el-option label="待缴" value="unpaid" />
        <el-option label="部分缴" value="partial" />
        <el-option label="已缴" value="paid" />
        <el-option label="逾期" value="overdue" />
      </el-select>
      <div style="display: flex; gap: 8px">
        <el-button type="success" @click="openPrepayDialog" :icon="WalletFilled">预存充值</el-button>
        <el-button type="primary" @click="dialogVisible = true" :icon="Plus">生成账单</el-button>
      </div>
    </el-row>
    <el-table :data="bills" border v-loading="loading">
      <el-table-column prop="bill_no" label="账单号" width="160" />
      <el-table-column prop="house.owner_name" label="业主" />
      <el-table-column prop="fee_item.name" label="收费项目" />
      <el-table-column prop="amount" label="应缴金额" width="100" />
      <el-table-column prop="paid_amount" label="已缴金额" width="100" />
      <el-table-column label="欠缴金额" width="100">
        <template #default="{ row }">{{ (row.amount + row.late_fee - row.paid_amount).toFixed(2) }}</template>
      </el-table-column>
      <el-table-column prop="status" label="状态" width="100">
        <template #default="{ row }">
          <el-tag :type="statusType(row.status)">{{ statusLabel(row.status) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="200">
        <template #default="{ row }">
          <el-button v-if="row.status !== 'paid'" type="primary" size="small" @click="openPay(row)">缴费</el-button>
          <el-button type="info" size="small" @click="openDetail(row)">详情</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="dialogVisible" title="生成账单" width="500px">
      <el-form :model="form" label-width="80px">
        <el-form-item label="小区"><el-select v-model="form.community_id" style="width: 100%"><el-option v-for="c in communities" :key="c.id" :label="c.name" :value="c.id" /></el-select></el-form-item>
        <el-form-item label="房屋"><el-select v-model="form.house_id" style="width: 100%"><el-option v-for="h in houseList" :key="h.id" :label="h.room_no + ' - ' + h.owner_name" :value="h.id" /></el-select></el-form-item>
        <el-form-item label="收费项"><el-select v-model="form.fee_item_id" style="width: 100%"><el-option v-for="f in feeItems" :key="f.id" :label="f.name" :value="f.id" /></el-select></el-form-item>
        <el-form-item label="金额"><el-input-number v-model="form.amount" :min="0" style="width: 100%" /></el-form-item>
        <el-form-item label="截止日期"><el-date-picker v-model="form.due_date" type="date" style="width: 100%" /></el-form-item>
      </el-form>
      <template #footer><el-button @click="dialogVisible = false">取消</el-button><el-button type="primary" @click="submit">确定</el-button></template>
    </el-dialog>

    <el-dialog v-model="prepayDialogVisible" title="预存充值" width="500px">
      <el-form :model="prepayForm" label-width="100px">
        <el-form-item label="小区"><el-select v-model="prepayForm.community_id" style="width: 100%"><el-option v-for="c in communities" :key="c.id" :label="c.name" :value="c.id" /></el-select></el-form-item>
        <el-form-item label="房屋"><el-select v-model="prepayForm.house_id" style="width: 100%"><el-option v-for="h in prepayHouseList" :key="h.id" :label="h.room_no + ' - ' + h.owner_name" :value="h.id" /></el-select></el-form-item>
        <el-form-item label="当前余额">
          <el-tag type="success" effect="plain" style="font-size: 14px; padding: 4px 12px">{{ currentPrepayBalance }} 元</el-tag>
        </el-form-item>
        <el-form-item label="充值金额">
          <el-input-number v-model="prepayForm.amount" :min="0.01" :step="50" :precision="2" :step-strictly style="width: 100%" />
        </el-form-item>
        <el-form-item label="快捷金额">
          <div style="display: flex; gap: 8px; flex-wrap: wrap">
            <el-button v-for="n in [50, 100, 200, 500, 1000]" :key="n" size="small" @click="prepayForm.amount = n">{{ n }}元</el-button>
          </div>
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="prepayForm.remark" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer><el-button @click="prepayDialogVisible = false">取消</el-button><el-button type="success" @click="submitPrepay" :loading="prepaySubmitting">确认充值</el-button></template>
    </el-dialog>

    <el-dialog v-model="prepaySuccessVisible" title="充值成功" width="420px">
      <el-result icon="success" title="充值成功" :sub-title="'本次充值金额 ' + prepayResult.amount.toFixed(2) + ' 元'">
        <template #extra>
          <div style="text-align: left; background: #f5f7fa; padding: 16px; border-radius: 8px">
            <div style="margin-bottom: 8px">
              <span style="color: #909399">房屋：</span>
              <span>{{ prepayResult.house_name }}</span>
            </div>
            <div style="margin-bottom: 8px">
              <span style="color: #909399">充值金额：</span>
              <span style="font-weight: bold; color: #67c23a">+ {{ prepayResult.amount.toFixed(2) }} 元</span>
            </div>
            <div>
              <span style="color: #909399">当前预存余额：</span>
              <span style="font-weight: bold; color: #409eff; font-size: 18px">{{ prepayResult.balance.toFixed(2) }} 元</span>
            </div>
          </div>
          <el-button type="success" style="margin-top: 16px" @click="prepaySuccessVisible = false">知道了</el-button>
        </template>
      </el-result>
    </el-dialog>

    <el-dialog v-model="payDialogVisible" title="缴费" width="500px" @open="loadPrepay">
      <el-descriptions :column="2" border class="mb-4">
        <el-descriptions-item label="账单号">{{ payBill.bill_no }}</el-descriptions-item>
        <el-descriptions-item label="业主">{{ payBill.house?.owner_name }}</el-descriptions-item>
        <el-descriptions-item label="应缴金额">{{ (payBill.amount + payBill.late_fee).toFixed(2) }} 元</el-descriptions-item>
        <el-descriptions-item label="已缴金额">{{ payBill.paid_amount?.toFixed(2) }} 元</el-descriptions-item>
        <el-descriptions-item label="欠缴金额">{{ remainingAmount }} 元</el-descriptions-item>
        <el-descriptions-item label="预存余额">{{ prepayBalance }} 元</el-descriptions-item>
      </el-descriptions>
      <el-form :model="payForm" label-width="100px">
        <el-form-item label="缴费金额">
          <el-input-number v-model="payForm.amount" :min="0" :precision="2" style="width: 100%" />
        </el-form-item>
        <el-form-item label="使用预存余额">
          <el-input-number v-model="payForm.use_prepay" :min="0" :max="Math.min(prepayBalance, remainingAmount)" :precision="2" style="width: 100%" />
        </el-form-item>
        <el-form-item label="支付方式">
          <el-select v-model="payForm.payment_method" style="width: 100%">
            <el-option label="现金" value="cash" />
            <el-option label="微信" value="wechat" />
            <el-option label="支付宝" value="alipay" />
            <el-option label="银行转账" value="bank" />
          </el-select>
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="payForm.remark" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer><el-button @click="payDialogVisible = false">取消</el-button><el-button type="primary" @click="submitPay">确认缴费</el-button></template>
    </el-dialog>

    <el-dialog v-model="detailDialogVisible" title="账单详情" width="700px">
      <el-descriptions :column="2" border class="mb-4">
        <el-descriptions-item label="账单号">{{ detailBill.bill_no }}</el-descriptions-item>
        <el-descriptions-item label="业主">{{ detailBill.house?.owner_name }}</el-descriptions-item>
        <el-descriptions-item label="收费项目">{{ detailBill.fee_item?.name }}</el-descriptions-item>
        <el-descriptions-item label="应缴金额">{{ (detailBill.amount + detailBill.late_fee).toFixed(2) }} 元</el-descriptions-item>
        <el-descriptions-item label="已缴金额">{{ detailBill.paid_amount?.toFixed(2) }} 元</el-descriptions-item>
        <el-descriptions-item label="欠缴金额">{{ detailBill.amount != null ? (detailBill.amount + detailBill.late_fee - detailBill.paid_amount).toFixed(2) : '0.00' }} 元</el-descriptions-item>
        <el-descriptions-item label="状态">
          <el-tag :type="statusType(detailBill.status)">{{ statusLabel(detailBill.status) }}</el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="截止日期">{{ detailBill.due_date?.slice(0, 10) }}</el-descriptions-item>
      </el-descriptions>
      <h4 style="margin: 12px 0">历次缴费明细</h4>
      <el-table :data="paymentRecords" border size="small" v-loading="recordsLoading">
        <el-table-column type="index" label="#" width="50" />
        <el-table-column prop="paid_at" label="缴费时间" width="170">
          <template #default="{ row }">{{ row.paid_at?.replace('T', ' ').slice(0, 19) }}</template>
        </el-table-column>
        <el-table-column prop="amount" label="缴费金额" width="100" />
        <el-table-column prop="from_prepay" label="余额抵扣" width="100">
          <template #default="{ row }">{{ row.from_prepay > 0 ? row.from_prepay + ' 元' : '-' }}</template>
        </el-table-column>
        <el-table-column prop="payment_method" label="支付方式" width="100">
          <template #default="{ row }">{{ methodLabel(row.payment_method) }}</template>
        </el-table-column>
        <el-table-column prop="remark" label="备注" />
      </el-table>
      <template #footer><el-button @click="detailDialogVisible = false">关闭</el-button></template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import { Plus, WalletFilled } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import request from '../api/request.js'

const loading = ref(false)
const bills = ref([])
const communities = ref([])
const houseList = ref([])
const feeItems = ref([])
const filter = ref({ status: '' })

const dialogVisible = ref(false)
const form = ref({ community_id: '', house_id: '', fee_item_id: '', amount: 0, due_date: '', period_start: new Date(), period_end: new Date() })

const prepayDialogVisible = ref(false)
const prepaySubmitting = ref(false)
const prepayForm = ref({ community_id: '', house_id: '', amount: 0, remark: '' })
const prepayHouseList = ref([])
const currentPrepayBalance = ref('0.00')
const prepaySuccessVisible = ref(false)
const prepayResult = ref({ amount: 0, balance: 0, house_name: '' })

const payDialogVisible = ref(false)
const payBill = ref({})
const payForm = ref({ amount: 0, use_prepay: 0, payment_method: 'cash', remark: '' })
const prepayBalance = ref(0)

const detailDialogVisible = ref(false)
const detailBill = ref({})
const paymentRecords = ref([])
const recordsLoading = ref(false)

function statusLabel(s) { return { unpaid: '待缴', partial: '部分缴', paid: '已缴', overdue: '逾期' }[s] || s }
function statusType(s) { return { unpaid: 'warning', partial: '', paid: 'success', overdue: 'danger' }[s] || '' }
function methodLabel(m) { return { cash: '现金', wechat: '微信', alipay: '支付宝', bank: '银行转账' }[m] || m }

const remainingAmount = computed(() => {
  if (!payBill.value.amount) return '0.00'
  return (payBill.value.amount + payBill.value.late_fee - payBill.value.paid_amount).toFixed(2)
})

async function load() {
  loading.value = true
  const params = {}
  if (filter.value.status) params.status = filter.value.status
  bills.value = await request.get('/fees/bills', { params })
  loading.value = false
}

async function submit() {
  await request.post('/fees/bills', form.value)
  ElMessage.success('生成成功')
  dialogVisible.value = false
  load()
}

function openPrepayDialog() {
  prepayForm.value = { community_id: communities.value[0]?.id || '', house_id: '', amount: 0, remark: '' }
  prepayHouseList.value = []
  currentPrepayBalance.value = '0.00'
  prepayDialogVisible.value = true
}

async function loadHousePrepay() {
  if (!prepayForm.value.house_id) {
    currentPrepayBalance.value = '0.00'
    return
  }
  try {
    const res = await request.get(`/fees/prepay/${prepayForm.value.house_id}`)
    currentPrepayBalance.value = (+res.balance).toFixed(2)
  } catch {
    currentPrepayBalance.value = '0.00'
  }
}

async function submitPrepay() {
  if (!prepayForm.value.house_id) {
    ElMessage.warning('请选择房屋')
    return
  }
  if (prepayForm.value.amount <= 0) {
    ElMessage.warning('充值金额必须大于0')
    return
  }
  prepaySubmitting.value = true
  try {
    const res = await request.post(`/fees/prepay/${prepayForm.value.house_id}`, {
      amount: prepayForm.value.amount,
      remark: prepayForm.value.remark
    })
    const house = prepayHouseList.value.find(h => h.id === prepayForm.value.house_id)
    prepayResult.value = {
      amount: res.amount,
      balance: res.balance,
      house_name: house ? house.room_no + ' - ' + house.owner_name : ''
    }
    prepayDialogVisible.value = false
    prepaySuccessVisible.value = true
  } finally {
    prepaySubmitting.value = false
  }
}

function openPay(row) {
  payBill.value = row
  payForm.value = { amount: +(row.amount + row.late_fee - row.paid_amount).toFixed(2), use_prepay: 0, payment_method: 'cash', remark: '' }
  prepayBalance.value = 0
  payDialogVisible.value = true
}

async function loadPrepay() {
  if (!payBill.value.house_id) return
  try {
    const res = await request.get(`/fees/prepay/${payBill.value.house_id}`)
    prepayBalance.value = +res.balance || 0
  } catch { prepayBalance.value = 0 }
}

async function submitPay() {
  if (payForm.value.amount + payForm.value.use_prepay <= 0) {
    ElMessage.warning('缴费金额必须大于0')
    return
  }
  const res = await request.post(`/fees/bills/${payBill.value.id}/pay`, {
    bill_id: payBill.value.id,
    amount: payForm.value.amount,
    payment_method: payForm.value.payment_method,
    use_prepay: payForm.value.use_prepay,
    remark: payForm.value.remark
  })
  ElMessage.success(res.message)
  payDialogVisible.value = false
  load()
}

async function openDetail(row) {
  detailBill.value = row
  detailDialogVisible.value = true
  recordsLoading.value = true
  try {
    paymentRecords.value = await request.get(`/fees/bills/${row.id}/records`)
  } catch { paymentRecords.value = [] }
  recordsLoading.value = false
}

watch(() => form.value.community_id, async (v) => {
  if (v) houseList.value = await request.get(`/communities/${v}/houses`)
})

watch(() => prepayForm.value.community_id, async (v) => {
  if (v) {
    prepayHouseList.value = await request.get(`/communities/${v}/houses`)
    prepayForm.value.house_id = ''
    currentPrepayBalance.value = '0.00'
  }
})

watch(() => prepayForm.value.house_id, async () => {
  loadHousePrepay()
})

onMounted(async () => {
  communities.value = await request.get('/communities')
  feeItems.value = await request.get('/fees/items')
  load()
})
</script>
