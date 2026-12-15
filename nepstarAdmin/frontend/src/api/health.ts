import api from '@/api/client';

export interface IndicatorNode {
  id: number;
  parent_id: number | null;
  code: string;
  name: string;
  description?: string | null;
  status: number;
  sort_order: number;
  /** 报告数据中的数字标识；只有登记了它的指标才会出现在报告里 */
  target_id?: number | null;
  report_status_text?: string | null;
  report_summary?: string | null;
  report_interpretation?: string | null;
  report_actions?: string[];
  children: IndicatorNode[];
}

export interface IndicatorPayload {
  parent_id?: number | null;
  code?: string;
  name?: string;
  description?: string | null;
  sort_order?: number;
  status?: number;
  target_id?: number | null;
  report_status_text?: string | null;
  report_summary?: string | null;
  report_interpretation?: string | null;
  report_actions?: string[] | null;
}

export async function fetchIndicatorTree(params: { keyword?: string; status?: number } = {}) {
  return api.get('/indicators/tree', { params });
}

export async function createIndicator(payload: IndicatorPayload) {
  return api.post('/indicators', payload);
}

export async function updateIndicator(id: number, payload: IndicatorPayload) {
  return api.put(`/indicators/${id}`, payload);
}

export async function deleteIndicator(id: number) {
  return api.delete(`/indicators/${id}`);
}

// ---- products (商品) ----

export const PRODUCT_MAX_IMAGE_COUNT = 10;
export const PRODUCT_MAX_IMAGE_BYTES = 10 * 1024 * 1024;

export interface ProductImage {
  id?: number;
  url: string;
  sort_order: number;
}

export interface ProductListItem {
  id: number;
  name: string;
  description?: string | null;
  cover_url?: string | null;
  status: number;
  sort_order: number;
  created_at?: string;
  updated_at?: string | null;
}

export interface ProductDetail extends ProductListItem {
  detail_html?: string | null;
  images: ProductImage[];
}

export interface ProductPayload {
  name?: string;
  description?: string | null;
  detail_html?: string | null;
  status?: number;
  sort_order?: number;
  images?: { url: string; sort_order: number }[];
}

export async function fetchProducts(params: { page?: number; page_size?: number; keyword?: string } = {}) {
  return api.get('/products', { params });
}

export async function fetchProduct(id: number) {
  return api.get(`/products/${id}`);
}

export async function createProduct(payload: ProductPayload) {
  return api.post('/products', payload);
}

export async function updateProduct(id: number, payload: ProductPayload) {
  return api.put(`/products/${id}`, payload);
}

export async function deleteProduct(id: number) {
  return api.delete(`/products/${id}`);
}

export async function uploadProductImage(file: File) {
  const form = new FormData();
  form.append('file', file);
  return api.post('/products/upload-image', form, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
}

// ---- plans (健康方案) ----

export interface PlanListItem {
  id: number;
  name: string;
  description?: string | null;
  image_url?: string | null;
  nutrition_description?: string | null;
  tcm_description?: string | null;
  /** 低于此分值才推荐该计划，对应 sa_plan.trigger_score_below */
  trigger_score_below: number;
  status: number;
  sort_order: number;
  product_count: number;
  indicator_count: number;
  created_at?: string;
  updated_at?: string | null;
}

export interface PlanProductLink {
  product_id: number;
  name: string;
  cover_url?: string | null;
  sort_order: number;
}

export interface PlanIndicatorLink {
  indicator_id: number;
  level: 1 | 2;
  code: string;
  name: string;
  parent_id: number | null;
  parent_name?: string | null;
  status: number;
}

export interface PlanDetail extends PlanListItem {
  products: PlanProductLink[];
  tcm_products: PlanProductLink[];
  indicators: PlanIndicatorLink[];
}

export interface PlanPayload {
  name?: string;
  description?: string | null;
  image_url?: string | null;
  nutrition_description?: string | null;
  tcm_description?: string | null;
  trigger_score_below?: number;
  status?: number;
  sort_order?: number;
  product_ids?: number[];
  tcm_product_ids?: number[];
  indicator_ids?: number[];
}

export async function fetchPlans(params: { page?: number; page_size?: number; keyword?: string } = {}) {
  return api.get('/plans', { params });
}

export async function fetchPlan(id: number) {
  return api.get(`/plans/${id}`);
}

export async function createPlan(payload: PlanPayload) {
  return api.post('/plans', payload);
}

export async function updatePlan(id: number, payload: PlanPayload) {
  return api.put(`/plans/${id}`, payload);
}

export async function deletePlan(id: number) {
  return api.delete(`/plans/${id}`);
}

// ---- materials (素材库) ----

export interface MaterialItem {
  id: number;
  file_name: string;
  url: string;
  content_type?: string | null;
  size_bytes?: number | null;
  created_at?: string;
  updated_at?: string | null;
}

export interface MaterialUploadResult {
  uploaded: number;
  replaced: number;
  failed: number;
  results: {
    file_name: string;
    status: 'uploaded' | 'replaced' | 'failed';
    url?: string;
    message?: string;
  }[];
}

export async function fetchMaterials(params: { page?: number; page_size?: number; keyword?: string } = {}) {
  return api.get('/materials', { params });
}

export async function uploadMaterialsBatch(files: File[]) {
  const form = new FormData();
  files.forEach((file) => form.append('files', file));
  return api.post('/materials/batch-upload', form, {
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 120000,
  });
}

export async function deleteMaterial(id: number) {
  return api.delete(`/materials/${id}`);
}

// ---- excel bulk import (商品/方案) ----

export interface ImportRowResult {
  row: number;
  name: string;
  status: 'imported' | 'skipped' | 'failed';
  message?: string | null;
  matched_images?: string[];
  unmatched_images?: string[];
  used_default_image?: boolean;
  images_truncated?: boolean;
  unmatched_products?: string[];
  unmatched_tcm_products?: string[];
  unmatched_indicators?: string[];
}

export interface ImportSummary {
  imported: number;
  skipped: number;
  failed: number;
  rows: ImportRowResult[];
}

export async function importProductsExcel(file: File) {
  const form = new FormData();
  form.append('file', file);
  return api.post('/products/import-excel', form, {
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 120000,
  });
}

export async function downloadProductImportTemplate(): Promise<Blob> {
  return api.get('/products/import-template', { responseType: 'blob' }) as any;
}

export async function importPlansExcel(file: File) {
  const form = new FormData();
  form.append('file', file);
  return api.post('/plans/import-excel', form, {
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 120000,
  });
}

export async function downloadPlanImportTemplate(): Promise<Blob> {
  return api.get('/plans/import-template', { responseType: 'blob' }) as any;
}
