// @vitest-environment jsdom
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { flushPromises, mount } from '@vue/test-utils';
import ElementPlus from 'element-plus';
import { createI18n } from 'vue-i18n';
import zhCN from '@/i18n/zh-CN.json';

vi.mock('@/api/health', () => ({
  fetchMaterials: vi.fn(),
  uploadMaterialsBatch: vi.fn(),
  deleteMaterial: vi.fn(),
}));

import { fetchMaterials, uploadMaterialsBatch } from '@/api/health';
import MaterialList from '../MaterialList.vue';

const i18n = createI18n({ legacy: false, locale: 'zh-CN', messages: { 'zh-CN': zhCN } });

function mountList() {
  return mount(MaterialList, { global: { plugins: [ElementPlus, i18n] } });
}

function imageFile(name: string) {
  return new File(['x'], name, { type: 'image/png' });
}

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(fetchMaterials).mockResolvedValue({
    data: {
      records: [
        {
          id: 1,
          file_name: 'a.jpg',
          url: 'https://x/a.jpg',
          size_bytes: 2048,
          created_at: '2026-12-15T10:00:00',
        },
      ],
      total: 1,
    },
  } as any);
  vi.mocked(uploadMaterialsBatch).mockImplementation(async (files: File[]) => ({
    data: { uploaded: files.length, replaced: 0, failed: 0, results: [] },
  }) as any);
});

describe('MaterialList', () => {
  it('loads and renders materials', async () => {
    const wrapper = mountList();
    await flushPromises();
    expect(fetchMaterials).toHaveBeenCalled();
    expect((wrapper.vm as any).list[0].file_name).toBe('a.jpg');
    expect(wrapper.text()).toContain('素材库');
    expect(wrapper.text()).toContain('a.jpg');
  });

  it('uploads selected images in chunks of 10', async () => {
    const wrapper = mountList();
    await flushPromises();
    const files = Array.from({ length: 12 }, (_, i) => imageFile(`p${i}.jpg`));
    await (wrapper.vm as any).onFilesPicked({ target: { files, value: 'fakepath' } });
    expect(uploadMaterialsBatch).toHaveBeenCalledTimes(2);
    expect(vi.mocked(uploadMaterialsBatch).mock.calls[0][0]).toHaveLength(10);
    expect(vi.mocked(uploadMaterialsBatch).mock.calls[1][0]).toHaveLength(2);
    expect(fetchMaterials).toHaveBeenCalledTimes(2);
  });

  it('ignores non-image files', async () => {
    const wrapper = mountList();
    await flushPromises();
    await (wrapper.vm as any).onFilesPicked({
      target: { files: [new File(['x'], 'a.txt', { type: 'text/plain' })], value: '' },
    });
    expect(uploadMaterialsBatch).not.toHaveBeenCalled();
  });
});
