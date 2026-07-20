<script setup lang="ts">import { ref, computed } from 'vue';
import AppLayout from '@/components/AppLayout.vue';
import CrystalMotif from '@/components/CrystalMotif.vue';
import HardnessSlider from '@/components/HardnessSlider.vue';
import TagSelector from '@/components/TagSelector.vue';
import { api } from '@/lib/api';
import type { IdentifyRequest, IdentifyResponse, Candidate } from '@/types/mineral';
import { Search, Sparkles, Loader2, AlertTriangle, FlaskConical, Camera, ImageIcon, ChevronDown, ChevronUp, Eye, X, RefreshCw } from 'lucide-vue-next';
type IdentifyMode = 'physical' | 'nl' | 'cascade';
const mode = ref<IdentifyMode>('cascade');
const topK = ref(10);
const loading = ref(false);
const error = ref<string | null>(null);
const candidates = ref<Candidate[]>([]);
const stages = ref<any[]>([]);
const excluded = ref<{
 name_zh: string;
 name_en: string;
 reason: string;
}[]>([]);
const nextAction = ref<{
 type: string;
 message: string;
} | null>(null);
const responseTime = ref(0);
const sessionId = ref('');
const showPipeline = ref(true);
const showExcluded = ref(false);
const hardness = ref<number | null>(null);
const streak = ref<string>('');
const luster = ref<string>('');
const crystalSystem = ref<string>('');
const specificGravity = ref<number | null>(null);
const colors = ref<string[]>([]);
const habits = ref<string[]>([]);
const transparencies = ref<string[]>([]);
const nlDescription = ref('');
const uploadedImage = ref<string | null>(null);
const uploadedImagePreview = ref<string | null>(null);
const streakOptions = ['white', 'gray', 'black', 'greenish', 'reddish', 'brown', 'colorless', 'yellow'];
const lusterOptions = ['vitreous', 'metallic', 'pearly', 'greasy', 'dull', 'resinous', 'adamantine', 'earthy', 'silky'];
const crystalSystemOptions = ['isometric', 'tetragonal', 'orthorhombic', 'hexagonal', 'trigonal', 'monoclinic', 'triclinic', 'amorphous'];
const colorOptions = ['white', 'colorless', 'gray', 'black', 'red', 'pink', 'brown', 'yellow', 'orange', 'green', 'blue', 'purple', 'violet'];
const habitOptions = ['prismatic', 'tabular', 'equant', 'acicular', 'fibrous', 'botryoidal', 'massive', 'granular', 'crystalline', 'earthy'];
const transparencyOptions = ['transparent', 'translucent', 'opaque'];
const nlExamples = [
 '暗绿色长柱状晶体，小刀能划动，条痕白色',
 '金黄色立方体，金属光泽，条痕绿黑色，硬度很高划不动玻璃',
 '透明六方柱状，紫色，玻璃光泽，硬度 7',
 '深灰色片状，一组极完全解理，指甲能划动',
 '肉红色厚板状，玻璃光泽，小刀划不动，两组解理正交'
];
const canIdentifyPhysical = computed(() => {
 return hardness.value !== null || streak.value || luster.value || crystalSystem.value ||
 specificGravity.value !== null || colors.value.length > 0 || habits.value.length > 0 ||
 transparencies.value.length > 0;
});
const canIdentifyNL = computed(() => {
 return nlDescription.value.trim().length > 0;
});
const canIdentifyCascade = computed(() => {
 return uploadedImage.value || canIdentifyPhysical.value;
});
function switchMode(m: IdentifyMode) {
 mode.value = m;
 reset();
}
function reset() {
 loading.value = false;
 error.value = null;
 candidates.value = [];
 stages.value = [];
 excluded.value = [];
 nextAction.value = null;
 responseTime.value = 0;
 sessionId.value = '';
}
function handleFileUpload(event: Event) {
 const target = event.target as HTMLInputElement;
 const file = target.files?.[0];
 if (!file)
 return;
 if (!file.type.startsWith('image/')) {
  error.value = '请上传图片文件（支持 jpg/png/webp 等）';
  return;
 }
 if (file.size > 5 * 1024 * 1024) {
  error.value = '图片大小不能超过 5MB';
  return;
 }
 const reader = new FileReader();
 reader.onload = (e) => {
  const result = e.target?.result as string;
  uploadedImagePreview.value = result;
  uploadedImage.value = result.split(',')[1];
 };
 reader.onerror = () => {
  error.value = '图片读取失败，请重试';
 };
 reader.readAsDataURL(file);
}
function removeImage() {
 uploadedImage.value = null;
 uploadedImagePreview.value = null;
}
function getStageName(stage: string): string {
 const names: Record<string, string> = {
 rule_filter: '规则引擎过滤',
 spectral_verify: '光谱验证',
 vision_rank: '视觉排序',
 constraint_check: '互斥约束校验',
 };
 return names[stage] || stage;
}
function getStageIcon(stage: string) {
 const icons: Record<string, string> = {
 rule_filter: 'FlaskConical',
 spectral_verify: 'Sparkles',
 vision_rank: 'Camera',
 constraint_check: 'Eye',
 };
 return icons[stage] || 'Search';
}
async function handleIdentifyCascade() {
 reset();
 loading.value = true;
 try {
 const properties: IdentifyRequest['properties'] = {};
 if (hardness.value !== null) {
 properties.hardness = { value: hardness.value, confidence: 'measured' };
 }
 if (streak.value) {
 properties.streak = { value: streak.value, confidence: 'observed' };
 }
 if (luster.value) {
 properties.luster = { value: luster.value, confidence: 'observed' };
 }
 if (crystalSystem.value) {
 properties.crystal_system = { value: crystalSystem.value, confidence: 'observed' };
 }
 if (specificGravity.value !== null) {
 properties.specific_gravity = { value: specificGravity.value, confidence: 'estimated' };
 }
 if (colors.value.length > 0) {
 properties.color = { value: colors.value, confidence: 'observed' };
 }
 if (habits.value.length > 0) {
 properties.crystal_habit = { value: habits.value, confidence: 'observed' };
 }
 if (transparencies.value.length > 0) {
 properties.transparency = { value: transparencies.value, confidence: 'observed' };
 }
 const req: IdentifyRequest = {
 image: uploadedImage.value || undefined,
 properties,
 mode: 'guided',
 top_k: topK.value,
 };
 const res: IdentifyResponse = await api.identifyV1(req);
 sessionId.value = res.session_id;
 candidates.value = res.candidates;
 stages.value = res.stages;
 excluded.value = res.excluded;
 nextAction.value = res.next_action || null;
 responseTime.value = res.response_time_ms;
 }
 catch (e) {
 error.value = e instanceof Error ? e.message : '识别失败';
 }
 finally {
 loading.value = false;
 }
}
async function handleIdentifyPhysical() {
 reset();
 loading.value = true;
 try {
 const res = await api.identifyPhysical({
 hardness: hardness.value,
 streak: streak.value || null,
 luster: luster.value || null,
 crystal_system: crystalSystem.value || null,
 specific_gravity: specificGravity.value,
 color: colors.value.length > 0 ? colors.value : null,
 crystal_habit: habits.value.length > 0 ? habits.value : null,
 transparency: transparencies.value.length > 0 ? transparencies.value : null,
 top_k: topK.value,
 });
 candidates.value = res.results.map((r, i) => ({
 rank: i + 1,
 name_zh: r.name_zh,
 name_en: r.name_en,
 formula: '',
 mineral_class: '',
 confidence: r.score,
 pipeline: { details: r.details },
 }));
 }
 catch (e) {
 error.value = e instanceof Error ? e.message : '识别失败';
 }
 finally {
 loading.value = false;
 }
}
async function handleIdentifyNL() {
 reset();
 loading.value = true;
 try {
 const res = await api.identifyNL({
 description: nlDescription.value.trim(),
 top_k: topK.value,
 });
 candidates.value = res.results.map((r, i) => ({
 rank: i + 1,
 name_zh: r.name_zh,
 name_en: r.name_en,
 formula: '',
 mineral_class: '',
 confidence: r.score,
 pipeline: {},
 }));
 nextAction.value = { type: 'interpretation', message: res.interpretation };
 }
 catch (e) {
 error.value = e instanceof Error ? e.message : '识别失败';
 }
 finally {
 loading.value = false;
 }
}
function useExample(text: string) {
 nlDescription.value = text;
}
function gapToNext(index: number): number | null {
 if (index >= candidates.value.length - 1)
 return null;
 return candidates.value[index].confidence - candidates.value[index + 1].confidence;
}
</script>

