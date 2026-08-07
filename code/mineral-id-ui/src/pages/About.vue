<script setup lang="ts">
// ============================================================
// About — 项目介绍页面
// 展示系统概述 / 三大核心模块 / 技术架构 / 两条识别通道 / 数据来源 / 运行指南
// 使用 CrystalMotif 3D 晶体作为视觉装饰元素
// ============================================================
import { Database, Cpu, Workflow, BookOpen } from 'lucide-vue-next'
import AppLayout from '@/components/AppLayout.vue'
import CrystalMotif from '@/components/CrystalMotif.vue'
</script>

<template>
  <AppLayout>
    <div class="max-w-[1100px] mx-auto px-6 lg:px-10 py-12">
      <!-- 头部 -->
      <section class="grid grid-cols-12 gap-8 items-center mb-16">
        <div class="col-span-12 lg:col-span-8">
          <div class="flex items-center gap-2 mb-3">
            <span class="w-8 h-px bg-malachite/60" />
            <span class="text-[10px] tracking-wider-2 uppercase text-malachite">About this workbench</span>
          </div>
          <h1 class="font-display text-5xl text-parchment mb-4">关于本系统</h1>
          <p class="text-base text-parchment-dim leading-relaxed">
            Mineral-ID 是一个面向地质爱好者、学生与野外工作者的多模态矿物识别工作台。它把已有的规则匹配引擎与本地 LLM 解读统一在一个优雅的网页里，让矿物鉴定从查表式苦工变为可对话、可解释的探索过程。
          </p>
        </div>
        <div class="hidden lg:flex col-span-4 justify-end">
          <CrystalMotif :size="160" />
        </div>
      </section>

      <!-- 三大支柱 -->
      <section class="grid grid-cols-1 md:grid-cols-3 gap-5 mb-16">
        <div
          v-for="(p, i) in [
            { icon: Database, title: 'MongoDB 矿物库', desc: '9 种矿石标本数据，含硬度范围、条痕、光泽、晶系、晶习、颜色变种、共生矿物等十余项物理性质。', color: 'malachite' },
            { icon: Workflow, title: '规则匹配引擎', desc: '基于权重 + Jaccard 相似度的软匹配打分器，覆盖硬度范围、集合重叠、关键鉴定特征等多个维度。', color: 'chalcopyrite' },
            { icon: Cpu, title: '本地 LLM 解读', desc: '调用 Ollama qwen2.5:3b 模型，把自然语言描述转为结构化性质，再用通俗中文解读匹配结果。', color: 'amethyst' },
          ]"
          :key="i"
          class="mineral-card p-6"
        >
          <div
            class="w-10 h-10 flex items-center justify-center rounded-sm mb-4"
            :class="{
              'bg-malachite/15 text-malachite': p.color === 'malachite',
              'bg-chalcopyrite/15 text-chalcopyrite': p.color === 'chalcopyrite',
              'bg-amethyst/15 text-amethyst': p.color === 'amethyst',
            }"
          >
            <component :is="p.icon" class="w-5 h-5" />
          </div>
          <h3 class="font-display text-xl text-parchment mb-2">{{ p.title }}</h3>
          <p class="text-sm text-parchment-dim leading-relaxed">{{ p.desc }}</p>
        </div>
      </section>

      <!-- 技术栈 -->
      <section class="mb-16">
        <h2 class="font-display text-3xl text-parchment mb-6">技术架构</h2>
        <div class="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div class="mineral-card p-6">
            <h3 class="text-[10px] tracking-wider-2 uppercase text-chalcopyrite mb-3">前端 · Frontend</h3>
            <ul class="text-sm text-parchment-dim space-y-1.5 font-mono">
              <li>Vue 3 + Vite 5 + TypeScript</li>
              <li>Vue Router 4 · 单页应用</li>
              <li>TailwindCSS 3 + CSS 变量</li>
              <li>Cormorant Garamond / Manrope / JetBrains Mono</li>
              <li>自定义 SVG · 矿物晶体图标</li>
            </ul>
          </div>
          <div class="mineral-card p-6">
            <h3 class="text-[10px] tracking-wider-2 uppercase text-malachite mb-3">后端 · Backend</h3>
            <ul class="text-sm text-parchment-dim space-y-1.5 font-mono">
              <li>FastAPI + Uvicorn（异步网关）</li>
              <li>PyMongo + Motor（同步/异步双客户端）</li>
              <li>复用 engine.physical_filter 规则引擎</li>
              <li>复用 engine.nl_identify NL 管线</li>
              <li>Ollama qwen2.5:3b 本地推理</li>
            </ul>
          </div>
        </div>
      </section>

      <!-- 数据流 -->
      <section class="mb-16">
        <h2 class="font-display text-3xl text-parchment mb-6">两条识别通道</h2>
        <div class="space-y-4">
          <div class="mineral-card p-5 flex items-start gap-4">
            <span class="font-display text-3xl text-chalcopyrite shrink-0">A</span>
            <div>
              <h3 class="font-display text-lg text-parchment mb-1">物理性质通道</h3>
              <p class="text-sm text-parchment-dim leading-relaxed">
                用户在前端填写硬度、条痕、光泽等观测值 → POST /api/identify/physical → 后端构造 Observation 对象 → PhysicalFilter 从 MongoDB 拉取全部矿物 → 逐项打分 → 返回 Top-K 排名。
              </p>
            </div>
          </div>
          <div class="mineral-card p-5 flex items-start gap-4">
            <span class="font-display text-3xl text-amethyst shrink-0">B</span>
            <div>
              <h3 class="font-display text-lg text-parchment mb-1">自然语言通道</h3>
              <p class="text-sm text-parchment-dim leading-relaxed">
                用户输入中文描述 → POST /api/identify/nl → LLM 提取结构化性质 → 规则引擎匹配 → LLM 用通俗中文解读 Top-3 结果与区分建议 → 前端同时渲染排名、提取回显与解读文本。
              </p>
            </div>
          </div>
        </div>
      </section>

      <!-- 数据来源 -->
      <section class="mb-16">
        <h2 class="font-display text-3xl text-parchment mb-6">数据来源与致谢</h2>
        <div class="mineral-card p-6 flex items-start gap-4">
          <BookOpen class="w-5 h-5 text-chalcopyrite flex-shrink-0 mt-0.5" />
          <div>
            <p class="text-sm text-parchment-dim leading-relaxed mb-2">
              矿物数据集来自 <span class="text-parchment">梁湉（2022）中国矿业大学</span> 论文中的 9 种矿石标本，含石英、孔雀石、方解石、黄铁矿、磁铁矿、赤铁矿、黄铜矿、萤石、石榴子石。
            </p>
            <p class="text-xs font-mono text-parchment-faint">
              source · 梁湉(2022)中国矿业大学 · tags: ore, thesis_lty2022
            </p>
          </div>
        </div>
      </section>

      <!-- 运行指南 -->
      <section>
        <h2 class="font-display text-3xl text-parchment mb-6">如何运行</h2>
        <pre class="mineral-card p-5 font-mono text-xs text-parchment-dim overflow-x-auto leading-relaxed"><code># 1. 启动 MongoDB（本地 27017）

# 2. 导入种子数据
python -m db.seed_minerals

# 3. （NL 模式）启动 Ollama
ollama pull qwen2.5:3b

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
