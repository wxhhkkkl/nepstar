<template>
  <div class="page">
    <h2 class="page-title">{{ $t('health.materialMgmt') }}</h2>
    <div class="card">
      <div class="tb">
        <el-input v-model="kw" :placeholder="$t('health.searchMaterial')" style="width: 280px" clearable @input="fetchList" />
        <input
          ref="fileInput"
          class="hidden-input"
          type="file"
          accept="image/*"
          multiple
          @change="onFilesPicked"
        />
        <el-button type="primary" :loading="uploading" @click="pickFiles">
          <el-icon><Upload /></el-icon>
          {{ uploading ? $t('health.materialUploading', { done: uploadDone, total: uploadTotal }) : $t('health.materialBatchUpload') }}
        </el-button>
      </div>
      <p class="hint">{{ $t('health.materialHint') }}</p>

      <el-table :data="list" v-loading="loading" stripe :empty-text="$t('common.noData')">
        <el-table-column :label="$t('health.materialPreview')" width="100">
          <template #default="{ row }">
            <el-image
              :src="row.url"
              :preview-src-list="[row.url]"
              preview-teleported
              fit="cover"
              class="thumb"
            />
          </template>
        </el-table-column>
        <el-table-column :label="$t('health.materialFileName')" prop="file_name" min-width="200" />
        <el-table-column :label="$t('health.materialUrl')" min-width="260">
          <template #default="{ row }">
            <span class="url-text">{{ row.url }}</span>
          </template>
        </el-table-column>
        <el-table-column :label="$t('health.materialSize')" width="110">
          <template #default="{ row }">{{ formatSize(row.size_bytes) }}</template>
        </el-table-column>
        <el-table-column :label="$t('health.materialUploadTime')" width="170">
          <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
        </el-table-column>
        <el-table-column :label="$t('common.operation')" width="90" fixed="right">
          <template #default="{ row }">
            <el-popconfirm :title="$t('health.materialConfirmDelete')" @confirm="handleDelete(row.id)">
              <template #reference>
                <el-button text type="danger" size="small">{{ $t('common.delete') }}</el-button>
              </template>
            </el-popconfirm>
          </template>
        </el-table-column>
      </el-table>

      <div class="pager">
        <el-pagination
          :total="total" v-model:current-page="page" :page-size="pageSize"
          layout="prev,pager,next" @change="fetchList" background
        />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import { Upload } from '@element-plus/icons-vue'
import { deleteMaterial, fetchMaterials, uploadMaterialsBatch, type MaterialItem } from '@/api/health'

const CHUNK_SIZE = 10

const { t } = useI18n()
const list = ref<MaterialItem[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const loading = ref(false)
const kw = ref('')
const fileInput = ref<HTMLInputElement>()

const uploading = ref(false)
const uploadDone = ref(0)
const uploadTotal = ref(0)

function errText(key?: string): string {
  if (!key) return t('health.operationFailed')
  const msg = t(`health.${key.replace(/\./g, '_')}`)
  return msg.startsWith('health.') ? t('health.operationFailed') : msg
}

async function fetchList() {
  loading.value = true
  try {
    const r = await fetchMaterials({ page: page.value, page_size: pageSize.value, keyword: kw.value })
    list.value = r.data.records
    total.value = r.data.total
  } finally {
    loading.value = false
  }
}

function pickFiles() {
  if (uploading.value) return
  fileInput.value?.click()
}

async function onFilesPicked(event: Event) {
  const input = event.target as HTMLInputElement
  const picked = Array.from(input.files || [])
  input.value = ''
  if (!picked.length) return
  const images = picked.filter((f) => f.type.startsWith('image/'))
  if (images.length !== picked.length) {
    ElMessage.warning(t('health.materialNonImageIgnored'))
  }
  if (!images.length) return

  uploading.value = true
  uploadDone.value = 0
  uploadTotal.value = images.length
  let uploaded = 0
  let replaced = 0
  let failed = 0
  try {
    for (let i = 0; i < images.length; i += CHUNK_SIZE) {
      const chunk = images.slice(i, i + CHUNK_SIZE)
      try {
        const r = await uploadMaterialsBatch(chunk)
        uploaded += r.data?.uploaded || 0
        replaced += r.data?.replaced || 0
        failed += r.data?.failed || 0
      } catch {
        failed += chunk.length
      }
      uploadDone.value = Math.min(i + CHUNK_SIZE, images.length)
    }
    const summary = t('health.materialUploadSummary', { uploaded, replaced, failed })
    if (failed > 0) ElMessage.warning(summary)
    else ElMessage.success(summary)
    await fetchList()
  } finally {
    uploading.value = false
  }
}

async function handleDelete(id: number) {
  try {
    await deleteMaterial(id)
    ElMessage.success(t('health.materialDeleteSuccess'))
    await fetchList()
  } catch (e: any) {
    ElMessage.error(errText(e?.message))
  }
}

function formatSize(bytes?: number | null): string {
  if (!bytes && bytes !== 0) return '-'
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`
}

function formatTime(value?: string): string {
  if (!value) return '-'
  return value.replace('T', ' ').slice(0, 19)
}

defineExpose({ list, fetchList, onFilesPicked })
onMounted(fetchList)
</script>

<style scoped>
.page { max-width: 1400px; }
.page-title { font-size: 22px; font-weight: 600; color: #1e293b; margin-bottom: 20px; }
.card { background: #fff; border-radius: 12px; padding: 24px; box-shadow: 0 1px 3px rgba(0,0,0,.06),0 1px 2px rgba(0,0,0,.04); }
.tb { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; }
.hint { color: #64748b; font-size: 12px; margin: 0 0 14px; }
.hidden-input { display: none; }
.thumb { width: 64px; height: 48px; border-radius: 6px; border: 1px solid #e2e8f0; }
.url-text { color: #64748b; font-size: 12px; word-break: break-all; }
.pager { margin-top: 16px; display: flex; justify-content: flex-end; }
</style>
