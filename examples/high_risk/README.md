# 高風險展示案例

情境：這是**虛構且不可部署**的安全反例。它沒有真實帳密、token 或連線資訊，僅用於展示 Bandit 對 `shell=True` 的偵測。

預期：Bandit 回報 B602（high severity），風險引擎的安全閘門會將結果至少標為 `HIGH`。

