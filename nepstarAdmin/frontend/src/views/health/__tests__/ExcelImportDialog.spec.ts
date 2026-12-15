// @vitest-environment jsdom
import { describe, it, expect, vi } from 'vitest';
import { flushPromises, mount } from '@vue/test-utils';
import { nextTick } from 'vue';
import ElementPlus from 'element-plus';
import { createI18n } from 'vue-i18n';
import zhCN from '@/i18n/zh-CN.json';
import ExcelImportDialog from '../ExcelImportDialog.vue';

const i18n = createI18n({ legacy: false, locale: 'zh-CN', messages: { 'zh-CN': zhCN } });

function mountDialog(overrides: Record<string, any> = {}) {
  const importFile = vi.fn().mockResolvedValue({
    data: {
      imported: 1,
      skipped: 1,
      failed: 1,
      rows: [
        { row: 2, name: '商品A', status: 'imported', message: null, unmatched_images: ['x.jpg'] },
        { row: 3, name: '商品B', status: 'skipped', message: 'product.import_exists' },
        { row: 4, name: '商品C', status: 'imported', used_default_image: true },
      ],
    },
  });
  const downloadTemplateFile = vi.fn().mockResolvedValue(new Blob(['x']));
  const wrapper = mount(ExcelImportDialog, {
    props: {
      visible: true,
      title: '导入商品',
      hint: '提示',
      templateFilename: 't.xlsx',
      downloadTemplateFile,
      importFile,
      showDefaultImage: true,
      ...overrides,
    },
    global: { plugins: [ElementPlus, i18n], stubs: { teleport: true } },
  });
  return { wrapper, importFile, downloadTemplateFile };
}

function xlsx(name = 'products.xlsx') {
  return new File(['x'], name, {
    type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
  });
}

describe('ExcelImportDialog', () => {
  it('shows the default image hint when enabled', async () => {
    const { wrapper } = mountDialog();
    await nextTick();
    await flushPromises();
    const img = wrapper.find('.default-image img');
    expect(img.exists()).toBe(true);
    expect(img.attributes('src')).toBe('/api/v1/assets/default-product.png');
  });

  it('rejects non-xlsx files on selection', () => {
    const { wrapper } = mountDialog();
    (wrapper.vm as any).handleFileChange({ raw: new File(['x'], 'a.csv') });
    expect((wrapper.vm as any).file).toBeNull();
    expect((wrapper.vm as any).errorMsg).toContain('.xlsx');
  });

  it('accepts xlsx and posts it through importFile', async () => {
    const { wrapper, importFile } = mountDialog();
    (wrapper.vm as any).handleFileChange({ raw: xlsx() });
    expect((wrapper.vm as any).file.name).toBe('products.xlsx');
    await (wrapper.vm as any).startImport();
    await flushPromises();
    expect(importFile).toHaveBeenCalledTimes(1);
    expect((wrapper.vm as any).result.imported).toBe(1);
    expect(wrapper.emitted('imported')).toBeTruthy();
  });

  it('translates backend message keys and builds row details', async () => {
    const { wrapper } = mountDialog();
    (wrapper.vm as any).handleFileChange({ raw: xlsx() });
    await (wrapper.vm as any).startImport();
    const rowDetail = (wrapper.vm as any).rowDetail;
    expect(rowDetail({ row: 2, name: 'A', status: 'imported', unmatched_images: ['x.jpg'] })).toContain(
      '未匹配图片: x.jpg',
    );
    expect(rowDetail({ row: 3, name: 'B', status: 'skipped', message: 'product.import_exists' })).toContain(
      '同名商品已存在',
    );
    expect(rowDetail({ row: 4, name: 'C', status: 'imported', used_default_image: true })).toContain(
      '使用默认图片',
    );
  });

  it('shows a translated error when import fails', async () => {
    const failing = vi.fn().mockRejectedValue({ message: 'product.import_missing_name_column' });
    const { wrapper } = mountDialog({ importFile: failing });
    (wrapper.vm as any).handleFileChange({ raw: xlsx() });
    await (wrapper.vm as any).startImport();
    await flushPromises();
    expect((wrapper.vm as any).errorMsg).toContain('商品名称');
    expect(wrapper.emitted('imported')).toBeFalsy();
  });
});
