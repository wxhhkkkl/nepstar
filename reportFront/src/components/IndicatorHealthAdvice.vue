<script setup>
import { computed, reactive, useId } from 'vue'

const props = defineProps({
  advice: { type: Object, default: null },
  actions: { type: Array, default: () => [] },
})

const groupLabels = {
  diet: '膳食建议',
  exercise: '运动建议',
  nutrition: '营养建议',
}

const groups = computed(() => props.advice?.groups ?? [])
const adviceId = useId()
const expandedItems = reactive(new Set())

function toggleAdvice(item) {
  if (expandedItems.has(item)) expandedItems.delete(item)
  else expandedItems.add(item)
}
</script>

<template>
  <section v-if="groups.length || actions.length" class="indicator-panel health-advice" aria-labelledby="healthAdviceTitle">
    <h2 id="healthAdviceTitle">健康建议</h2>

    <template v-if="groups.length">
      <section v-for="group in groups" :key="group.key" class="advice-group">
        <h3>{{ groupLabels[group.key] }}</h3>
        <ul class="advice-list">
          <li v-for="(item, index) in group.items" :key="index" class="advice-item">
            <div v-if="item.title && item.details.length" class="advice-disclosure">
              <button
                type="button"
                class="advice-summary"
                :aria-expanded="expandedItems.has(item)"
                :aria-controls="`${adviceId}-${group.key}-${index}`"
                @click="toggleAdvice(item)"
              >
                <span>{{ item.title }}</span>
                <i class="advice-chevron" aria-hidden="true"></i>
              </button>
              <Transition name="advice-expand">
                <div
                  v-show="expandedItems.has(item)"
                  :id="`${adviceId}-${group.key}-${index}`"
                  :aria-hidden="!expandedItems.has(item)"
                  class="advice-content"
                >
                  <div class="advice-content-inner">
                    <div class="advice-body">
                      <p v-for="(paragraph, paragraphIndex) in item.details" :key="paragraphIndex">{{ paragraph }}</p>
                    </div>
                  </div>
                </div>
              </Transition>
            </div>
            <div v-else class="advice-body">
              <strong v-if="item.title">{{ item.title }}</strong>
              <p v-for="(paragraph, paragraphIndex) in item.details" :key="paragraphIndex">{{ paragraph }}</p>
            </div>
          </li>
        </ul>
      </section>
      <p v-if="advice.provider" class="advice-provider">健康建议由{{ advice.provider }}提供</p>
    </template>

    <section v-else class="advice-group">
      <h3>行动建议</h3>
      <ul class="advice-list">
        <li v-for="(action, index) in actions" :key="index" class="advice-item advice-body">{{ action }}</li>
      </ul>
    </section>
  </section>
</template>

<style scoped>
.health-advice {
  --advice-accent: #2c6b76;
  --advice-surface: #f3f8fb;
  --advice-copy: #475c74;
  --advice-line: #dce7ef;
}

.health-advice h2 {
  margin: 0 0 18px;
  padding-inline-start: 11px;
  border-inline-start: 3px solid var(--advice-accent);
}

.advice-group + .advice-group {
  margin-top: 18px;
}

.advice-group h3 {
  margin: 0 0 8px;
  color: var(--advice-accent);
  font-size: 15px;
  line-height: 1.5;
}

.advice-list {
  display: grid;
  gap: 8px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.advice-item {
  min-width: 0;
  border: 1px solid var(--advice-line);
  border-radius: 12px;
  background: var(--advice-surface);
  overflow-wrap: anywhere;
}

.advice-summary {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  width: 100%;
  min-height: 48px;
  padding: 10px 14px;
  border: 0;
  border-radius: 11px;
  background: transparent;
  color: var(--ink);
  font: inherit;
  font-size: 15px;
  font-weight: 650;
  line-height: 1.5;
  text-align: start;
  cursor: pointer;
  -webkit-tap-highlight-color: transparent;
}

.advice-summary:focus-visible {
  outline: 2px solid var(--advice-accent);
  outline-offset: 2px;
}

.advice-chevron {
  width: 8px;
  height: 8px;
  margin-inline-end: 3px;
  flex: none;
  border-right: 2px solid var(--advice-accent);
  border-bottom: 2px solid var(--advice-accent);
  transform: translateY(-2px) rotate(45deg);
  transition: transform 160ms ease;
}

.advice-summary[aria-expanded="true"] .advice-chevron {
  transform: translateY(2px) rotate(225deg);
}

.advice-content {
  display: grid;
  grid-template-rows: 1fr;
}

.advice-content-inner {
  min-height: 0;
  overflow: hidden;
}

.advice-expand-enter-active,
.advice-expand-leave-active {
  transition: grid-template-rows 240ms ease, opacity 180ms ease;
}

.advice-expand-enter-from,
.advice-expand-leave-to {
  grid-template-rows: 0fr;
  opacity: 0;
}

.advice-body {
  padding: 11px 14px;
  color: var(--advice-copy);
  font-size: 15px;
  line-height: 1.75;
}

.advice-disclosure .advice-body {
  border-top: 1px solid var(--advice-line);
}

.advice-body strong { color: var(--ink); }
.advice-body p { margin: 0; }
.advice-body p + p { margin-top: 7px; }

.advice-provider {
  margin: 13px 0 0;
  color: var(--advice-copy);
  font-size: 13px;
  line-height: 1.5;
  overflow-wrap: anywhere;
}

@media (prefers-reduced-motion: reduce) {
  .advice-chevron,
  .advice-expand-enter-active,
  .advice-expand-leave-active { transition: none; }
}
</style>
