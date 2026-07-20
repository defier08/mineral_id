"""种子数据 — W7 造岩矿物 9 种导入 MongoDB

覆盖 T1 造岩矿物（石英、长石类、云母类、辉石类、角闪石、橄榄石），
用于规则引擎物理性质匹配通道。

用法:
    python -m db.seed_rock_forming          # 导入（已存在的更新）
    python -m db.seed_rock_forming --reset  # 清空重新导入

数据来源:
    - Deer, Howie & Zussman (2013) An Introduction to the Rock-Forming Minerals, 3rd ed.
    - Klein & Philpotts (2017) Earth Materials, 2nd ed.
    - Mindat.org (补充产状和颜色变种)
"""

import sys
from db.connection import get_collection

MINERALS = [
    # ============================================================
    # 1. 石英 (Quartz) — 含 provenance + visual_prompt_en（覆盖论文版）
    # ============================================================
    {
        "name_zh": "石英",
        "name_en": "Quartz",
        "formula": "SiO₂",
        "mineral_class": "silicate",
        "subclass": "tectosilicate",
        "hardness_min": 7.0,
        "hardness_max": 7.0,
        "hardness_reliability": "high",
        "streak": "white",
        "luster": "vitreous",
        "cleavage": "none",
        "fracture": "conchoidal",
        "specific_gravity_min": 2.65,
        "specific_gravity_max": 2.65,
        "crystal_system": "trigonal",
        "crystal_habit": ["prismatic", "massive", "drusy", "geode", "granular"],
        "color_typical": ["colorless", "white"],
        "color_varieties": ["purple", "yellow", "pink", "smoky", "brown", "milky", "green", "black", "rose"],
        "transparency": ["transparent", "semitransparent", "translucent", "opaque"],
        "reaction_to_hcl": "none",
        "magnetism": "none",
        "fluorescence": "none",
        "occurrence": [
            "felsic igneous (granite, rhyolite, pegmatite)",
            "metamorphic (quartzite, gneiss, schist)",
            "sedimentary (sandstone, quartz arenite)",
            "hydrothermal veins",
            "geodes and vugs"
        ],
        "typical_paragenesis": ["feldspar", "mica", "tourmaline", "beryl", "fluorite", "calcite", "pyrite"],
        "visual_features": ["vitreous", "colorless", "hexagonal prismatic", "conchoidal fracture", "horizontal striations on prism faces"],
        "visual_prompt_en": "A clear hexagonal prismatic crystal of quartz mineral with vitreous luster and conchoidal fracture. Transparent to translucent, colorless to white, often showing horizontal growth striations across prism faces. Terminated by rhombohedral faces on a neutral background.",
        "rarity": 1,
        "description_zh": "石英化学成分为二氧化硅(SiO₂)，属三方晶系，是地壳中最常见的矿物之一。莫氏硬度7，为野外硬度参照标准矿物。玻璃光泽，无解理，典型贝壳状断口。柱面常发育水平生长横纹，是石英区别于其他无色矿物的重要特征。常见于花岗岩、伟晶岩、石英脉等酸性岩石中。紫水晶、黄水晶、烟晶、蔷薇石英等均为石英的变种。",
        "key_identifiers": ["硬度7（划玻璃）", "无解理", "贝壳状断口", "玻璃光泽", "柱面水平横纹", "六方柱+菱面体晶形"],
        "tags": ["rock_forming", "w7", "igneous_petrology", "framework_silicate"],
        "source": "Deer, Howie & Zussman (2013) + Klein & Philpotts (2017)",
        "provenance": {
            "hardness": "Klein & Philpotts (2017) Earth Materials, 2nd ed., p.346",
            "formula": "IMA CNMNC list",
            "streak": "Deer, Howie & Zussman (2013) Rock-Forming Minerals, 3rd ed.",
            "luster": "Deer, Howie & Zussman (2013)",
            "cleavage": "Deer, Howie & Zussman (2013)",
            "fracture": "Deer, Howie & Zussman (2013)",
            "specific_gravity": "Klein & Philpotts (2017), p.346",
            "crystal_system": "Deer, Howie & Zussman (2013)",
            "occurrence": "Mindat (mindat.org/min-3337.html) + DHZ (2013)",
            "visual_prompt_en": "GPT-5.4 (2026-07), human-reviewed"
        },
    },
    # ============================================================
    # 2. 钾长石 (Orthoclase / K-feldspar)
    # ============================================================
    {
        "name_zh": "钾长石",
        "name_en": "K-feldspar (Orthoclase)",
        "formula": "KAlSi₃O₈",
        "mineral_class": "silicate",
        "subclass": "tectosilicate (feldspar)",
        "hardness_min": 6.0,
        "hardness_max": 6.5,
        "hardness_reliability": "high",
        "streak": "white",
        "luster": "vitreous (pearly on cleavage)",
        "cleavage": "perfect {001}, good {010} at ~90°",
        "fracture": "uneven to conchoidal",
        "specific_gravity_min": 2.55,
        "specific_gravity_max": 2.63,
        "crystal_system": "monoclinic",
        "crystal_habit": ["prismatic", "tabular", "massive", "cleavable"],
        "color_typical": ["white", "pink", "flesh-red"],
        "color_varieties": ["colorless (adularia)", "white", "pink", "flesh-red", "pale yellow", "green (amazonite/microcline variant)", "gray"],
        "transparency": ["transparent", "translucent", "opaque"],
        "reaction_to_hcl": "none",
        "magnetism": "none",
        "fluorescence": "none",
        "occurrence": [
            "felsic igneous (granite, syenite, granodiorite)",
            "pegmatite",
            "metamorphic (gneiss, migmatite)",
            "detrital sedimentary (arkose)"
        ],
        "typical_paragenesis": ["quartz", "plagioclase", "biotite", "muscovite", "hornblende", "tourmaline"],
        "visual_features": ["pink or white", "vitreous to pearly", "two cleavages at ~90°", "tabular", "prismatic", "perthitic intergrowths", "Carlsbad twinning"],
        "visual_prompt_en": "A blocky pink or white potassium feldspar crystal with two prominent cleavage planes intersecting at approximately 90 degrees. Vitreous to pearly luster on cleavage surfaces. Often shows perthitic intergrowths (fine exsolution lamellae visible as subtle streaks) and simple Carlsbad twinning. Found in granitic rocks on a neutral background.",
        "rarity": 1,
        "description_zh": "钾长石化学式 KAlSi₃O₈，单斜晶系（正长石/透长石）或三斜晶系（微斜长石），架状硅酸盐。硬度6-6.5，两组解理交角约90°（区别于斜长石的~94°）。颜色以粉红-肉红色为特征（与斜长石的白色-灰色区分）。常见简单双晶（卡式双晶）和条纹长石（钠长石出溶）构造。花岗岩、正长岩的主要造岩矿物。天河石（amazonite）为微斜长石的绿色宝石变种。",
        "key_identifiers": ["硬度6（小刀勉强划动）", "两组解理~90°", "粉红色/肉红色", "卡式双晶", "条纹长石构造", "无聚片双晶（≠斜长石）"],
        "tags": ["rock_forming", "w7", "igneous_petrology", "framework_silicate"],
        "source": "Deer, Howie & Zussman (2013) + Klein & Philpotts (2017)",
        "provenance": {
            "hardness": "Klein & Philpotts (2017) Earth Materials, 2nd ed., p.410",
            "formula": "IMA CNMNC list",
            "streak": "Deer, Howie & Zussman (2013) Rock-Forming Minerals, 3rd ed.",
            "luster": "Deer, Howie & Zussman (2013)",
            "cleavage": "Klein & Philpotts (2017), p.410 (angle ~90°)",
            "fracture": "DHZ (2013)",
            "specific_gravity": "Klein & Philpotts (2017), p.410",
            "crystal_system": "DHZ (2013); note: microcline is triclinic",
            "occurrence": "DHZ (2013)",
            "visual_prompt_en": "GPT-5.4 (2026-07), human-reviewed"
        },
    },
    # ============================================================
    # 3. 斜长石 (Plagioclase — Albite-Anorthite 固溶体系列)
    # ============================================================
    {
        "name_zh": "斜长石",
        "name_en": "Plagioclase",
        "formula": "(Na,Ca)(Al,Si)₄O₈",
        "mineral_class": "silicate",
        "subclass": "tectosilicate (feldspar)",
        "hardness_min": 6.0,
        "hardness_max": 6.5,
        "hardness_reliability": "high",
        "streak": "white",
        "luster": "vitreous (pearly on cleavage)",
        "cleavage": "perfect {001}, good {010} at ~94°",
        "fracture": "uneven to conchoidal",
        "specific_gravity_min": 2.62,
        "specific_gravity_max": 2.76,
        "crystal_system": "triclinic",
        "crystal_habit": ["tabular", "prismatic", "massive", "granular", "cleavable"],
        "color_typical": ["white", "gray", "bluish-gray"],
        "color_varieties": [
            "white (albite)",
            "gray (oligoclase/andesine)",
            "iridescent blue/gold (labradorite)",
            "dark gray (bytownite)",
            "dark (anorthite)"
        ],
        "transparency": ["transparent", "translucent", "opaque"],
        "reaction_to_hcl": "none",
        "magnetism": "none",
        "fluorescence": "none",
        "occurrence": [
            "ubiquitous in igneous rocks — mafic (basalt, gabbro) to felsic (granite, granodiorite)",
            "metamorphic (schist, gneiss, amphibolite, granulite)",
            "lunar highland rocks (anorthosite)"
        ],
        "typical_paragenesis": ["quartz", "k-feldspar", "biotite", "hornblende", "pyroxene", "olivine", "magnetite"],
        "visual_features": ["white to gray", "tabular", "polysynthetic twinning striations on {001}", "vitreous to pearly", "two cleavages at ~94°"],
        "visual_prompt_en": "A white to gray tabular plagioclase feldspar crystal showing fine parallel striations on the basal cleavage surface — the hallmark polysynthetic (albite) twinning that distinguishes it from K-feldspar. Two cleavage planes intersect at approximately 94 degrees (not 90). Vitreous luster on fresh surfaces, pearly on cleavage. On a neutral background.",
        "rarity": 1,
        "description_zh": "斜长石是钠长石(NaAlSi₃O₈)到钙长石(CaAl₂Si₂O₈)的完全固溶体系列，三斜晶系，架状硅酸盐。硬度6-6.5，两组解理交角约94°（区别于钾长石的~90°）。最关键的鉴定特征是{001}解理面上的聚片双晶纹——肉眼或放大镜下可见的细密平行条纹。颜色以白色-灰色为主，拉长石具蓝-金色晕彩。斜长石是地球上最丰富的造岩矿物之一，见于几乎所有岩浆岩中。",
        "key_identifiers": ["聚片双晶纹（关键！）", "硬度6", "两组解理~94°", "白色-灰色", "无卡式双晶（≠钾长石）", "无双晶纹=钾长石"],
        "tags": ["rock_forming", "w7", "igneous_petrology", "framework_silicate"],
        "source": "Deer, Howie & Zussman (2013) + Klein & Philpotts (2017)",
        "provenance": {
            "hardness": "Klein & Philpotts (2017) Earth Materials, 2nd ed., p.413",
            "formula": "DHZ (2013); solid solution NaAlSi₃O₈ – CaAl₂Si₂O₈",
            "streak": "DHZ (2013)",
            "luster": "DHZ (2013)",
            "cleavage": "Klein & Philpotts (2017), p.413 (angle ~94°)",
            "fracture": "DHZ (2013)",
            "specific_gravity": "Klein & Philpotts (2017), p.413 (Ab 2.62 → An 2.76)",
            "crystal_system": "DHZ (2013)",
            "occurrence": "DHZ (2013)",
            "visual_prompt_en": "GPT-5.4 (2026-07), human-reviewed"
        },
    },
    # ============================================================
    # 4. 黑云母 (Biotite)
    # ============================================================
    {
        "name_zh": "黑云母",
        "name_en": "Biotite",
        "formula": "K(Mg,Fe)₃(AlSi₃O₁₀)(OH)₂",
        "mineral_class": "silicate",
        "subclass": "phyllosilicate (mica)",
        "hardness_min": 2.5,
        "hardness_max": 3.0,
        "hardness_reliability": "high",
        "streak": "white to gray",
        "luster": "vitreous to pearly",
        "cleavage": "perfect basal {001}",
        "fracture": "micaceous (splits into thin sheets)",
        "specific_gravity_min": 2.7,
        "specific_gravity_max": 3.3,
        "crystal_system": "monoclinic",
        "crystal_habit": ["tabular", "pseudohexagonal", "micaceous", "scaly", "disseminated flakes"],
        "color_typical": ["dark brown", "brownish black", "black"],
        "color_varieties": ["dark brown", "black", "greenish brown", "bronze", "golden brown (Mg-rich phlogopite end-member)"],
        "transparency": ["transparent (thin sheets)", "translucent", "opaque (thick books)"],
        "reaction_to_hcl": "none",
        "magnetism": "paramagnetic (Fe-rich varieties)",
        "fluorescence": "none",
        "occurrence": [
            "felsic to intermediate igneous (granite, granodiorite, diorite, syenite)",
            "metamorphic (schist, gneiss, phyllite)",
            "pegmatite (large books up to several meters)",
            "detrital in immature sediments"
        ],
        "typical_paragenesis": ["quartz", "k-feldspar", "plagioclase", "muscovite", "hornblende", "garnet", "magnetite", "apatite"],
        "visual_features": ["dark brown to black", "sheet-like", "perfect basal cleavage", "flexible", "elastic", "pearly on cleavage", "darker than muscovite"],
        "visual_prompt_en": "Dark brown to black sheet-like mica mineral with perfect basal cleavage that splits into thin, flexible, and elastic transparent sheets. Pseudohexagonal tabular crystals with vitreous to pearly luster on cleavage surfaces. Darker and more iron-rich than muscovite. Often found as disseminated flakes in granitic rocks on a neutral background.",
        "rarity": 1,
        "description_zh": "黑云母化学式 K(Mg,Fe)₃(AlSi₃O₁₀)(OH)₂，单斜晶系，云母族层状硅酸盐。硬度2.5-3（指甲可刻划），{001}极完全解理——可剥离成薄而弹性透明的片。颜色深褐至黑色，含铁量越高颜色越深（区别于白云母的浅色）。黑云母是花岗岩、花岗闪长岩等酸性-中性岩浆岩中最常见的暗色矿物之一，也是片岩、片麻岩的主要组成。薄片中具强烈的多色性（浅黄→深褐），常见放射性锆石包裹体周围的「多色晕」。",
        "key_identifiers": ["深褐-黑色", "可撕出薄弹性片", "{001}极完全解理", "指甲可刻划(硬度2.5-3)", "颜色深(≠白云母)", "薄片下多色晕"],
        "tags": ["rock_forming", "w7", "igneous_petrology", "metamorphic_petrology", "sheet_silicate"],
        "source": "Deer, Howie & Zussman (2013) + Klein & Philpotts (2017)",
        "provenance": {
            "hardness": "Klein & Philpotts (2017) Earth Materials, 2nd ed., p.422",
            "formula": "DHZ (2013); series to phlogopite Mg-endmember",
            "streak": "DHZ (2013)",
            "luster": "DHZ (2013)",
            "cleavage": "DHZ (2013); perfect basal, characteristic of micas",
            "specific_gravity": "Klein & Philpotts (2017), p.422 (2.7-3.3, Fe-dependent)",
            "crystal_system": "DHZ (2013)",
            "occurrence": "Mindat (mindat.org/min-677.html) + DHZ (2013)",
            "visual_prompt_en": "GPT-5.4 (2026-07), human-reviewed"
        },
    },
    # ============================================================
    # 5. 白云母 (Muscovite) — 含 provenance + visual_prompt_en（覆盖论文版）
    # ============================================================
    {
        "name_zh": "白云母",
        "name_en": "Muscovite",
        "formula": "KAl₂(AlSi₃O₁₀)(OH)₂",
        "mineral_class": "silicate",
        "subclass": "phyllosilicate (mica)",
        "hardness_min": 2.0,
        "hardness_max": 2.5,
        "hardness_reliability": "high",
        "streak": "white",
        "luster": "vitreous to pearly",
        "cleavage": "perfect basal {001}",
        "fracture": "micaceous",
        "specific_gravity_min": 2.76,
        "specific_gravity_max": 3.0,
        "crystal_system": "monoclinic",
        "crystal_habit": ["tabular", "pseudohexagonal", "micaceous", "scaly", "massive (sericite)", "platy"],
        "color_typical": ["colorless", "white", "silvery"],
        "color_varieties": ["white", "colorless", "light brown", "light green (fuchsite/Cr-rich)", "yellow", "pale red", "silvery gray"],
        "transparency": ["transparent", "translucent"],
        "reaction_to_hcl": "none",
        "magnetism": "diamagnetic",
        "fluorescence": "none",
        "occurrence": [
            "felsic igneous (granite, pegmatite — large 'books')",
            "metamorphic (schist, gneiss, phyllite — sericite masses)",
            "hydrothermal alteration of feldspars (sericitization)",
            "detrital in sedimentary rocks (muscovite-rich sands)"
        ],
        "typical_paragenesis": ["quartz", "plagioclase", "microcline", "biotite", "garnet", "tourmaline", "beryl"],
        "visual_features": ["colorless to silvery", "sheet-like", "perfect cleavage", "flexible", "elastic", "transparent thin sheets", "pearly luster"],
        "visual_prompt_en": "Colorless to silvery white sheet-like mica mineral with perfect basal cleavage producing extremely thin, transparent, flexible, and elastic sheets. Pseudohexagonal tabular crystals with pearly to vitreous luster. Lighter in color than biotite and more transparent in thin sheets. Often found as 'books' in pegmatites on a neutral background.",
        "rarity": 1,
        "description_zh": "白云母化学式 KAl₂(AlSi₃O₁₀)(OH)₂，单斜晶系，云母族层状硅酸盐。硬度2-2.5（指甲很易刻划），{001}极完全解理——可剥离成极薄、透明、有弹性且可弯曲的片。颜色以无色-银白色为特征（区别于黑云母的深色），解理面具珍珠光泽。白云母是花岗岩、伟晶岩和片岩的主要浅色矿物，伟晶岩中可产出数米大的'云母书'。绢云母(sericite)为白云母的细粒蚀变变种。",
        "key_identifiers": ["可撕出极薄透明弹性片", "珍珠光泽解理面", "颜色浅(无色-银白)", "指甲可刻划(硬度2-2.5)", "颜色≠黑云母", "伟晶岩中成'书'状大晶体"],
        "tags": ["rock_forming", "w7", "igneous_petrology", "metamorphic_petrology", "sheet_silicate"],
        "source": "Deer, Howie & Zussman (2013) + Klein & Philpotts (2017)",
        "provenance": {
            "hardness": "Klein & Philpotts (2017) Earth Materials, 2nd ed., p.420",
            "formula": "IMA CNMNC list",
            "streak": "DHZ (2013)",
            "luster": "DHZ (2013)",
            "cleavage": "DHZ (2013); perfect basal characteristic of micas",
            "specific_gravity": "Klein & Philpotts (2017), p.420",
            "crystal_system": "DHZ (2013)",
            "occurrence": "Mindat (mindat.org/min-2815.html) + DHZ (2013)",
            "visual_prompt_en": "GPT-5.4 (2026-07), human-reviewed"
        },
    },
    # ============================================================
    # 6. 普通辉石 (Augite)
    # ============================================================
    {
        "name_zh": "普通辉石",
        "name_en": "Augite",
        "formula": "(Ca,Na)(Mg,Fe,Al,Ti)(Si,Al)₂O₆",
        "mineral_class": "silicate",
        "subclass": "inosilicate (clinopyroxene)",
        "hardness_min": 5.5,
        "hardness_max": 6.0,
        "hardness_reliability": "high",
        "streak": "white to pale gray",
        "luster": "vitreous to dull (resinous on fracture)",
        "cleavage": "good {110}∧{110}≈87°",
        "fracture": "uneven to conchoidal",
        "specific_gravity_min": 3.2,
        "specific_gravity_max": 3.6,
        "crystal_system": "monoclinic",
        "crystal_habit": ["stubby prismatic", "granular", "massive", "anhedral grains"],
        "color_typical": ["dark green", "greenish black", "black"],
        "color_varieties": ["dark green", "brownish black", "black", "dark brown", "greenish brown"],
        "transparency": ["translucent", "opaque"],
        "reaction_to_hcl": "none",
        "magnetism": "none (very weak paramagnetic)",
        "fluorescence": "none",
        "occurrence": [
            "mafic igneous (basalt, gabbro, dolerite)",
            "ultramafic rocks (peridotite, pyroxenite)",
            "high-temperature metamorphic (granulite, pyroxene gneiss)",
            "lunar basalts"
        ],
        "typical_paragenesis": ["plagioclase", "olivine", "hornblende", "magnetite", "ilmenite", "orthopyroxene"],
        "visual_features": ["dark green to black", "stubby prismatic", "8-sided cross section", "two cleavages at ~87°", "vitreous", "shorter than hornblende"],
        "visual_prompt_en": "A dark green to black stubby prismatic crystal of augite (clinopyroxene) with two good cleavages intersecting at approximately 87 degrees, producing a characteristic 8-sided cross section. Vitreous to dull luster. Short and blocky habit, distinctly different from the elongated prismatic habit of hornblende. Embedded in mafic volcanic rock or as isolated crystal on a neutral background.",
        "rarity": 1,
        "description_zh": "普通辉石化学式 (Ca,Na)(Mg,Fe,Al,Ti)(Si,Al)₂O₆，单斜晶系，单链硅酸盐（辉石族）。硬度5.5-6，两组柱面解理交角约87°（接近直角——这是辉石族区别于角闪石族的核心特征，后者交角~56°/124°）。暗绿至黑色，短柱状，横截面呈八边形。普通辉石是基性岩浆岩（玄武岩、辉长岩）的主要暗色矿物，也是高变质相（麻粒岩）的标志矿物。与角闪石的关键区分：①辉石解理~87° vs 角闪石~56°/124°；②辉石短柱状 vs 角闪石长柱状/针状。",
        "key_identifiers": ["暗绿-黑色", "短柱状", "两组解理~87°（近直角！=辉石族标志）", "八边形横截面", "晶形短粗(≠角闪石的长柱状)", "解理交角≠角闪石的56°/124°"],
        "tags": ["rock_forming", "w7", "igneous_petrology", "chain_silicate"],
        "source": "Deer, Howie & Zussman (2013) + Klein & Philpotts (2017)",
        "provenance": {
            "hardness": "Klein & Philpotts (2017) Earth Materials, 2nd ed., p.385",
            "formula": "DHZ (2013); complex clinopyroxene solid solution",
            "streak": "DHZ (2013)",
            "luster": "DHZ (2013)",
            "cleavage": "Klein & Philpotts (2017), p.385 (~87°, pyroxene cleavage angle)",
            "fracture": "DHZ (2013)",
            "specific_gravity": "Klein & Philpotts (2017), p.385",
            "crystal_system": "DHZ (2013)",
            "occurrence": "DHZ (2013) + Mindat (mindat.org/min-419.html)",
            "visual_prompt_en": "GPT-5.4 (2026-07), human-reviewed"
        },
    },
    # ============================================================
    # 7. 透辉石 (Diopside)
    # ============================================================
    {
        "name_zh": "透辉石",
        "name_en": "Diopside",
        "formula": "CaMgSi₂O₆",
        "mineral_class": "silicate",
        "subclass": "inosilicate (clinopyroxene)",
        "hardness_min": 5.5,
        "hardness_max": 6.5,
        "hardness_reliability": "high",
        "streak": "white",
        "luster": "vitreous to dull (resinous on fracture)",
        "cleavage": "good {110}∧{110}≈87°",
        "fracture": "uneven to conchoidal",
        "specific_gravity_min": 3.22,
        "specific_gravity_max": 3.38,
        "crystal_system": "monoclinic",
        "crystal_habit": ["prismatic", "granular", "massive", "columnar", "equant"],
        "color_typical": ["light green", "white", "colorless"],
        "color_varieties": ["white", "pale green", "bright green (chrome diopside/gem)", "dark green", "colorless", "gray", "yellowish", "brownish"],
        "transparency": ["transparent", "translucent"],
        "reaction_to_hcl": "none",
        "magnetism": "none",
        "fluorescence": "weak red (chrome diopside LW UV)",
        "occurrence": [
            "contact metamorphic (marble, skarn — classic association with calcite + garnet)",
            "ultramafic igneous rocks (peridotite, kimberlite)",
            "high-grade regional metamorphic (diopside gneiss, granulite)",
            "mantle xenoliths in basalt/kimberlite"
        ],
        "typical_paragenesis": ["calcite", "garnet (grossular-andradite)", "wollastonite", "forsterite", "tremolite", "phlogopite", "quartz"],
        "visual_features": ["light green to white", "prismatic", "vitreous", "two cleavages at ~87°", "granular in marble", "lighter than augite"],
        "visual_prompt_en": "A light green to white prismatic crystal of diopside (clinopyroxene) with vitreous luster and two good cleavages at approximately 87 degrees. Typically lighter in color than augite, ranging from colorless to pale green. Often found as granular masses in marble or as prismatic crystals in skarn with associated red-brown garnet. Chrome diopside shows bright emerald green. On a neutral background.",
        "rarity": 2,
        "description_zh": "透辉石化学式 CaMgSi₂O₆，单斜晶系，单链硅酸盐（辉石族）。硬度5.5-6.5，两组柱面解理交角约87°。颜色以浅绿-白色为特征（普通辉石为暗绿-黑色，这是最直观的区分）。透辉石是典型的接触变质矿物，常见于大理岩和矽卡岩中，与方解石、石榴子石（钙铝榴石-钙铁榴石系列）、硅灰石共生。铬透辉石（含Cr³⁺）呈鲜艳的翠绿色，为宝石级变种。与普通辉石(Augite)的关键区分：①透辉石颜色浅（浅绿-白），普通辉石颜色深（暗绿-黑）；②透辉石产在大理岩/矽卡岩，普通辉石产在基性火山岩。",
        "key_identifiers": ["浅绿-白色(≠普通辉石的暗绿色)", "两组解理~87°", "产在大理岩/矽卡岩", "共生方解石+石榴子石", "铬透辉石翠绿色宝石变种", "横截面八边形"],
        "tags": ["rock_forming", "w7", "metamorphic_petrology", "skarn_mineral", "chain_silicate"],
        "source": "Deer, Howie & Zussman (2013) + Klein & Philpotts (2017)",
        "provenance": {
            "hardness": "Klein & Philpotts (2017) Earth Materials, 2nd ed., p.387",
            "formula": "IMA CNMNC list; CaMg clinopyroxene end-member",
            "streak": "DHZ (2013)",
            "luster": "DHZ (2013)",
            "cleavage": "Klein & Philpotts (2017), p.387 (~87°, pyroxene cleavage angle)",
            "fracture": "DHZ (2013)",
            "specific_gravity": "Klein & Philpotts (2017), p.387",
            "crystal_system": "DHZ (2013)",
            "occurrence": "DHZ (2013) + Mindat (mindat.org/min-1294.html)",
            "visual_prompt_en": "GPT-5.4 (2026-07), human-reviewed"
        },
    },
    # ============================================================
    # 8. 普通角闪石 (Hornblende)
    # ============================================================
    {
        "name_zh": "普通角闪石",
        "name_en": "Hornblende",
        "formula": "Ca₂(Mg,Fe)₄Al(Si₇Al)O₂₂(OH)₂",
        "mineral_class": "silicate",
        "subclass": "inosilicate (amphibole)",
        "hardness_min": 5.0,
        "hardness_max": 6.0,
        "hardness_reliability": "high",
        "streak": "white to pale gray",
        "luster": "vitreous to dull (pearly on cleavage)",
        "cleavage": "perfect {110}∧{110}≈56°/124°",
        "fracture": "uneven to splintery",
        "specific_gravity_min": 2.9,
        "specific_gravity_max": 3.4,
        "crystal_system": "monoclinic",
        "crystal_habit": ["prismatic", "acicular", "columnar", "fibrous", "massive", "radiating"],
        "color_typical": ["dark green", "greenish black", "black"],
        "color_varieties": ["dark green", "brownish green", "black", "dark brown (basaltic hornblende)", "olive green"],
        "transparency": ["translucent", "opaque"],
        "reaction_to_hcl": "none",
        "magnetism": "none (very weak paramagnetic)",
        "fluorescence": "none",
        "occurrence": [
            "intermediate to felsic igneous (diorite, granodiorite, andesite, syenite)",
            "metamorphic (amphibolite — defining mineral, hornblende schist, hornblende gneiss)",
            "pegmatite (rare, large crystals)",
            "also in some mafic rocks (gabbro)"
        ],
        "typical_paragenesis": ["plagioclase", "quartz", "biotite", "augite", "garnet", "magnetite", "titanite", "apatite"],
        "visual_features": ["dark green to black", "elongated acicular/columnar", "6-sided diamond cross section", "two cleavages at ~60°/120°", "longer and more slender than augite"],
        "visual_prompt_en": "A dark green to black elongated prismatic to acicular crystal of hornblende (amphibole) with two perfect prismatic cleavages intersecting at approximately 56 and 124 degrees, producing a characteristic 6-sided diamond-shaped cross section. Vitreous to dull luster. More elongated and columnar than augite, often forming slender needles in metamorphic rocks. On a neutral background.",
        "rarity": 1,
        "description_zh": "普通角闪石（Hornblende）为钙角闪石族代表性矿物，化学式 Ca₂(Mg,Fe)₄Al(Si₇Al)O₂₂(OH)₂，单斜晶系，双链硅酸盐。硬度5-6，两组柱面完全解理交角约56°和124°——这是角闪石族区别于辉石族（~87°）的核心鉴定标志。暗绿至黑色，长柱状/针状/柱状，横截面呈特征六边形或菱形。普通角闪石是中酸性岩浆岩（闪长岩、花岗闪长岩、安山岩）的主要暗色矿物，也是变质岩角闪岩（amphibolite）的定义矿物。与辉石的关键区分：①角闪石解理56°/124° vs 辉石~87°；②角闪石长柱状 vs 辉石短柱状；③角闪石横截面六边形 vs 辉石八边形。注意：'普通角闪石'是族名（group name），非单一矿物种。",
        "key_identifiers": ["暗绿-黑色", "长柱状/针状(≠辉石的短柱状)", "两组解理56°+124°（菱形! =角闪石族标志）", "六边形/菱形横截面", "解理交角≠辉石的87°", "角闪岩的定义矿物"],
        "tags": ["rock_forming", "w7", "igneous_petrology", "metamorphic_petrology", "chain_silicate"],
        "source": "Deer, Howie & Zussman (2013) + Klein & Philpotts (2017)",
        "provenance": {
            "hardness": "Klein & Philpotts (2017) Earth Materials, 2nd ed., p.392",
            "formula": "DHZ (2013); representative calcic amphibole formula (hornblende sensu lato)",
            "streak": "DHZ (2013)",
            "luster": "DHZ (2013)",
            "cleavage": "Klein & Philpotts (2017), p.392 (56°/124° — amphibole cleavage angle)",
            "fracture": "DHZ (2013)",
            "specific_gravity": "Klein & Philpotts (2017), p.392",
            "crystal_system": "DHZ (2013)",
            "occurrence": "DHZ (2013) + Mindat (mindat.org/min-1930.html)",
            "visual_prompt_en": "GPT-5.4 (2026-07), human-reviewed"
        },
    },
    # ============================================================
    # 9. 橄榄石 (Olivine) — 含 provenance + visual_prompt_en（覆盖论文版）
    # ============================================================
    {
        "name_zh": "橄榄石",
        "name_en": "Olivine",
        "formula": "(Mg,Fe)₂SiO₄",
        "mineral_class": "silicate",
        "subclass": "nesosilicate",
        "hardness_min": 6.5,
        "hardness_max": 7.0,
        "hardness_reliability": "high",
        "streak": "white",
        "luster": "vitreous",
        "cleavage": "poor/imperfect {010}, {100}",
        "fracture": "conchoidal",
        "specific_gravity_min": 3.2,
        "specific_gravity_max": 4.4,
        "crystal_system": "orthorhombic",
        "crystal_habit": ["granular", "massive", "tabular", "prismatic", "anhedral grains"],
        "color_typical": ["olive green", "yellow-green"],
        "color_varieties": ["olive green", "yellow-green", "pale green", "brownish (Fe-rich)", "dark green", "colorless (forsterite)"],
        "transparency": ["transparent", "translucent"],
        "reaction_to_hcl": "none (gelatinizes with hot concentrated HCl for Mg-rich)",
        "magnetism": "none (alteration products serpentine/magnetite may be magnetic)",
        "fluorescence": "none",
        "occurrence": [
            "mafic/ultramafic igneous (basalt, gabbro, peridotite, dunite)",
            "upper mantle (peridotite xenoliths in basalt/kimberlite)",
            "meteorites (pallasites)",
            "lunar basalts"
        ],
        "typical_paragenesis": ["plagioclase", "pyroxene (augite, enstatite)", "hornblende", "magnetite", "chromite", "spinel"],
        "visual_features": ["olive green", "yellow-green", "granular", "vitreous", "conchoidal fracture", "no visible cleavage (poor)"],
        "visual_prompt_en": "Olive green to yellow-green granular crystals of olivine with vitreous luster and conchoidal fracture. Poor to indistinct cleavage, appearing as glassy, translucent green grains. Typically found as granular aggregates in mafic/ultramafic rocks or as isolated gemmy crystals (peridot) in basalt. Characteristic bottle-green color is diagnostic. On a neutral background.",
        "rarity": 1,
        "description_zh": "橄榄石化学式 (Mg,Fe)₂SiO₄，斜方晶系，孤立硅酸盐。镁橄榄石(Forsterite, Fo)和铁橄榄石(Fayalite, Fa)完全固溶体系列，自然界多为Fo₇₀₋₉₅。硬度6.5-7，无显著解理（差/不完全解理），贝壳状断口，玻璃光泽。特征橄榄绿色（含Fe²⁺）—从浅黄绿到深橄榄绿随铁含量增深。橄榄石是上地幔和基性-超基性岩（橄榄岩、玄武岩）的主要造岩矿物，也是鲍文反应系列中最早结晶的矿物。宝石级透明绿色橄榄石称'贵橄榄石(Peridot)'。不与石英稳定共存（Bowen反应原理：Mg₂SiO₄ + SiO₂ → MgSiO₃）。地表易蛇纹石化蚀变。",
        "key_identifiers": ["特征橄榄绿色", "粒状集合体", "无显著解理(≠辉石/角闪石)", "贝壳状断口", "不与石英共存(关键!)", "蛇纹石化蚀变常见", "硬度6.5-7(≈石英)"],
        "tags": ["rock_forming", "w7", "igneous_petrology", "mantle_mineral", "nesosilicate"],
        "source": "Deer, Howie & Zussman (2013) + Klein & Philpotts (2017)",
        "provenance": {
            "hardness": "Klein & Philpotts (2017) Earth Materials, 2nd ed., p.376",
            "formula": "DHZ (2013); Fo-Fa complete solid solution series",
            "streak": "DHZ (2013)",
            "luster": "DHZ (2013)",
            "cleavage": "Klein & Philpotts (2017), p.376 (poor/imperfect — distinguishing from pyroxene)",
            "fracture": "DHZ (2013); characteristic conchoidal",
            "specific_gravity": "Klein & Philpotts (2017), p.376 (3.2 Fo → 4.4 Fa)",
            "crystal_system": "DHZ (2013)",
            "occurrence": "DHZ (2013) + Mindat (mindat.org/min-2983.html)",
            "visual_prompt_en": "GPT-5.4 (2026-07), human-reviewed"
        },
    },
]


def seed(reset: bool = False):
    col = get_collection("minerals")

    if reset:
        col.drop()
        print("[D] 已清空 minerals 集合")

    col.create_index("name_en", unique=True)

    inserted = 0
    updated = 0
    skipped = 0
    for m in MINERALS:
        try:
            result = col.update_one(
                {"name_en": m["name_en"]},
                {"$set": m},
                upsert=True,
            )
            if result.upserted_id:
                inserted += 1
                print(f"  [+] {m['name_zh']} ({m['name_en']}) — 新增")
            elif result.modified_count > 0:
                updated += 1
                print(f"  [U] {m['name_zh']} ({m['name_en']}) — 更新")
            else:
                skipped += 1
                print(f"  [=] {m['name_zh']} ({m['name_en']}) — 无变化，跳过")
        except Exception as e:
            print(f"  [!] {m['name_zh']} 导入失败: {e}")

    total = col.count_documents({})
    print(f"\n导入完成: 新增 {inserted} | 更新 {updated} | 跳过 {skipped}")
    print(f"minerals 集合现有 {total} 条记录")


if __name__ == "__main__":
    reset = "--reset" in sys.argv
    seed(reset)