<template>
  <AppLayout>
    <div class="workbench-page">
      <div class="max-w-[1440px] mx-auto px-6 lg:px-10 py-10 lg:py-14">
        <div class="flex flex-col lg:flex-row items-start lg:items-center justify-between gap-6 mb-10">
          <div class="flex items-center gap-6">
            <div class="hidden md:block">
              <CrystalMotif :size="120" />
            </div>
            <div>
              <h1 class="font-display text-4xl lg:text-5xl text-parchment mb-2">
                矿物识别工作台
              </h1>
              <p class="text-sm tracking-wider-2 uppercase text-parchment-dim font-mono">
                Mineral Identification Workbench
              </p>
              <p class="text-sm text-parchment-dim mt-2 max-w-xl">
                级联管道识别：规则引擎做减法 → 视觉排序做精排 → 互斥约束做校验。支持照片+物理性质联合识别。
              </p>
            </div>
          </div>

          <div class="flex items-center gap-1 p-1 bg-parchment/3 border border-parchment/10 rounded-sm">
            <button
              @click="switchMode('cascade')"
              class="flex items-center gap-2 px-4 py-2 text-xs font-mono tracking-wider-2 uppercase transition-all rounded-sm"
              :class="mode === 'cascade'
                ? 'bg-malachite/20 text-parchment border border-malachite/40'
                : 'text-parchment-dim hover:text-parchment border border-transparent'"
            >
              <Camera class="w-4 h-4" />
              级联识别
            </button>
            <button
              @click="switchMode('physical')"
              class="flex items-center gap-2 px-4 py-2 text-xs font-mono tracking-wider-2 uppercase transition-all rounded-sm"
              :class="mode === 'physical'
                ? 'bg-chalcopyrite/20 text-parchment border border-chalcopyrite/40'
                : 'text-parchment-dim hover:text-parchment border border-transparent'"
            >
              <FlaskConical class="w-4 h-4" />
              物理性质
            </button>
            <button
              @click="switchMode('nl')"
              class="flex items-center gap-2 px-4 py-2 text-xs font-mono tracking-wider-2 uppercase transition-all rounded-sm"
              :class="mode === 'nl'
                ? 'bg-chalcopyrite/20 text-parchment border border-chalcopyrite/40'
                : 'text-parchment-dim hover:text-parchment border border-transparent'"
            >
              <Sparkles class="w-4 h-4" />
              自然语言
            </button>
          </div>
        </div>

        <div class="grid grid-cols-1 lg:grid-cols-5 gap-8">
          <div class="lg:col-span-2">
            <div class="mineral-card p-6 lg:p-7">
              <div class="flex items-center justify-between mb-6">
                <h2 class="font-display text-xl text-parchment">
                  {{ mode === 'cascade' ? '级联识别参数' : mode === 'physical' ? '物理性质参数' : '自然语言描述' }}
                </h2>
                <div class="flex items-center gap-3">
                  <label class="field-label mb-0">Top-K</label>
                  <input
                    v-model.number="topK"
                    type="number"
                    min="1"
                    max="50"
                    class="field-input w-20 text-center font-mono"
                  />
                </div>
              </div>

              <template v-if="mode === 'cascade'">
                <div class="space-y-6">
                  <div>
                    <label class="field-label">照片上传 · Photo Upload</label>
                    <div
                      v-if="!uploadedImage"
                      class="mt-2 border-2 border-dashed border-parchment/20 rounded-sm p-8 text-center cursor-pointer hover:border-malachite/40 hover:bg-malachite/5 transition-all"
                      @click="($refs.fileInput as HTMLInputElement)?.click()"
                    >
                      <Camera class="w-10 h-10 text-parchment-faint mx-auto mb-3" />
                      <p class="text-sm text-parchment-dim">点击或拖拽上传矿物照片</p>
                      <p class="text-xs text-parchment-faint mt-1">支持 JPG、PNG 格式</p>
                      <input
                        ref="fileInput"
                        type="file"
                        accept="image/*"
                        class="hidden"
                        @change="handleFileUpload"
                      />
                    </div>
                    <div v-else class="mt-2 relative rounded-sm overflow-hidden border border-parchment/20">
                      <img :src="uploadedImagePreview" class="w-full h-48 object-contain bg-parchment/5" />
                      <button
                        @click="removeImage"
                        class="absolute top-2 right-2 p-1.5 bg-black/50 hover:bg-black/70 text-parchment rounded-full transition-all"
                      >
                        <X class="w-4 h-4" />
                      </button>
                    </div>
                  </div>

                  <div class="border-t border-parchment/8 pt-6">
                    <h3 class="font-display text-sm text-parchment mb-4 flex items-center gap-2">
                      <FlaskConical class="w-4 h-4 text-chalcopyrite" />
                      物理性质（可选）
                    </h3>

                    <div>
                      <label class="field-label">莫氏硬度 · Mohs Hardness</label>
                      <HardnessSlider v-model="hardness" />
                    </div>

                    <div class="grid grid-cols-1 sm:grid-cols-2 gap-4 mt-4">
                      <div>
                        <label class="field-label">条痕 · Streak</label>
                        <select v-model="streak" class="field-select">
                          <option value="">未选择</option>
                          <option v-for="opt in streakOptions" :key="opt" :value="opt">{{ opt }}</option>
                        </select>
                      </div>
                      <div>
                        <label class="field-label">光泽 · Luster</label>
                        <select v-model="luster" class="field-select">
                          <option value="">未选择</option>
                          <option v-for="opt in lusterOptions" :key="opt" :value="opt">{{ opt }}</option>
                        </select>
                      </div>
                    </div>

                    <div class="grid grid-cols-1 sm:grid-cols-2 gap-4 mt-4">
                      <div>
                        <label class="field-label">晶系 · Crystal System</label>
                        <select v-model="crystalSystem" class="field-select">
                          <option value="">未选择</option>
                          <option v-for="opt in crystalSystemOptions" :key="opt" :value="opt">{{ opt }}</option>
                        </select>
                      </div>
                      <div>
                        <label class="field-label">比重 · Specific Gravity</label>
                        <input
                          v-model.number="specificGravity"
                          type="number"
                          step="0.1"
                          placeholder="例如：2.65"
                          class="field-input"
                        />
                      </div>
                    </div>

                    <div class="mt-4">
                      <label class="field-label">颜色 · Color</label>
                      <TagSelector v-model="colors" :options="colorOptions" />
                    </div>

                    <div class="mt-4">
                      <label class="field-label">晶习 · Crystal Habit</label>
                      <TagSelector v-model="habits" :options="habitOptions" />
                    </div>
                  </div>

                  <div class="pt-4 border-t border-parchment/8">
                    <button
                      @click="handleIdentifyCascade"
                      :disabled="!canIdentifyCascade || loading"
                      class="btn-mineral btn-mineral--primary w-full"
                    >
                      <Search v-if="!loading" class="w-4 h-4" />
                      <Loader2 v-else class="w-4 h-4 animate-spin" />
                      {{ loading ? '识别中...' : '级联识别' }}
                    </button>
                  </div>
                </div>
              </template>

              <template v-else-if="mode === 'physical'">
                <div class="space-y-6">
                  <div>
                    <label class="field-label">莫氏硬度 · Mohs Hardness</label>
                    <HardnessSlider v-model="hardness" />
                  </div>

                  <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <div>
                      <label class="field-label">条痕 · Streak</label>
                      <select v-model="streak" class="field-select">
                        <option value="">未选择</option>
                        <option v-for="opt in streakOptions" :key="opt" :value="opt">{{ opt }}</option>
                      </select>
                    </div>
                    <div>
                      <label class="field-label">光泽 · Luster</label>
                      <select v-model="luster" class="field-select">
                        <option value="">未选择</option>
                        <option v-for="opt in lusterOptions" :key="opt" :value="opt">{{ opt }}</option>
                      </select>
                    </div>
                  </div>

                  <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <div>
                      <label class="field-label">晶系 · Crystal System</label>
                      <select v-model="crystalSystem" class="field-select">
                        <option value="">未选择</option>
                        <option v-for="opt in crystalSystemOptions" :key="opt" :value="opt">{{ opt }}</option>
                      </select>
                    </div>
                    <div>
                      <label class="field-label">比重 · Specific Gravity</label>
                      <input
                        v-model.number="specificGravity"
                        type="number"
                        step="0.1"
                        placeholder="例如：2.65"
                        class="field-input"
                      />
                    </div>
                  </div>

                  <div>
                    <label class="field-label">颜色 · Color</label>
                    <TagSelector v-model="colors" :options="colorOptions" />
                  </div>

                  <div>
                    <label class="field-label">晶习 · Crystal Habit</label>
                    <TagSelector v-model="habits" :options="habitOptions" />
                  </div>

                  <div>
                    <label class="field-label">透明度 · Transparency</label>
                    <TagSelector v-model="transparencies" :options="transparencyOptions" />
                  </div>

                  <div class="pt-4 border-t border-parchment/8">
                    <button
                      @click="handleIdentifyPhysical"
                      :disabled="!canIdentifyPhysical || loading"
                      class="btn-mineral btn-mineral--primary w-full"
                    >
                      <Search v-if="!loading" class="w-4 h-4" />
                      <Loader2 v-else class="w-4 h-4 animate-spin" />
                      {{ loading ? '识别中...' : '开始识别' }}
                    </button>
                  </div>
                </div>
              </template>

              <template v-else>
                <div class="space-y-5">
                  <div>
                    <label class="field-label">矿物描述 · Description</label>
                    <textarea
                      v-model="nlDescription"
                      placeholder="请用自然语言描述矿物的外观、性质、产状等特征。&#10;&#10;例如：暗绿色长柱状晶体，小刀能划动，条痕白色，玻璃光泽"
                      class="field-textarea min-h-[200px]"
                    />
                  </div>

                  <div>
                    <label class="field-label">示例描述 · Examples</label>
                    <div class="space-y-2">
                      <button
                        v-for="(example, i) in nlExamples"
                        :key="i"
                        @click="useExample(example)"
                        class="w-full text-left p-3 text-sm text-parchment-dim bg-parchment/2 border border-parchment/10 rounded-sm hover:border-chalcopyrite/30 hover:text-parchment hover:bg-chalcopyrite/5 transition-all"
                      >
                        <span class="font-mono text-[10px] text-chalcopyrite mr-2">{{ String(i + 1).padStart(2, '0') }}</span>
                        {{ example }}
                      </button>
                    </div>
                  </div>

                  <div class="pt-4 border-t border-parchment/8">
                    <button
                      @click="handleIdentifyNL"
                      :disabled="!canIdentifyNL || loading"
                      class="btn-mineral btn-mineral--primary w-full"
                    >
                      <Search v-if="!loading" class="w-4 h-4" />
                      <Loader2 v-else class="w-4 h-4 animate-spin" />
                      {{ loading ? '识别中...' : '开始识别' }}
                    </button>
                  </div>
                </div>
              </template>
            </div>
          </div>

          <div class="lg:col-span-3">
            <div class="flex items-center justify-between mb-6">
              <h2 class="font-display text-xl text-parchment">
                识别结果
              </h2>
              <div v-if="candidates.length > 0" class="flex items-center gap-4">
                <span class="text-xs font-mono text-parchment-dim">共 {{ candidates.length }} 个匹配</span>
                <span v-if="responseTime" class="text-xs font-mono text-chalcopyrite">耗时 {{ responseTime.toFixed(0) }}ms</span>
              </div>
            </div>

            <div v-if="loading" class="flex flex-col items-center justify-center py-20">
              <Loader2 class="w-10 h-10 text-chalcopyrite animate-spin mb-4" />
              <p class="text-parchment-dim text-sm">正在级联分析...</p>
              <p class="text-parchment-faint text-xs mt-1">规则引擎 → 视觉排序 → 互斥约束</p>
            </div>

            <div v-else-if="error" class="mineral-card p-6">
              <div class="flex items-start gap-4">
                <AlertTriangle class="w-6 h-6 text-hematite flex-shrink-0 mt-0.5" />
                <div>
                  <h3 class="font-display text-lg text-parchment mb-1">识别失败</h3>
                  <p class="text-sm text-parchment-dim">{{ error }}</p>
                </div>
              </div>
            </div>

            <template v-else-if="candidates.length > 0">
              <div v-if="mode === 'cascade' && stages.length > 0 && showPipeline" class="mineral-card p-5 mb-6">
                <div class="flex items-center justify-between mb-4">
                  <h3 class="font-display text-sm text-parchment flex items-center gap-2">
                    <RefreshCw class="w-4 h-4 text-chalcopyrite" />
                    级联管道推理过程
                  </h3>
                  <button @click="showPipeline = !showPipeline" class="text-parchment-dim hover:text-parchment">
                    <ChevronUp class="w-4 h-4" />
                  </button>
                </div>

                <div class="flex flex-col gap-4">
                  <div
                    v-for="(stage, index) in stages"
                    :key="stage.stage"
                    class="flex items-center gap-4 p-3 bg-parchment/5 rounded-sm"
                  >
                    <div class="flex-shrink-0 w-8 h-8 flex items-center justify-center rounded-full bg-parchment/10 text-parchment-dim font-mono text-xs">
                      {{ index + 1 }}
                    </div>
                    <div class="flex-1">
                      <div class="flex items-center gap-2 mb-1">
                        <span class="text-sm font-display text-parchment">{{ getStageName(stage.stage) }}</span>
                        <span class="text-xs font-mono text-parchment-faint">
                          {{ stage.input_count }} → {{ stage.output_count }}
                        </span>
                      </div>
                      <div class="text-xs text-parchment-dim">
                        排除 {{ stage.excluded_count }} 种 · {{ stage.elapsed_ms.toFixed(0) }}ms
                        <span v-if="stage.details.used_properties" class="ml-2">
                          性质: {{ (stage.details.used_properties as string[]).join(', ') }}
                        </span>
                        <span v-if="stage.details.model" class="ml-2">
                          模型: {{ stage.details.model }}
                        </span>
                      </div>
                      <div v-if="stage.details.error" class="mt-1 text-xs text-hematite/80">
                        ⚠ {{ stage.details.error }}
                      </div>
                    </div>
                    <div class="flex-shrink-0 w-2 h-2 rounded-full" :class="{
                      'bg-malachite': stage.excluded_count > 0 || stage.output_count < stage.input_count,
                      'bg-chalcopyrite': stage.excluded_count === 0 && stage.output_count === stage.input_count,
                    }" />
                  </div>
                </div>
              </div>

              <div class="space-y-3">
                <div
                  v-for="(candidate, index) in candidates"
                  :key="candidate.name_en"
                  class="mineral-card p-5 transition-all hover:border-chalcopyrite/20"
                  :class="{ 'border-malachite/40': index === 0 }"
                >
                  <div class="flex items-start gap-4">
                    <div class="flex-shrink-0 w-10 h-10 flex items-center justify-center rounded-sm font-mono text-lg" :class="{
                      'bg-malachite/20 text-malachite': index === 0,
                      'bg-parchment/10 text-parchment-dim': index > 0,
                    }">
                      {{ candidate.rank }}
                    </div>
                    <div class="flex-1">
                      <div class="flex items-center gap-3 mb-2">
                        <h3 class="font-display text-lg text-parchment">{{ candidate.name_zh }}</h3>
                        <span class="text-xs font-mono text-parchment-dim">{{ candidate.name_en }}</span>
                        <span class="text-xs font-mono text-parchment-faint">{{ candidate.formula }}</span>
                      </div>
                      <div class="flex items-center gap-4 text-xs">
                        <span class="text-parchment-dim">{{ candidate.mineral_class }}</span>
                        <span class="text-chalcopyrite">置信度: {{ (candidate.confidence * 100).toFixed(1) }}%</span>
                      </div>
                      <div v-if="candidate.pipeline && Object.keys(candidate.pipeline).length > 0" class="mt-3 pt-3 border-t border-parchment/8">
                        <div class="text-xs text-parchment-faint">
                          管道: {{ Object.keys(candidate.pipeline).map(k => getStageName(k)).join(' → ') }}
                        </div>
                      </div>
                    </div>
                    <div class="flex-shrink-0">
                      <div class="w-24 h-2 bg-parchment/10 rounded-full overflow-hidden">
                        <div
                          class="h-full rounded-full transition-all"
                          :class="{
                            'bg-malachite': index === 0,
                            'bg-chalcopyrite': index > 0,
                          }"
                          :style="{ width: `${candidate.confidence * 100}%` }"
                        />
                      </div>
                    </div>
                  </div>
                </div>
              </div>

              <div v-if="excluded.length > 0" class="mt-6">
                <button
                  @click="showExcluded = !showExcluded"
                  class="flex items-center gap-2 text-sm text-parchment-dim hover:text-parchment mb-4"
                >
                  <component :is="showExcluded ? ChevronUp : ChevronDown" class="w-4 h-4" />
                  已排除 {{ excluded.length }} 种矿物
                </button>
                <div v-if="showExcluded" class="mineral-card p-4">
                  <div class="space-y-2">
                    <div
                      v-for="item in excluded"
                      :key="item.name_en"
                      class="flex items-center justify-between text-sm"
                    >
                      <span class="text-parchment-dim">{{ item.name_zh }} ({{ item.name_en }})</span>
                      <span class="text-hematite text-xs">{{ item.reason }}</span>
                    </div>
                  </div>
                </div>
              </div>

              <div v-if="nextAction" class="mt-6 mineral-card p-5">
                <h3 class="font-display text-sm text-parchment mb-2 flex items-center gap-2">
                  <Sparkles class="w-4 h-4 text-chalcopyrite" />
                  {{ nextAction.type === 'suggest_test' ? '下一步建议' : 'AI 解读' }}
                </h3>
                <p class="text-sm text-parchment-dim">{{ nextAction.message }}</p>
              </div>
            </template>

            <div v-else class="flex flex-col items-center justify-center py-20 text-center">
              <div class="w-16 h-16 mb-4 flex items-center justify-center border border-parchment/12 rounded-full">
                <Search class="w-7 h-7 text-parchment-faint" />
              </div>
              <p class="text-parchment-dim text-sm mb-1">
                {{ mode === 'cascade' ? '上传照片或填写物理性质后开始识别' : mode === 'physical' ? '填写物理性质参数后开始识别' : '输入矿物描述后开始识别' }}
              </p>
              <p class="text-parchment-faint text-xs">
                级联管道：规则引擎做减法 → 视觉排序做精排 → 互斥约束做校验
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  </AppLayout>
</template>

<style scoped>
.workbench-page {
  min-height: calc(100vh - 200px);
}
</style>