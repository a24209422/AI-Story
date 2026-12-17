# 資安紀錄

結構檔檢查 API 的四項資安風險，依「風險 → 防護 → 驗證方式 → 實際結果」列出。驗證全部是自動測試，在 `tests/api/test_security.py`，用 `python -m pytest tests/api/test_security.py -v` 重跑。

實際結果的執行日期：2026-12-15 首次執行，2026-12-17 重跑，Python 3.13.1；`test_security.py` 8 個測試全部通過，全專案測試 298 個全部通過。

| 風險 | 防護 | 驗證方式 | 實際結果 |
|---|---|---|---|
| **越權存取**：作者乙讀或改作者甲的作品、卷、決定、lint 結果 | 所有路徑都先經過 `ownership.py` 的 `getOwnedWork`，用「id 且擁有者是自己」查詢；不是自己的和不存在的一樣回 404，不透露作品存在；對外 id 用 UUID，不能逐號猜 | `test_crossAccessEveryRoute`：作者乙對作者甲的作品打全部 10 個路徑（讀作品、改設定庫、記與列決定、上傳與讀卷、跑 lint、列與讀 lint 紀錄、同意節點），每個都要 404，打完後作者甲的作品、決定、卷、lint 紀錄完全沒變 | 通過。另做反向驗證：把 `getOwnedWork` 的擁有者條件拿掉，這個測試會失敗 |
| **輸入驗證與超大上傳**：壞掉的結構檔或超大內容拖垮服務、存進錯誤資料 | Pydantic 驗證請求；結構檔用 JSON Schema 驗證，錯誤列在 `details`；上傳上限 1 MB，在中介層就擋下，沒有 `Content-Length` 的分段上傳也邊讀邊數 | `test_oversizedBodyIs413`、`test_oversizedStreamIs413`：超過 1 MB 回 413；`test_volumes.py` 的 `test_schemaErrorIs422`、`test_nonObjectBodyIs422`、`test_brokenJsonIs422`：格式錯誤回 422，且之後讀那一卷是 404（沒寫入） | 通過 |
| **SQL Injection** | 只透過 SQLAlchemy ORM 的參數化查詢存取資料庫，程式裡沒有拼接 SQL | `test_sqlInjectionStrings`：作品標題、決定原話、`Idempotency-Key` 都放 `'; DROP TABLE works; --`，全部原樣存取；之後再建立與讀取作品都正常 | 通過 |
| **敏感資訊外洩**：token、程式內部訊息、稿件內容出現在回應或日誌 | 資料庫只存 token 的 SHA-256 雜湊，token 只在執行 seed 時印一次；500 回固定訊息與請求編號，完整例外只寫伺服器日誌；請求日誌只記請求編號、方法、路徑、狀態碼、使用者 id、耗時 | `test_internalErrorHidesDetails`：讓 lint 丟出含「內部祕密細節」的例外，回應是 500 `internal_error`、有 `request_id`，不含例外訊息與 Traceback；`test_logsHaveNoSecrets`：擷取日誌，有該請求的方法、路徑、狀態碼，但找不到 token 與決定原話；`test_seed.py` 的 `test_seedStoresOnlyHashes`：資料庫檔案的位元組裡找不到 token 原文 | 通過。另做反向驗證：讓 500 回應帶例外訊息、讓日誌記標頭，對應的測試都會失敗。資料庫例外的 SQL 參數不寫進日誌（`hide_parameters`），由 `test_databaseErrorsHideParameters` 驗證 |

## 已知限制

- 沒有速率限制：token 被猜測或濫用時擋不住。
- token 不會過期，也沒有撤銷的 API；只能重跑 seed 換掉測試帳號的 token。
- 同一部作品同時送出多個寫入請求（例如同時新增決定、同時同意節點）沒有加鎖：可能回 500，或後寫的蓋掉先寫的。展示時一次送一個請求即可。
- SQLite 只適合單機展示，不適合多台伺服器同時寫入。
- 沒有註冊、登入與密碼，帳號只有 seed 建立的兩個測試帳號。
