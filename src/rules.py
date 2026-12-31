"""词典 + 局部触发词基线。词典只提供术语，不提供事实。"""

import re
import time

from src.extract import clean
from src.prepare import read, save
from src.schema import TYPES

TERMS = {
    "Disease": """乙肝 乙型肝炎 乙肝病毒携带者 大三阳 小三阳 丙肝 肝炎 肝病 慢性肝炎 病毒性肝炎 脂肪肝 酒精肝 肝硬化 肝癌 肝衰竭 肝损伤 胃炎 慢性胃炎 浅表性胃炎 萎缩性胃炎 胃溃疡 胃癌 十二指肠溃疡 消化性溃疡 胃病 肠炎 结肠炎 食管炎 胃食管反流 消化不良 幽门螺杆菌感染 胆囊炎 胆结石 胰腺炎 高血压 高血压病 冠心病 糖尿病 高血脂 高脂血症 高血糖 低血糖 低血压 脑血栓 心肌梗死 心肌梗塞 心力衰竭 心衰 心律失常 心脏病 心绞痛 脑梗死 脑梗塞 脑卒中 中风 脑出血 动脉硬化 动脉粥样硬化 糖尿病肾病 糖尿病足 视网膜病变 肾病 肾炎 肾结石 尿毒症 肾功能不全 肾衰竭 肾功能衰竭 尿路感染 癫痫 脑膜炎 脑炎 偏头痛 脑瘫 神经衰弱 帕金森病 老年痴呆 焦虑症 抑郁症 贫血 白血病 甲亢 甲减 痛风 感冒 流感 肺炎 支气管炎 哮喘 肺结核 咽炎 鼻炎 风湿病 关节炎 颈椎病 腰椎间盘突出""",
    "Symptom": """发热 发烧 头痛 头疼 头晕 头昏 眩晕 头胀 眼花 耳鸣 视物模糊 视力下降 失眠 多梦 恶心 呕吐 干呕 气短 心悸 心慌 胸闷 胸痛 咳嗽 咳痰 流鼻涕 乏力 疲劳 无力 昏迷 晕厥 抽搐 抽动 口吐白沫 意识丧失 意识障碍 四肢抽搐 全身抽搐 四肢僵硬 牙关紧闭 腹痛 腹胀 胃痛 胃胀 胃酸 反酸 嗳气 早饱 烧心 打嗝 食欲不振 食欲减退 消瘦 腹泻 便秘 黑便 便血 口干 口渴 口苦 口臭 多饮 多食 多尿 尿频 尿急 尿痛 血尿 蛋白尿 尿少 水肿 浮肿 黄疸 腹水 肝区疼痛 肝区不适 蜘蛛痣 肝掌 腰痛 关节痛 疼痛 麻木""",
    "Drug": """阿司匹林 阿莫西林 克拉霉素 甲硝唑 奥美拉唑 兰索拉唑 雷贝拉唑 泮托拉唑 吗丁啉 多潘立酮 西咪替丁 胶体果胶铋 达喜 斯达舒 三九胃泰 硝苯地平 氨氯地平 卡托普利 依那普利 缬沙坦 厄贝沙坦 氯沙坦 美托洛尔 贝那普利 施慧达 氢氯噻嗪 复方降压片 胰岛素 二甲双胍 格列美脲 阿卡波糖 格列齐特 格列本脲 瑞格列奈 恩替卡韦 替诺福韦 拉米夫定 阿德福韦酯 干扰素 利巴韦林 护肝片 水飞蓟宾 谷胱甘肽 卡马西平 丙戊酸钠 苯妥英钠 苯巴比妥 左乙拉西坦 奥卡西平 德巴金 布洛芬 对乙酰氨基酚 青霉素 阿奇霉素 维生素C""",
    "Examination": """肝功能 肝功 肾功能 肝功能检查 乙肝两对半 乙肝五项 两对半 HBV-DNA HBVDNA 乙肝病毒DNA 病毒量 转氨酶 谷丙转氨酶 谷草转氨酶 胆红素 白蛋白 表面抗原 表面抗体 核心抗体 肝活检 B超 彩超 腹部B超 肝脏B超 肝胆彩超 心电图 心脏彩超 血压 动态血压 血糖 空腹血糖 餐后血糖 糖化血红蛋白 血脂 血常规 尿常规 尿酸 血常规 肌酐 尿蛋白 血小板 胃镜 肠镜 呼气试验 CT 核磁共振 磁共振 脑电图 头颅CT MRI 胸片 X线""",
    "Department": """内科 外科 消化内科 消化科 心血管内科 心内科 神经内科 神经科 神经外科 内分泌科 内分泌内科 肝病科 感染科 传染科 肾内科 肾病科 呼吸内科 心血管科 儿科 泌尿外科 眼科 中医科 急诊科 骨科 口腔科 皮肤科 妇科""",
}
INDEX = {word: label for label, words in TERMS.items() for word in words.split()}
PAT = re.compile("|".join(map(re.escape, sorted(INDEX, key=len, reverse=True))))
CUES = [
    r"症状|表现|出现|引起|引来|伴有|导致|致使|伴发",
    r"服|使用|治疗|救治|用药|药物|如|建议|联合",
    r"检查|化验|复查|检测|监测|检验|复检|定期|测定|注意|正常",
    r"去|到|看|诊|挂",
    r"并发|继发|引起|导致|致使|引来|发展为",
    r"合并|共患|同时患|并存|伴有",
]
NEG = re.compile(
    r"禁止|停用|停止使用|不能|不可以|避免|不要|无须|不建议|没有|排除|不是|未见|是否|怀疑|疑似|未必"
)


def rule(x):
    start = time.perf_counter()
    a = x["a"]
    q = x["q"]
    ents = [[INDEX[m[0]], m[0]] for m in PAT.finditer(q + "。" + a)]
    diseases = list(dict.fromkeys(v for l, v in ents if l == "Disease"))
    edges = []
    for sentence in re.split("[。！？；\\n]", a):
        for match in PAT.finditer(sentence):
            t = match[0]
            before = sentence[: match.start()]
            heads = [
                m[0]
                for m in PAT.finditer(before)
                if INDEX[m[0]] == "Disease" and m[0] != t
            ]
            h = heads[-1] if heads else (diseases[0] if len(diseases) == 1 else "")
            if not h or t == h:
                continue
            for (r, typ), cue in zip(TYPES.items(), CUES):
                if INDEX[t] != typ or not re.search(
                    cue, before[-32:] + t + sentence[match.end() : match.end() + 5]
                ):
                    continue
                if NEG.search(before[-16:]):
                    continue
                if typ == "Disease" and not heads:
                    continue
                edges.append(
                    [h, r, t, sentence[max(0, match.start() - 32) : match.end() + 5]]
                )
    return dict(
        clean(x, dict(entities=ents, edges=edges)),
        seconds=time.perf_counter() - start,
        cost=0,
    )


if __name__ == "__main__":
    for part, xs in read("data/processed/dialogues.json").items():
        rows = list(map(rule, xs))
        save(f"data/processed/{part}_rule.json", rows)
        print(part, len(rows), sum(len(x["edges"]) for x in rows))
