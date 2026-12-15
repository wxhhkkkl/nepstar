<template>
  <el-dialog
    :model-value="visible"
    :title="title"
    width="820px"
    :close-on-click-modal="false"
    @update:model-value="(v: boolean) => emit('update:visible', v)"
  >
    <div class="import-body">
      <p class="hint">{{ hint }}</p>
      <div v-if="showDefaultImage" class="default-image">
        <img :src="DEFAULT_IMAGE_URL" alt="" class="default-thumb" />
        <span>{{ $t('health.importDefaultImageHint') }}</span>
      </div>

      <div class="steps">
        <el-button plain :loading="downloading" @click="downloadTemplate">
          {{ $t('health.downloadTemplate') }}
        </el-button>
        <el-upload
          drag
          action="#"
          accept=".xlsx"
          :auto-upload="false"
          :show-file-list="false"
          :on-change="handleFileChange"
        >
          <div class="upload-text">{{ $t('health.importChooseFile') }}</div>
          <div class="upload-tip">{{ $t('health.importOnlyXlsx') }}</div>
        </el-upload>
        <div v-if="file" class="picked">{{ $t('health.importPickedFile') }}: {{ file.name }}</div>
      </div>

      <el-alert v-if="errorMsg" :title="errorMsg" type="error" show-icon :closable="false" />

      <template v-if="result">
        <div class="summary">
          {{ $t('health.importSummary', { imported: result.imported, skipped: result.skipped, failed: result.failed }) }}
        </div>
        <el-table :data="result.rows" size="small" max-height="280" border>
          <el-table-column :label="$t('health.importRowNo')" prop="row" width="64" />
          <el-table-column :label="$t('health.importRowName')" prop="name" min-width="130" />
          <el-table-column :label="$t('common.status')" width="90">
            <template #default="{ row }">
              <el-tag :type="statusType(row.status)" size="small">
                {{ statusLabel(row.status) }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column :label="$t('health.importRowDetail')" min-width="260">
            <template #default="{ row }">{{ rowDetail(row) }}</template>
          </el-table-column>
        </el-table>
      </template>
    </div>

    <template #footer>
      <el-button @click="emit('update:visible', false)">{{ $t('common.cancel') }}</el-button>
      <el-button type="primary" :loading="submitting" :disabled="!file" @click="startImport">
        {{ $t('health.startImport') }}
      </el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import type { ImportRowResult, ImportSummary } from '@/api/health'

const props = defineProps<{
  visible: boolean
  title: string
  hint: string
  templateFilename: string
  downloadTemplateFile: () => Promise<Blob>
  importFile: (file: File) => Promise<any>
  showDefaultImage?: boolean
}>()
const emit = defineEmits<{ 'update:visible': [boolean]; imported: [] }>()

const { t } = useI18n()
const DEFAULT_IMAGE_URL = '/api/v1/assets/default-product.png'
const file = ref<File | null>(null)
const submitting = ref(false)
const downloading = ref(false)
const errorMsg = ref('')
const result = ref<ImportSummary | null>(null)

watch(
  () => props.visible,
  (visible) => {
    if (visible) {
      file.value = null
      result.value = null
      errorMsg.value = ''
    }
  },
)

function translateKey(key?: string | null): string {
  if (!key) return ''
  const msg = t(`health.${key.replace(/\./g, '_')}`)
  return msg.startsWith('health.') ? '' : msg
}

function handleFileChange(uploadFile: any) {
  const raw: File | undefined = uploadFile?.raw
  if (!raw) return
  if (!raw.name.toLowerCase().endsWith('.xlsx')) {
    file.value = null
    errorMsg.value = translateKey('import.invalid_file') || t('health.operationFailed')
    return
  }
  errorMsg.value = ''
  result.value = null
  file.value = raw
}

async function downloadTemplate() {
  downloading.value = true
  try {
    const blob = await props.downloadTemplateFile()
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = props.templateFilename
    link.click()
    URL.revokeObjectURL(url)
  } catch (e: any) {
    ElMessage.error(e?.message || t('health.operationFailed'))
  } finally {
    downloading.value = false
  }
}

async function startImport() {
  if (!file.value) return
  submitting.value = true
  result.value = null
  errorMsg.value = ''
  try {
    const response = await props.importFile(file.value)
    result.value = response?.data as ImportSummary
    emit('imported')
  } catch (e: any) {
    errorMsg.value = translateKey(e?.message) || t('health.operationFailed')
  } finally {
    submitting.value = false
  }
}

function statusType(status: string): 'success' | 'warning' | 'danger' {
  if (status === 'imported') return 'success'
  if (status === 'skipped') return 'warning'
  return 'danger'
}

function statusLabel(status: string): string {
  return t(`health.import_status_${status}`)
}

function rowDetail(row: ImportRowResult): string {
  const parts: string[] = []
  if (row.message) {
    const msg = translateKey(row.message)
    if (msg) parts.push(msg)
  }
  if (row.unmatched_images?.length) {
    parts.push(`${t('health.importUnmatchedImages')}: ${row.unmatched_images.join(', ')}`)
  }
  if (row.used_default_image) parts.push(t('health.importUsedDefaultImage'))
  if (row.images_truncated) parts.push(t('health.importImagesTruncated'))
  if (row.unmatched_products?.length) {
    parts.push(`${t('health.importUnmatchedProducts')}: ${row.unmatched_products.join(', ')}`)
  }
  if (row.unmatched_tcm_products?.length) {
    parts.push(`${t('health.importUnmatchedTcmProducts')}: ${row.unmatched_tcm_products.join(', ')}`)
  }
  if (row.unmatched_indicators?.length) {
    parts.push(`${t('health.importUnmatchedIndicators')}: ${row.unmatched_indicators.join(', ')}`)
  }
  return parts.join('；')
}

defineExpose({ file, result, submitting, errorMsg, handleFileChange, startImport, rowDetail })
</script>

<style scoped>
.import-body { display: flex; flex-direction: column; gap: 12px; }
.hint { margin: 0; color: #475569; font-size: 13px; line-height: 1.6; }
.default-image { display: flex; align-items: center; gap: 10px; color: #64748b; font-size: 12px; }
.default-thumb { width: 72px; height: 54px; object-fit: cover; border: 1px solid #e2e8f0; border-radius: 6px; }
.steps { display: flex; flex-direction: column; gap: 8px; }
.steps :deep(.el-upload-dragger) { padding: 16px; }
.upload-text { color: #334155; font-size: 13px; }
.upload-tip { color: #94a3b8; font-size: 12px; margin-top: 4px; }
.picked { color: #0f172a; font-size: 13px; }
.summary { font-size: 13px; color: #1e293b; font-weight: 600; }
</style>
