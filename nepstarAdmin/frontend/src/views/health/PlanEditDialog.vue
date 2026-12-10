<template>
  <el-dialog
    :model-value="visible"
    :title="isEdit ? $t('health.planEdit') : $t('health.planCreate')"
    width="820px"
    :close-on-click-modal="false"
    @update:model-value="(v: boolean) => emit('update:visible', v)"
  >
    <el-form ref="formRef" :model="form" :rules="rules" label-width="160px" v-loading="loading">
      <el-form-item :label="$t('health.planName')" prop="name">
        <el-input v-model="form.name" maxlength="100" />
      </el-form-item>
      <el-form-item :label="$t('health.planOverallDesc')">
        <el-input v-model="form.description" type="textarea" :rows="2" maxlength="500" />
      </el-form-item>
      <el-form-item :label="$t('health.planImage')">
        <div class="plan-image-box">
          <div v-if="form.image_url" class="plan-image-preview-wrap">
            <img :src="form.image_url" class="plan-image-preview" alt="" />
            <button
              type="button"
              class="plan-image-remove"
              :aria-label="$t('common.delete')"
              @click="form.image_url = ''"
            >
              <el-icon><Close /></el-icon>
            </button>
          </div>
          <el-upload
            v-else
            :show-file-list="false"
            accept="image/*"
            :http-request="handlePlanImageUpload"
            :before-upload="beforePlanImageUpload"
          >
            <el-button type="primary" plain>{{ $t('health.planImageUpload') }}</el-button>
          </el-upload>
        </div>
      </el-form-item>
      <el-form-item :label="$t('health.planTriggerScore')" prop="trigger_score_below">
        <div class="trigger-score">
          <el-input-number v-model="form.trigger_score_below" :min="0" :max="100" :step="1" />
          <span>{{ $t('health.scoreUnit') }}</span>
          <span class="trigger-score-hint">（{{ $t('health.planTriggerHint') }}）</span>
        </div>
      </el-form-item>

      <el-form-item :label="$t('health.planNutritionDescription')">
        <el-input v-model="form.nutrition_description" type="textarea" :rows="2" maxlength="500" />
      </el-form-item>
      <el-form-item :label="$t('health.planProductSection')">
        <div class="picker-box">
          <el-select
            :model-value="productIds"
            multiple
            filterable
            :placeholder="$t('health.selectProducts')"
            style="width: 100%"
            @update:model-value="setProductIds"
          >
            <el-option v-for="p in products" :key="p.id" :label="p.name" :value="p.id" />
          </el-select>
          <div v-if="productIds.length" class="ordered">
            <div v-for="(pid, idx) in productIds" :key="pid" class="ordered-row">
              <span class="idx">{{ idx + 1 }}</span>
              <span class="name">{{ productName(pid) }}</span>
              <span class="ops">
                <el-button text size="small" :disabled="idx === 0" @click="moveProduct(idx, -1)">↑</el-button>
                <el-button text size="small" :disabled="idx === productIds.length - 1" @click="moveProduct(idx, 1)">↓</el-button>
                <el-button text size="small" type="danger" @click="removeProduct(idx)">{{ $t('common.delete') }}</el-button>
              </span>
            </div>
          </div>
        </div>
      </el-form-item>

      <el-form-item :label="$t('health.planTcmDescription')">
        <el-input v-model="form.tcm_description" type="textarea" :rows="2" maxlength="500" />
      </el-form-item>
      <el-form-item :label="$t('health.planTcmProductSection')">
        <div class="picker-box">
          <el-select
            :model-value="tcmProductIds"
            multiple
            filterable
            :placeholder="$t('health.selectProducts')"
            style="width: 100%"
            @update:model-value="setTcmProductIds"
          >
            <el-option v-for="p in products" :key="p.id" :label="p.name" :value="p.id" />
          </el-select>
          <div v-if="tcmProductIds.length" class="ordered">
            <div v-for="(pid, idx) in tcmProductIds" :key="pid" class="ordered-row">
              <span class="idx">{{ idx + 1 }}</span>
              <span class="name">{{ productName(pid) }}</span>
              <span class="ops">
                <el-button text size="small" :disabled="idx === 0" @click="moveTcmProduct(idx, -1)">↑</el-button>
                <el-button text size="small" :disabled="idx === tcmProductIds.length - 1" @click="moveTcmProduct(idx, 1)">↓</el-button>
                <el-button text size="small" type="danger" @click="removeTcmProduct(idx)">{{ $t('common.delete') }}</el-button>
              </span>
            </div>
          </div>
        </div>
      </el-form-item>

      <el-form-item :label="$t('health.planIndicators')">
        <div class="tree-box">
          <p class="tree-hint">{{ $t('health.strictHint') }}</p>
          <el-tree
            ref="treeRef"
            :data="indicatorTree"
            node-key="id"
            show-checkbox
            check-strictly
            default-expand-all
            :expand-on-click-node="false"
            :props="{ children: 'children', label: 'name' }"
          >
            <template #default="{ data }">
              <span>
                {{ data.name }}
                <span class="code">({{ data.code }})</span>
                <el-tag v-if="data.status === 0" size="small" type="info" class="off">{{ $t('common.disabled') }}</el-tag>
              </span>
            </template>
          </el-tree>
        </div>
      </el-form-item>

      <el-form-item :label="$t('health.sort')">
        <el-input-number v-model="form.sort_order" :min="0" :max="9999" />
      </el-form-item>
      <el-form-item :label="$t('common.status')">
        <el-switch v-model="form.status" :active-value="1" :inactive-value="0" />
      </el-form-item>
    </el-form>

    <template #footer>
      <el-button @click="emit('update:visible', false)">{{ $t('common.cancel') }}</el-button>
      <el-button type="primary" :loading="submitting" @click="submit">{{ $t('common.save') }}</el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage, type FormInstance, type FormRules, type TreeInstance } from 'element-plus'
