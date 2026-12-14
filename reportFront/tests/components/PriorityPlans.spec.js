import { afterEach, describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import PriorityPlans from '@/components/PriorityPlans.vue'
import { toReportViewModel } from '@/data/reportAdapter.js'
import { reportAssets } from '@/data/report.js'
import { reportDto } from '../fixtures/reportDto.js'

const originalUrl = window.location.href

afterEach(() => {
  window.history.replaceState({}, '', originalUrl)
})

async function page(flags, imageUrl = '') {
  window.history.replaceState({}, '', '/#/?reportId=R1&userId=1001')
  const dto = structuredClone(reportDto)
  Object.assign(dto.systems[0].recommendation, flags)
  if (imageUrl) dto.systems[0].recommendation.image_url = imageUrl
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', name: 'home', component: { template: '<div />' } },
      { path: '/plans/:planId', name: 'plan-detail', component: { template: '<div />' } },
    ],
  })
  await router.push('/')
  return mount(PriorityPlans, {
    props: { report: toReportViewModel(dto) },
    global: { plugins: [router] },
  })
}

describe('PriorityPlans home actions', () => {
  it('shows two type buttons when a plan has both nutrition and TCM content', async () => {
    const wrapper = await page({ has_nutrition: true, has_tcm: true })
    const actions = wrapper.findAll('.management-plan-row')[0].findAll('.management-plan-action')
    expect(actions).toHaveLength(2)
    expect(actions[0].text()).toContain('营养保健方案')
    expect(actions[1].text()).toContain('中医调理方案')
    expect(actions[0].attributes('href')).toContain('planSection=nutrition')
    expect(actions[1].attributes('href')).toContain('planSection=tcm')
    wrapper.unmount()
  })

  it('does not navigate when the left information area is clicked', async () => {
    const wrapper = await page({ has_nutrition: true, has_tcm: true })
    const main = wrapper.get('.management-plan-main')
    expect(main.element.tagName).toBe('DIV')
    expect(main.attributes('href')).toBeUndefined()
    wrapper.unmount()
  })

  it('uses the plan image as the cover and falls back to the product image', async () => {
    const withPlanImage = await page(
      { has_nutrition: true, has_tcm: true },
      '/assets/sleep-health-management-plan.png',
    )
    expect(withPlanImage.get('.management-plan-visual img').attributes('src')).toBe(
      reportAssets.sleepPlanImage,
    )
    withPlanImage.unmount()

    const fallback = await page({ has_nutrition: true, has_tcm: true })
    expect(fallback.get('.management-plan-visual img').attributes('src')).toBe('./睡眠管理.png')
    fallback.unmount()
  })

  it('keeps the single view-plan action when only one content type exists', async () => {
    const wrapper = await page({ has_nutrition: true, has_tcm: false })
    const actions = wrapper.findAll('.management-plan-row')[0].findAll('.management-plan-action')
    expect(actions).toHaveLength(1)
    expect(actions[0].text()).toContain('查看方案')
    wrapper.unmount()
  })
})
