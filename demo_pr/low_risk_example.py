"""展示用的安全小型修改。"""


def display_name(name: str) -> str:
    """移除前後空白，保留使用者原始大小寫。"""
    return name.strip()