import { Close } from '@element-plus/icons-vue'
import {
  PRODUCT_MAX_IMAGE_BYTES,
  createPlan,
  fetchIndicatorTree,
  fetchPlan,
  fetchProducts,
  updatePlan,
  uploadProductImage,
  type IndicatorNode,
  type ProductListItem,
} from '@/api/health'

const props = defineProps<{ visible: boolean; plan: any }>()
const emit = defineEmits<{ 'update:visible': [boolean]; saved: [] }>()

const { t } = useI18n()
const formRef = ref<FormInstance>()
const treeRef = ref<TreeInstance>()
const loading = ref(false)
const submitting = ref(false)

const products = ref<ProductListItem[]>([])
const indicatorTree = ref<IndicatorNode[]>([])

const form = ref({ name: '', description: '', image_url: '', nutrition_description: '', tcm_description: '', trigger_score_below: 80, sort_order: 0, status: 1 })
const productIds = ref<number[]>([])
const tcmProductIds = ref<number[]>([])
const indicatorIds = ref<number[]>([])

const isEdit = computed(() => !!props.plan?.id)

const rules: FormRules = {
  name: [{ required: true, message: t('health.nameRequired'), trigger: 'blur' }],
}

function productName(id: number): string {
  return products.value.find((p) => p.id === id)?.name || String(id)
}

function dedup(ids: number[]): number[] {
  const seen = new Set<number>()
  const out: number[] = []
  for (const id of ids) {
    if (!seen.has(id)) {
      seen.add(id)
      out.push(id)
    }
  }
  return out
}

function errText(key?: string): string {
  if (!key) return t('health.operationFailed')
  const msg = t(`health.${key}`)
  return msg.startsWith('health.') ? t('health.operationFailed') : msg
}

// ---- exposed-for-test helpers (also used by the template) ----
function setProductIds(ids: number[] | undefined) {
  productIds.value = dedup(ids || [])
}

function removeProduct(idx: number) {
  productIds.value = productIds.value.filter((_, i) => i !== idx)
}

function moveProduct(idx: number, dir: number) {
  const list = [...productIds.value]
  const target = idx + dir
  if (target < 0 || target >= list.length) return
  ;[list[idx], list[target]] = [list[target], list[idx]]
  productIds.value = list
}

function setTcmProductIds(ids: number[] | undefined) {
  tcmProductIds.value = dedup(ids || [])
}

function removeTcmProduct(idx: number) {
  tcmProductIds.value = tcmProductIds.value.filter((_, i) => i !== idx)
}

function moveTcmProduct(idx: number, dir: number) {
  const list = [...tcmProductIds.value]
  const target = idx + dir
  if (target < 0 || target >= list.length) return
  ;[list[idx], list[target]] = [list[target], list[idx]]
  tcmProductIds.value = list
}

function syncIndicatorsFromKeys(keys: (string | number)[]) {
  indicatorIds.value = dedup(keys.map((k) => Number(k)))
}

function beforePlanImageUpload(file: File): boolean {
  if (!file.type.startsWith('image/')) {
    ElMessage.error(t('health.uploadInvalidType'))
    return false
  }
  if (file.size > PRODUCT_MAX_IMAGE_BYTES) {
    ElMessage.error(t('health.uploadTooLarge'))
    return false
  }
  return true
}

async function handlePlanImageUpload(options: any): Promise<void> {
  try {
    const r = await uploadProductImage(options.file)
    const url = r?.data?.url
    if (url) form.value.image_url = url
  } catch (e: any) {
    ElMessage.error(errText(e?.message))
  }
}

