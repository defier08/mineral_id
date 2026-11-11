<script setup lang="ts">
/** About — 系统概述、技术架构、问答流程、数据来源与运行指南 */
import { Database, Cpu, Workflow, BookOpen } from 'lucide-vue-next'
import AppLayout from '@/components/AppLayout.vue'
import CrystalMotif from '@/components/CrystalMotif.vue'

/** 概览页的三根支柱卡片；icon 是组件引用，color 对应全局强调色。 */
const pillars = [
  { icon: Database, title: 'MongoDB 矿物库', desc: '本地矿物库含硬度范围、条痕、光泽、晶系、晶习、颜色变种等十余项物理性质，是每次回答的唯一数据依据。', color: 'malachite' },
  { icon: Workflow, title: '本地规则问答', desc: '词表与正则从一句话里抽出性质，加权打分器给出候选与命中依据。全程不调用大模型，百毫秒级返回。', color: 'chalcopyrite' },
  { icon: Cpu, title: '按需 LLM 解读', desc: '需要更口语的解释时再点一下，本地 Ollama 以短提示词流式补充；默认路径完全不等模型。', color: 'amethyst' },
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
            Mineral-ID 是一个面向地质爱好者、学生与野外工作者的矿物问答系统。一个对话框、零参数设置：
            描述你看到的矿物即可得到候选与命中依据，需要解释时再让本地模型补充。所有推理都在本机完成，
            图片识别与光谱分析留了标准接口，等待接入自训练模型。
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
              <li>单对话框 ChatPanel + 结构化回答卡 AnswerCard</li>
              <li>图片导入占位（选择 / 粘贴 / 预览）</li>
              <li>TailwindCSS 3 + CSS 变量</li>
              <li>useChat · 一个 composable 管全部状态</li>
            </ul>
          </div>
          <div class="mineral-card p-6">
            <h3 class="text-[10px] tracking-wider-2 uppercase text-malachite mb-3">后端 · Backend</h3>
            <ul class="text-sm text-parchment-dim space-y-1.5 font-mono">
              <li>FastAPI + Uvicorn</li>
              <li>PyMongo · MongoDB 矿物库</li>
              <li>engine.property_extractor 本地抽取</li>
              <li>engine.physical_filter 加权规则打分</li>
              <li>engine.llm_client · Ollama 流式解读</li>
              <li>engine.image_recognition 模型接入点</li>
            </ul>
          </div>
        </div>
      </section>

      <section class="mb-14">
        <h2 class="font-display text-3xl text-parchment mb-6">问答流程</h2>
        <p class="text-sm text-parchment-dim mb-5">
          两条路径刻意分开：默认不等模型，只有用户主动要求时才调用本地 LLM。
        </p>
        <div class="space-y-4">
          <div class="mineral-card p-5 flex items-start gap-4">
            <span class="font-display text-3xl text-chalcopyrite shrink-0">A</span>
            <div>
              <h3 class="font-display text-lg text-parchment mb-1">快速问答 · POST /api/ask</h3>
              <p class="text-sm text-parchment-dim leading-relaxed">
                一句话提问 → 本地词表抽取硬度、条痕、光泽等性质 → 构造 Observation → PhysicalFilter 逐项打分 →
                返回候选、命中依据与一句话结论。抽不到可打分性质时改走名称检索，返回相关资料做对比。
              </p>
            </div>
          </div>
          <div class="mineral-card p-5 flex items-start gap-4">
            <span class="font-display text-3xl text-amethyst shrink-0">B</span>
            <div>
              <h3 class="font-display text-lg text-parchment mb-1">按需解读 · POST /api/explain</h3>
              <p class="text-sm text-parchment-dim leading-relaxed">
                用户点击「让模型详细说说」才触发。把候选与检索资料压成几行上下文，用短提示词调用
                Ollama qwen2.5:3b 流式生成白话解释；模型常驻、生成长度受限，避免长时间等待。
              </p>
            </div>
          </div>
          <div class="mineral-card p-5 flex items-start gap-4">
            <span class="font-display text-3xl text-malachite shrink-0">C</span>
            <div>
              <h3 class="font-display text-lg text-parchment mb-1">扩展点 · 图片与光谱</h3>
              <p class="text-sm text-parchment-dim leading-relaxed">
                图片可导入、预览并随请求发送，<span class="font-mono">ImageRecognizer.predict()</span>
                是自训练模型的接入契约；模型未接入时明确提示，不伪造识别结果。
                光谱数据只定义了类型契约，后端接收但不解析、不参与匹配。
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
        <pre class="mineral-card p-5 font-mono text-xs text-parchment-dim overflow-x-auto leading-relaxed"><code># 1. 启动 MongoDB（本地 27017），导入 mineral_id 三个集合

# 2. 配置图鉴图片根目录（数据库用相对路径时需要）
#    复制 code/.env.example 为 code/.env.local，填写：
#    MINERAL_DELIVERY_ROOT=&lt;数据交付包目录&gt;

# 3. 安装依赖
python -m venv .venv
.venv\Scripts\pip install -e .

# 4. 启动 Ollama（只有按需解读需要；快速问答可跳过）
ollama pull qwen2.5:3b
ollama serve

# 5. 一键启动前后端（也可双击 code/start.bat）
uvicorn api.main:app --reload --port 8000
cd mineral-id-ui &amp;&amp; npm run dev    # http://localhost:5173

# 跨机迁移与验收步骤见 code/MIGRATION.md</code></pre>
      </section>
    </div>
  </AppLayout>
</template>
