TYPES = {
    "HAS_SYMPTOM": "Symptom",
    "TREATED_WITH": "Drug",
    "RECOMMENDS_EXAM": "Examination",
    "VISIT_DEPARTMENT": "Department",
    "HAS_COMPLICATION": "Disease",
    "COMORBID_WITH": "Disease",
}
LABELS = ["Disease", "Symptom", "Drug", "Examination", "Department"]
ZH = ["症状", "药物", "检查", "科室", "并发症", "共病"]
ALIASES = {
    "高血压病": "高血压",
    "高血压症": "高血压",
    "乙型肝炎": "乙肝",
    "乙型病毒性肝炎": "乙肝",
    "乙肝大三阳": "大三阳",
    "乙肝小三阳": "小三阳",
    "头疼": "头痛",
    "头昏": "头晕",
    "肝功": "肝功能",
    "血糖检测": "血糖",
    "肝功能检查": "肝功能",
    "肝功检查": "肝功能",
    "血压测量": "血压",
    "测量血压": "血压",
    "乙肝五项": "乙肝两对半",
    "肾功能检查": "肾功能",
    "乙肝DNA": "乙肝病毒DNA",
    "心电图检查": "心电图",
    "B超检查": "B超",
    "乙肝病毒DNA检测": "乙肝病毒DNA",
    "彩超检查": "彩超",
}


def norm(x):
    return ALIASES.get(x.strip(), x.strip())


def triple(h, r, t):
    h, t = norm(h), norm(t)
    if r == "COMORBID_WITH" and t < h:
        h, t = t, h
    return (h, r, t)
