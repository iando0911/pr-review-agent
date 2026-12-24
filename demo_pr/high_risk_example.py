"""不可部署：只作為 Bandit 安全展示範例。"""

import subprocess


def run_demo_command(untrusted_demo_input: str) -> None:
    """反例：不可信輸入搭配 shell=True，正式程式應改用參數列表。"""
    subprocess.run(untrusted_demo_input, shell=True, check=False)
