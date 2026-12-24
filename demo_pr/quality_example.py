"""PR 測試用虛構品質問題；不供正式使用。"""


def normalize(value: str) -> str:
    try:
        unused_value = value.strip()
        return missing_normalizer(value)
    except:
        return ""
