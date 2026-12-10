// @vitest-environment jsdom
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { nextTick } from 'vue';
import { mount, flushPromises } from '@vue/test-utils';
import ElementPlus from 'element-plus';
import { createI18n } from 'vue-i18n';
import zhCN from '@/i18n/zh-CN.json';

vi.mock('@/api/health', () => ({
  PRODUCT_MAX_IMAGE_BYTES: 10 * 1024 * 1024,
  uploadProductImage: vi.fn(),
  fetchProducts: vi.fn(),
  fetchIndicatorTree: vi.fn(),
  fetchPlan: vi.fn(),
  createPlan: vi.fn(),
  updatePlan: vi.fn(),
}));

import { createPlan, fetchIndicatorTree, fetchProducts } from '@/api/health';
import PlanEditDialog from '../PlanEditDialog.vue';

const i18n = createI18n({ legacy: false, locale: 'zh-CN', messages: { 'zh-CN': zhCN } });

function mountDialog() {
  return mount(PlanEditDialog, {
    props: { visible: true, plan: null },
    global: { plugins: [ElementPlus, i18n] },
  });
}

beforeEach(() => {
  vi.mocked(fetchProducts).mockResolvedValue({
    data: { records: [{ id: 5, name: '商品A' }, { id: 6, name: '商品B' }], total: 2 },
  } as any);
  vi.mocked(fetchIndicatorTree).mockResolvedValue({
    data: [
      {
        id: 1, parent_id: null, code: 'HT001', name: '体重管理', status: 1, sort_order: 1,
        children: [
          { id: 4, parent_id: 1, code: 'HT0011', name: '体脂率', status: 1, sort_order: 1, children: [] },
          { id: 5, parent_id: 1, code: 'HT0012', name: '基础代谢', status: 1, sort_order: 2, children: [] },
        ],
      },
    ],
  } as any);
  vi.mocked(createPlan).mockResolvedValue({ data: { id: 1 } } as any);
});

describe('PlanEditDialog', () => {
  it('loads product options and indicator tree on open', async () => {
    const wrapper = mountDialog();
    await flushPromises();
    expect(fetchProducts).toHaveBeenCalled();
    expect(fetchIndicatorTree).toHaveBeenCalled();
  });

  it('strict-precise: checked keys map 1:1 to indicator_ids (no children auto-added)', async () => {
    const wrapper = mountDialog();
    await flushPromises();
    (wrapper.vm as any).syncIndicatorsFromKeys([1]); // user ticked only the L1 node
    expect((wrapper.vm as any).buildPayload().indicator_ids).toEqual([1]);
  });

  it('de-duplicates repeated indicator keys', async () => {
    const wrapper = mountDialog();
    await flushPromises();
    (wrapper.vm as any).syncIndicatorsFromKeys([1, 1, 4, 4, 5]);
    expect((wrapper.vm as any).buildPayload().indicator_ids).toEqual([1, 4, 5]);
  });

  it('preserves and reorders the selected products', async () => {
    const wrapper = mountDialog();
    await flushPromises();
    (wrapper.vm as any).setProductIds([5, 6]);
    expect((wrapper.vm as any).buildPayload().product_ids).toEqual([5, 6]);
    (wrapper.vm as any).moveProduct(1, -1);
    expect((wrapper.vm as any).buildPayload().product_ids).toEqual([6, 5]);
    (wrapper.vm as any).removeProduct(0);
    expect((wrapper.vm as any).buildPayload().product_ids).toEqual([5]);
  });

  it('preserves and reorders the selected TCM products independently', async () => {
    const wrapper = mountDialog();
    await flushPromises();
    (wrapper.vm as any).setProductIds([5]);
    (wrapper.vm as any).setTcmProductIds([5, 6]);
    (wrapper.vm as any).moveTcmProduct(1, -1);
    expect((wrapper.vm as any).buildPayload().product_ids).toEqual([5]);
    expect((wrapper.vm as any).buildPayload().tcm_product_ids).toEqual([6, 5]);
    (wrapper.vm as any).removeTcmProduct(0);
    expect((wrapper.vm as any).buildPayload().tcm_product_ids).toEqual([5]);
  });

  it('builds a payload with the form fields', async () => {
    const wrapper = mountDialog();
    await flushPromises();
    (wrapper.vm as any).form.name = '体重管理方案';
    (wrapper.vm as any).form.status = 0;
    (wrapper.vm as any).form.nutrition_description = '营养保健说明';
    (wrapper.vm as any).form.tcm_description = '中医调理说明';
    (wrapper.vm as any).setTcmProductIds([6, 5]);
    const payload = (wrapper.vm as any).buildPayload();
    expect(payload.name).toBe('体重管理方案');
    expect(payload.status).toBe(0);
    expect(payload.nutrition_description).toBe('营养保健说明');
    expect(payload.tcm_description).toBe('中医调理说明');
    expect(payload.tcm_product_ids).toEqual([6, 5]);
    expect(payload.trigger_score_below).toBe(80);
  });

  it('sends the uploaded plan image in the payload', async () => {
    const wrapper = mountDialog();
    await flushPromises();
    (wrapper.vm as any).form.image_url = 'https://nepstar.oss-cn-beijing.aliyuncs.com/plan.png';
    expect((wrapper.vm as any).buildPayload().image_url).toBe(
      'https://nepstar.oss-cn-beijing.aliyuncs.com/plan.png',
    );
    wrapper.unmount();
  });

  it('removes the plan image from the top-right icon', async () => {
    const wrapper = mountDialog();
    await flushPromises();
    (wrapper.vm as any).form.image_url = 'https://nepstar.oss-cn-beijing.aliyuncs.com/plan.png';
    await nextTick();
    await wrapper.get('.plan-image-remove').trigger('click');
    expect((wrapper.vm as any).form.image_url).toBe('');
    wrapper.unmount();
  });

  it('places the trigger explanation after the score and wraps it in parentheses', async () => {
    const wrapper = mountDialog();
    await flushPromises();
    const triggerScore = wrapper.find('.trigger-score');
    expect((wrapper.vm as any).form.trigger_score_below).toBe(80);
    expect(triggerScore.find('.el-input-number').exists()).toBe(true);
    expect(triggerScore.find('.trigger-score-hint').element.textContent).toBe('（指标得分低于该分数时，报告页显示方案）');
    const children = Array.from(triggerScore.element.children);
    expect(children.findIndex((node) => node.classList.contains('el-input-number'))).toBeLessThan(
      children.findIndex((node) => node.classList.contains('trigger-score-hint')),
    );
  });
});