function buildPayload() {
  return {
    name: form.value.name,
    description: form.value.description,
    image_url: form.value.image_url,
    nutrition_description: form.value.nutrition_description,
    tcm_description: form.value.tcm_description,
    trigger_score_below: form.value.trigger_score_below,
    sort_order: form.value.sort_order,
    status: form.value.status,
    product_ids: [...productIds.value],
    tcm_product_ids: [...tcmProductIds.value],
    indicator_ids: [...indicatorIds.value],
  }
}

async function load() {
  const [prodRes, treeRes] = await Promise.all([fetchProducts({ page: 1, page_size: 200 }), fetchIndicatorTree({})])
  products.value = prodRes.data?.records || []
  indicatorTree.value = treeRes.data || []

  if (props.plan?.id) {
    loading.value = true
    try {
      const r = await fetchPlan(props.plan.id)
      const d = r.data
      form.value = {
        name: d.name,
        description: d.description || '',
        image_url: d.image_url || '',
        nutrition_description: d.nutrition_description || '',
        tcm_description: d.tcm_description || '',
        trigger_score_below: d.trigger_score_below ?? 80,
        sort_order: d.sort_order ?? 0,
        status: d.status,
      }
      productIds.value = dedup((d.products || []).map((p: any) => p.product_id))
      tcmProductIds.value = dedup((d.tcm_products || []).map((p: any) => p.product_id))
      indicatorIds.value = dedup((d.indicators || []).map((i: any) => i.indicator_id))
      setTimeout(() => treeRef.value?.setCheckedKeys(indicatorIds.value), 0)
    } catch (e: any) {
      ElMessage.error(errText(e?.message))
    } finally {
      loading.value = false
    }
  } else {
    form.value = { name: '', description: '', image_url: '', nutrition_description: '', tcm_description: '', trigger_score_below: 80, sort_order: 0, status: 1 }
    productIds.value = []
    tcmProductIds.value = []
    indicatorIds.value = []
  }
}

watch(
  () => props.visible,
  async (v) => {
    if (v) await load()
  },
  { immediate: true },
)

async function submit() {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return
  // strict-precise: take exactly the checked nodes (check-strictly => no parent auto-check)
  const checked = (treeRef.value?.getCheckedKeys() || []) as number[]
  syncIndicatorsFromKeys(checked)
  submitting.value = true
  try {
    const payload = buildPayload()
    if (isEdit.value) {
      await updatePlan(props.plan.id, payload)
      ElMessage.success(t('health.planUpdateSuccess'))
    } else {
      await createPlan(payload)
      ElMessage.success(t('health.planCreateSuccess'))
    }
    emit('saved')
    emit('update:visible', false)
  } catch (e: any) {
    ElMessage.error(errText(e?.message))
  } finally {
    submitting.value = false
  }
}

defineExpose({ form, productIds, tcmProductIds, indicatorIds, setProductIds, removeProduct, moveProduct, setTcmProductIds, removeTcmProduct, moveTcmProduct, syncIndicatorsFromKeys, buildPayload })
</script>

<style scoped>
.picker-box { width: 100%; }
.ordered { margin-top: 8px; border: 1px solid #e2e8f0; border-radius: 8px; padding: 4px 8px; }
.ordered-row { display: flex; align-items: center; gap: 10px; padding: 3px 0; }
.idx { width: 20px; color: #94a3b8; font-size: 12px; }
.name { flex: 1; }
.tree-box { max-height: 30vh; overflow-y: auto; border: 1px solid #e2e8f0; border-radius: 8px; padding: 8px; width: 100%; box-sizing: border-box; }
.trigger-score { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; color: #64748b; }
.trigger-score-hint { color: #94a3b8; font-size: 12px; }
.tree-hint { color: #94a3b8; font-size: 12px; margin: 0 0 6px 4px; }
.plan-image-box { display: flex; align-items: flex-start; gap: 12px; width: 100%; }
.plan-image-preview-wrap { position: relative; }
.plan-image-preview { display: block; width: 160px; height: 100px; object-fit: contain; border: 1px solid #e2e8f0; border-radius: 8px; background: #fff; }
.plan-image-remove { position: absolute; top: -8px; right: -8px; display: grid; place-items: center; width: 22px; height: 22px; padding: 0; border: 0; border-radius: 50%; background: #f56c6c; color: #fff; cursor: pointer; box-shadow: 0 1px 4px rgb(0 0 0 / 20%); }
.plan-image-remove:hover { background: #f78989; }
.plan-image-remove .el-icon { font-size: 13px; }
.code { color: #94a3b8; font-size: 12px; }
.off { margin-left: 6px; }
</style>
