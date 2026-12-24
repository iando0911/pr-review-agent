"""僅供 PR Agent 展示的品質反例，請勿在正式環境使用。"""


def normalize(value: str) -> str:
    try:
        unused_value = value.strip()
        return missing_normalizer(value)
    except:
        return ""
