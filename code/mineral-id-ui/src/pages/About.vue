<script setup lang="ts">
/** About — 系统概述、技术架构、统一识别流程、数据来源与运行指南 */
import { Database, Cpu, Workflow, BookOpen } from 'lucide-vue-next'
import AppLayout from '@/components/AppLayout.vue'
import CrystalMotif from '@/components/CrystalMotif.vue'

/** 概览页的三根支柱卡片；icon 是组件引用，color 对应全局强调色。 */
const pillars = [
  { icon: Database, title: 'MongoDB 矿物库', desc: '9 种矿石标本数据，含硬度范围、条痕、光泽、晶系、晶习、颜色变种、共生矿物等十余项物理性质。', color: 'malachite' },
  { icon: Workflow, title: '规则匹配引擎', desc: '基于权重与集合重叠的软匹配打分器，覆盖硬度、条痕、光泽、晶系、颜色、晶习与关键鉴定特征。', color: 'chalcopyrite' },
  { icon: Cpu, title: '本地 LLM 解读', desc: '调用 Ollama qwen2.5:3b，把自然语言描述提取为结构化性质，再用通俗中文解读匹配结果。', color: 'amethyst' },
]
</script>

<template>
  <AppLayout>
    <div class="max-w-[1100px] mx-auto px-4 sm:px-6 lg:px-10 py-10 lg:py-12">
      <section class="grid grid-cols-12 gap-8 items-center mb-14">
        <div class="col-span-12 lg:col-span-8">
          <div class="flex items-center gap-2 mb-3">
            <span class="w-8 h-px bg-malachite/60" />
            <span class="text-[10px] tracking-wider-2 uppercase text-malachite">About this workbench</span>
          </div>
          <h1 class="font-display text-4xl lg:text-5xl text-parchment mb-4">关于本系统</h1>
          <p class="text-base text-parchment-dim leading-relaxed">
            Mineral-ID 是一个面向地质爱好者、学生与野外工作者的矿物识别工作台。它以物理性质规则匹配为核心，配合可选的本地大模型做性质提取与结果解读，让矿物鉴定从查表式苦工变为可对话、可解释的探索过程。所有推理都在本机完成，不依赖云端视觉模型。
          </p>
        </div>
        <div class="hidden lg:flex col-span-4 justify-end"><CrystalMotif :size="160" /></div>
      </section>

      <section class="grid grid-cols-1 md:grid-cols-3 gap-5 mb-14">
        <div v-for="pillar in pillars" :key="pillar.title" class="mineral-card p-6">
          <div
            class="w-10 h-10 flex items-center justify-center rounded-sm mb-4"
            :class="{
              'bg-malachite/15 text-malachite': pillar.color === 'malachite',
              'bg-chalcopyrite/15 text-chalcopyrite': pillar.color === 'chalcopyrite',
              'bg-amethyst/15 text-amethyst': pillar.color === 'amethyst',
            }"
          >
            <component :is="pillar.icon" class="w-5 h-5" />
          </div>
          <h3 class="font-display text-xl text-parchment mb-2">{{ pillar.title }}</h3>
          <p class="text-sm text-parchment-dim leading-relaxed">{{ pillar.desc }}</p>
        </div>
      </section>

      <section class="mb-14">
        <h2 class="font-display text-3xl text-parchment mb-6">技术架构</h2>
        <div class="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div class="mineral-card p-6">
            <h3 class="text-[10px] tracking-wider-2 uppercase text-chalcopyrite mb-3">前端 · Frontend</h3>
            <ul class="text-sm text-parchment-dim space-y-1.5 font-mono">
              <li>Vue 3 + Vite + TypeScript</li>
              <li>Vue Router 4 · 单页应用</li>
              <li>TailwindCSS 3 + CSS 变量</li>
              <li>Cormorant Garamond / Manrope / JetBrains Mono</li>
              <li>组件 + Composable 分层</li>
            </ul>
          </div>
          <div class="mineral-card p-6">
            <h3 class="text-[10px] tracking-wider-2 uppercase text-malachite mb-3">后端 · Backend</h3>
            <ul class="text-sm text-parchment-dim space-y-1.5 font-mono">
              <li>FastAPI + Uvicorn</li>
              <li>PyMongo · MongoDB 矿物库</li>
              <li>engine.physical_filter 规则引擎</li>
              <li>engine.identification 识别编排</li>
              <li>engine.llm_client · Ollama qwen2.5:3b</li>
            </ul>
          </div>
        </div>
      </section>

      <section class="mb-14">
        <h2 class="font-display text-3xl text-parchment mb-6">识别流程</h2>
        <p class="text-sm text-parchment-dim mb-5">
          只有一个接口 <span class="font-mono text-chalcopyrite">POST /api/identify</span>。是否调用大模型，只取决于有没有填写自然语言描述。
        </p>
        <div class="space-y-4">
          <div class="mineral-card p-5 flex items-start gap-4">
            <span class="font-display text-3xl text-chalcopyrite shrink-0">A</span>
            <div>
              <h3 class="font-display text-lg text-parchment mb-1">只填物理性质 · 纯规则</h3>
              <p class="text-sm text-parchment-dim leading-relaxed">
                填写硬度、条痕、光泽等观测值 → 后端构造 Observation → PhysicalFilter 逐项打分 → 返回 Top-K 排名。全程不调用大模型，离线也能跑。
              </p>
            </div>
          </div>
          <div class="mineral-card p-5 flex items-start gap-4">
            <span class="font-display text-3xl text-amethyst shrink-0">B</span>
            <div>
              <h3 class="font-display text-lg text-parchment mb-1">填写描述 · 规则 + LLM</h3>
              <p class="text-sm text-parchment-dim leading-relaxed">
                LLM 先把中文描述提取为结构化性质 → 与表单里显式填写的值合并（显式优先）→ 规则引擎打分 → LLM 用通俗中文解读 Top-3 与区分建议。
              </p>
            </div>
          </div>
        </div>
      </section>

      <section class="mb-14">
        <h2 class="font-display text-3xl text-parchment mb-6">数据来源与致谢</h2>
        <div class="mineral-card p-6 flex items-start gap-4">
          <BookOpen class="w-5 h-5 text-chalcopyrite flex-shrink-0 mt-0.5" />
          <div>
            <p class="text-sm text-parchment-dim leading-relaxed mb-2">
              矿物数据集来自 <span class="text-parchment">梁湉（2022）中国矿业大学</span> 论文中的 9 种矿石标本，含石英、孔雀石、方解石、黄铁矿、磁铁矿、赤铁矿、黄铜矿、萤石、石榴子石。
            </p>
            <p class="text-xs font-mono text-parchment-faint">source · 梁湉(2022)中国矿业大学 · tags: ore, thesis_lty2022</p>
          </div>
        </div>
      </section>

      <section>
        <h2 class="font-display text-3xl text-parchment mb-6">如何运行</h2>
        <pre class="mineral-card p-5 font-mono text-xs text-parchment-dim overflow-x-auto leading-relaxed"><code># 1. 启动 MongoDB（本地 27017）

# 2. 准备矿物库数据（mineral_id.minerals 集合）
#    种子导入脚本未随本仓库提供，请从既有数据库或数据集导入

# 3. 启动 Ollama（自然语言识别与对话需要；纯规则识别可跳过）
ollama pull qwen2.5:3b
ollama serve

# 4. 启动 FastAPI 后端
uvicorn api.main:app --reload --port 8000

# 5. 启动前端
cd mineral-id-ui
npm install
npm run dev    # http://localhost:5173</code></pre>
      </section>
    </div>
  </AppLayout>
</template>
