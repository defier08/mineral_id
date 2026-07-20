"""种子数据 — 梁湉论文 9 种矿石导入 MongoDB

用法:
    python -m db.seed_minerals          # 导入（跳过已存在的）
    python -m db.seed_minerals --reset  # 清空重新导入
"""

import sys
from db.connection import get_collection

MINERALS = [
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
        "specific_gravity_min": 2.59,
        "specific_gravity_max": 2.66,
        "crystal_system": "trigonal",
        "crystal_habit": ["prismatic", "massive", "drusy", "geode"],
        "color_typical": ["colorless", "white"],
        "color_varieties": ["purple", "yellow", "pink", "smoky", "brown", "milky", "green", "black"],
        "transparency": ["transparent", "semitransparent", "translucent", "opaque"],
        "reaction_to_hcl": "none",
        "magnetism": "none",
        "fluorescence": "none",
        "occurrence": ["igneous", "metamorphic", "sedimentary", "hydrothermal veins"],
        "typical_paragenesis": ["feldspar", "mica", "tourmaline", "beryl", "fluorite", "calcite"],
        "visual_features": ["vitreous", "colorless", "hexagonal", "prismatic", "conchoidal fracture", "striations"],
        "rarity": 1,
        "description_zh": "石英化学成分为二氧化硅(SiO₂)，属三方晶系，是地壳中最常见的矿物之一。莫氏硬度7，为野外硬度参照标准矿物。",
        "key_identifiers": ["硬度7", "无解理", "贝壳状断口", "玻璃光泽", "柱面横纹"],
        "source": "梁湉(2022)中国矿业大学",
        "tags": ["ore", "thesis_lty2022"]
    },
    {
        "name_zh": "孔雀石",
        "name_en": "Malachite",
        "formula": "Cu₂CO₃(OH)₂",
        "mineral_class": "carbonate",
        "hardness_min": 3.5,
        "hardness_max": 4.0,
        "hardness_reliability": "high",
        "streak": "light green",
        "luster": "adamantine to vitreous",
        "cleavage": "perfect on {201}, fair on {010}",
        "fracture": "subconchoidal to uneven",
        "specific_gravity_min": 3.6,
        "specific_gravity_max": 4.05,
        "crystal_system": "monoclinic",
        "crystal_habit": ["botryoidal", "stalactitic", "reniform", "fibrous", "massive", "earthy"],
        "color_typical": ["bright green"],
        "color_varieties": ["pale green", "dark green", "banded", "zoned"],
        "transparency": ["translucent", "opaque"],
        "reaction_to_hcl": "effervesces (green solution)",
        "magnetism": "none",
        "fluorescence": "none",
        "occurrence": ["oxidation zone of copper deposits", "limestone cavities"],
        "typical_paragenesis": ["azurite", "chrysocolla", "cuprite", "chalcopyrite", "bornite", "calcite", "quartz"],
        "visual_features": ["bright green", "banded", "botryoidal", "silky", "concentric rings"],
        "rarity": 2,
        "description_zh": "孔雀石化学式 Cu₂CO₃(OH)₂，单斜晶系，次生铜碳酸盐矿物。鲜艳绿色+同心带状构造。遇冷稀HCl剧烈起泡，溶液变绿。",
        "key_identifiers": ["遇HCl起泡", "绿色溶液", "条痕浅绿色", "同心条带构造", "硬度3.5-4"],
        "source": "梁湉(2022)中国矿业大学",
        "tags": ["ore", "thesis_lty2022"]
    },
    {
        "name_zh": "斑铜矿",
        "name_en": "Bornite",
        "formula": "Cu₅FeS₄",
        "mineral_class": "sulfide",
        "hardness_min": 3.0,
        "hardness_max": 3.25,
        "hardness_reliability": "high",
        "streak": "grayish black",
        "luster": "metallic",
        "cleavage": "poor on {111}",
        "fracture": "conchoidal to subconchoidal",
        "specific_gravity_min": 4.9,
        "specific_gravity_max": 5.3,
        "crystal_system": "orthorhombic",
        "crystal_habit": ["massive", "granular", "disseminated"],
        "color_typical": ["copper-red", "bronze-brown"],
        "color_varieties": ["iridescent purple", "blue", "red (tarnished)"],
        "transparency": ["opaque"],
        "reaction_to_hcl": "none",
        "magnetism": "paramagnetic (magnetic after heating)",
        "fluorescence": "none",
        "occurrence": ["porphyry copper", "hydrothermal veins", "skarn", "supergene enrichment"],
        "typical_paragenesis": ["chalcopyrite", "chalcocite", "pyrite", "galena", "malachite", "azurite"],
        "visual_features": ["metallic", "bronze-brown", "iridescent tarnish", "peacock colors", "massive"],
        "rarity": 2,
        "description_zh": "斑铜矿化学式 Cu₅FeS₄。新鲜面铜红色，氧化后呈紫蓝红绚丽锖色（peacock ore）。条痕灰黑色。",
        "key_identifiers": ["孔雀色锖色", "条痕灰黑色", "新鲜面铜红色", "硬度3-3.25"],
        "source": "梁湉(2022)中国矿业大学",
        "tags": ["ore", "thesis_lty2022"]
    },
    {
        "name_zh": "锂辉石",
        "name_en": "Spodumene",
        "formula": "LiAlSi₂O₆",
        "mineral_class": "silicate",
        "subclass": "inosilicate (pyroxene)",
        "hardness_min": 6.5,
        "hardness_max": 7.0,
        "hardness_reliability": "high",
        "streak": "white",
        "luster": "vitreous (pearly on cleavage)",
        "cleavage": "perfect {110}∧{110}≈87°",
        "fracture": "uneven to subconchoidal",
        "specific_gravity_min": 3.03,
        "specific_gravity_max": 3.23,
        "crystal_system": "monoclinic",
        "crystal_habit": ["prismatic", "flattened", "elongate", "massive"],
        "color_typical": ["white", "gray", "colorless"],
        "color_varieties": ["pink (kunzite)", "emerald green (hiddenite)", "yellow-green", "lilac"],
        "transparency": ["transparent", "translucent"],
        "reaction_to_hcl": "none",
        "magnetism": "none",
        "fluorescence": "variable (kunzite: orange-violet LW)",
        "occurrence": ["lithium-rich granitic pegmatites"],
        "typical_paragenesis": ["quartz", "feldspar", "lepidolite", "tourmaline", "beryl", "petalite"],
        "visual_features": ["prismatic", "vitreous", "striations parallel to c-axis", "flat cleavage surfaces"],
        "rarity": 3,
        "description_zh": "锂辉石化学式 LiAlSi₂O₆，单斜晶系，辉石族。柱面纵纹+{110}解理交角~87°。紫锂辉石(Kunzite)和翠铬锂辉石(Hiddenite)为宝石变种。",
        "key_identifiers": ["柱面纵纹", "解理交角~87°", "锂焰色反应(紫红)", "仅见于伟晶岩"],
        "source": "梁湉(2022)中国矿业大学",
        "tags": ["ore", "thesis_lty2022"]
    },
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
        "specific_gravity_max": 4.3,
        "crystal_system": "orthorhombic",
        "crystal_habit": ["granular", "massive", "tabular", "prismatic"],
        "color_typical": ["olive green", "yellow-green"],
        "color_varieties": ["pale green", "brownish", "dark green"],
        "transparency": ["transparent", "translucent"],
        "reaction_to_hcl": "none",
        "magnetism": "none (alteration products may be magnetic)",
        "fluorescence": "none",
        "occurrence": ["mafic/ultramafic igneous", "upper mantle", "meteorites"],
        "typical_paragenesis": ["plagioclase", "pyroxene", "hornblende", "magnetite", "chromite"],
        "visual_features": ["olive green", "yellow-green", "granular", "vitreous", "conchoidal fracture"],
        "rarity": 1,
        "description_zh": "橄榄石 (Mg,Fe)₂SiO₄，斜方晶系，Fo-Fa完全固溶体系列。橄榄绿色+粒状+贝壳断口。Mg-橄榄石不与石英稳定共存。",
        "key_identifiers": ["橄榄绿色", "粒状集合体", "不与石英共存", "蛇纹石化蚀变常见"],
        "source": "梁湉(2022)中国矿业大学",
        "tags": ["ore", "thesis_lty2022"]
    },
    {
        "name_zh": "黄铁矿",
        "name_en": "Pyrite",
        "formula": "FeS₂",
        "mineral_class": "sulfide",
        "hardness_min": 6.0,
        "hardness_max": 6.5,
        "hardness_reliability": "high",
        "streak": "greenish black to brownish black",
        "luster": "metallic",
        "cleavage": "poor/indistinct on {001}",
        "fracture": "conchoidal to uneven",
        "specific_gravity_min": 4.8,
        "specific_gravity_max": 5.2,
        "crystal_system": "isometric (cubic)",
        "crystal_habit": ["cubic", "pyritohedral", "octahedral", "massive", "granular"],
        "color_typical": ["pale brass yellow"],
        "color_varieties": ["brass yellow", "brownish tarnish"],
        "transparency": ["opaque"],
        "reaction_to_hcl": "none",
        "magnetism": "none",
        "fluorescence": "none",
        "occurrence": ["ubiquitous", "igneous", "metamorphic", "hydrothermal veins", "sedimentary"],
        "typical_paragenesis": ["quartz", "galena", "sphalerite", "chalcopyrite", "gold", "calcite"],
        "visual_features": ["metallic", "brass yellow", "cubic", "striated faces", "pyritohedron"],
        "rarity": 1,
        "description_zh": "黄铁矿 FeS₂，等轴晶系，最常见硫化物。浅铜黄色+金属光泽+立方体晶面条纹。条痕绿黑。硬度高(6-6.5)，脆性。",
        "key_identifiers": ["浅铜黄色", "立方体晶面条纹", "条痕绿黑色", "硬度>小刀", "脆性≠金"],
        "source": "梁湉(2022)中国矿业大学",
        "tags": ["ore", "thesis_lty2022"]
    },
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
        "crystal_habit": ["tabular", "pseudohexagonal", "micaceous", "scaly", "massive"],
        "color_typical": ["colorless", "white", "silvery"],
        "color_varieties": ["white", "light brown", "light green", "yellow", "pale red"],
        "transparency": ["transparent", "translucent"],
        "reaction_to_hcl": "none",
        "magnetism": "diamagnetic",
        "fluorescence": "none UV (triboluminescence: yellow on cleavage)",
        "occurrence": ["felsic igneous", "metamorphic", "pegmatite", "detrital sedimentary"],
        "typical_paragenesis": ["quartz", "plagioclase", "microcline", "biotite", "garnet", "tourmaline"],
        "visual_features": ["sheet-like", "transparent", "pearly", "silvery", "flexible", "elastic"],
        "rarity": 1,
        "description_zh": "白云母 KAl₂(AlSi₃O₁₀)(OH)₂，单斜晶系，云母族。{001}极完全解理，可剥离极薄弹性透明片。颜色浅(区别于黑云母)。",
        "key_identifiers": ["可撕出透明弹性薄片", "珍珠光泽解理面", "颜色浅", "指甲可刻划"],
        "source": "梁湉(2022)中国矿业大学",
        "tags": ["ore", "thesis_lty2022"]
    },
    {
        "name_zh": "硅孔雀石",
        "name_en": "Chrysocolla",
        "formula": "(Cu,Al)₂H₂Si₂O₅(OH)₄·nH₂O",
        "mineral_class": "silicate",
        "subclass": "phyllosilicate",
        "hardness_min": 2.5,
        "hardness_max": 3.5,
        "hardness_reliability": "medium",
        "streak": "white to pale blue-green",
        "luster": "vitreous to dull",
        "cleavage": "none",
        "fracture": "conchoidal to uneven",
        "specific_gravity_min": 1.9,
        "specific_gravity_max": 2.4,
        "crystal_system": "orthorhombic (disputed)",
        "crystal_habit": ["botryoidal", "reniform", "stalactitic", "massive", "earthy", "encrusting"],
        "color_typical": ["bright green", "bluish green", "sky blue"],
        "color_varieties": ["green", "blue-green", "turquoise blue", "cyan"],
        "transparency": ["translucent", "opaque"],
        "reaction_to_hcl": "decomposed (no effervescence)",
        "magnetism": "none",
        "fluorescence": "none",
        "occurrence": ["oxidation zone of copper deposits", "arid regions"],
        "typical_paragenesis": ["malachite", "azurite", "cuprite", "quartz", "limonite"],
        "visual_features": ["bright blue-green", "botryoidal", "crust-like", "waxy", "no visible crystals"],
        "rarity": 2,
        "description_zh": "硅孔雀石 (Cu,Al)₂H₂Si₂O₅(OH)₄·nH₂O，含水铜硅酸盐。亮蓝绿色+无可见晶体+葡萄状/皮壳状。遇HCl分解但不起泡！",
        "key_identifiers": ["遇HCl不起泡(≠孔雀石)", "无可见晶体", "亮蓝绿色", "条痕白色-浅蓝绿"],
        "source": "梁湉(2022)中国矿业大学",
        "tags": ["ore", "thesis_lty2022"]
    },
    {
        "name_zh": "石榴子石",
        "name_en": "Garnet (Almandine)",
        "formula": "Fe₃Al₂(SiO₄)₃",
        "mineral_class": "silicate",
        "subclass": "nesosilicate",
        "hardness_min": 6.5,
        "hardness_max": 7.5,
        "hardness_reliability": "high",
        "streak": "white",
        "luster": "vitreous to resinous",
        "cleavage": "none to indistinct",
        "fracture": "conchoidal to uneven",
        "specific_gravity_min": 3.6,
        "specific_gravity_max": 4.3,
        "crystal_system": "isometric (cubic)",
        "crystal_habit": ["rhombic dodecahedron", "trapezohedron", "massive", "granular"],
        "color_typical": ["deep red", "brownish red"],
        "color_varieties": ["red", "orange", "green", "yellow", "black"],
        "transparency": ["transparent", "opaque"],
        "reaction_to_hcl": "none",
        "magnetism": "antiferromagnetic below 7.5K",
        "fluorescence": "none",
        "occurrence": ["metamorphic (schist, gneiss)", "contact metamorphic (skarn)", "placer"],
        "typical_paragenesis": ["staurolite", "kyanite", "andalusite", "biotite", "muscovite"],
        "visual_features": ["deep red", "rhombic dodecahedron", "isometric", "vitreous", "resinous"],
        "rarity": 2,
        "description_zh": "石榴子石族-铁铝榴石(Almandine)最常见。等轴晶系菱形十二面体+深红-棕红色+无解理。变质岩指示矿物。",
        "key_identifiers": ["菱形十二面体晶形", "深红-棕红色", "无解理", "高硬度6.5-7.5", "与十字石+蓝晶石共生"],
        "source": "梁湉(2022)中国矿业大学",
        "tags": ["ore", "thesis_lty2022"]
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
                print(f"  [+] {m['name_zh']} ({m['name_en']})")
            elif result.modified_count > 0:
                updated += 1
                print(f"  [U] {m['name_zh']} ({m['name_en']})")
            else:
                skipped += 1
                print(f"  [=] {m['name_zh']} ({m['name_en']})")
        except Exception as e:
            print(f"  [!] {m['name_zh']} 导入失败: {e}")

    total = col.count_documents({})
    print(f"\n导入完成: 新增 {inserted} | 更新 {updated} | 跳过 {skipped}")
    print(f"minerals 集合现有 {total} 条记录")


if __name__ == "__main__":
    reset = "--reset" in sys.argv
    seed(reset)
