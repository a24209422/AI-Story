# ai_story

先寫 JSON 的故事結構檔，用固定規則檢查，通過後才生成大綱、幕綱。lint 不呼叫 LLM，同樣的輸入永遠得到同樣的結果。

設計規格：[docs/superpowers/specs/2026-12-15-plan-json-design.md](docs/superpowers/specs/2026-12-15-plan-json-design.md)

## 安裝

需要 Python 3.11 以上。

```
pip install -e .[dev]
```

## 指令

### 檢查結構檔

```
ai-story lint vol2.json [--prior vol1.json ...] [--gate] [--format text|json]
```

- `--prior`：前面幾卷，只當背景（秘密、死亡、伏筆、節點代號），它們本身的問題不報。
- `--gate`：生成大綱前的閘門，AI 提案未同意（`PLAN005`）也算錯誤。
- `--format json`：給程式讀的輸出。

結束碼：

| 結束碼 | 意思 |
|---|---|
| 0 | 沒有錯誤（可以有警告） |
| 1 | 有錯誤，包括格式錯誤 `PLAN001` |
| 2 | 讀檔失敗：檔案不存在、JSON/YAML 壞掉、前面幾卷或決定紀錄格式不對、`world.yaml` 有 `base:` |

### 記錄作者決定

```
ai-story decide "作者原話" [--accept PLAN010@n-4 ...] [--file decisions.json]
```

印出新的決定代號（例如 `d-4`）。`--accept` 用來接受作者確認是故意的警告，只能接受 `PLAN010`、`PLAN011`、`PLAN012`、`PLAN020`、`PLAN021`、`PLAN040`、`PLAN041`。

## 範例

`examples/fog-harbor/` 是規格第 7 節的原創範例：

```
ai-story lint examples/fog-harbor/vol1.json
```

應該看到第 3 章 `PLAN005` 一條警告（推導帶新選擇，需要作者同意），最後一行 `錯誤 0、警告 1、已接受 0`。加 `--gate` 時同一條變成錯誤，結束碼 1。

## API

把 lint 包成 HTTP API：建立作品 → 記作者決定 → 上傳結構檔 → lint 擋下未同意的 AI 提案 → 作者同意 → lint 通過 → 查詢結果。設計規格：[docs/superpowers/specs/2026-12-15-api-design.md](docs/superpowers/specs/2026-12-15-api-design.md)；資安紀錄：[docs/security-record.md](docs/security-record.md)。

### 安裝與啟動

```
pip install -e .[api,dev]
python -m ai_story.api.seed
uvicorn ai_story.api.main:createApp --factory
```

- `seed` 建立「作者甲」「作者乙」兩個測試帳號，在終端機各印一行 token。token 只印這一次，資料庫只存雜湊；重跑 seed 會換新 token，舊的失效。
- 資料庫檔案預設是 `ai_story.db`，可用環境變數 `AI_STORY_DB` 改路徑。
- 開 `http://127.0.0.1:8000/docs`，按右上角 Authorize，貼上作者甲的 token。

### 正常操作

| 步驟 | 請求 | 預期結果 |
|---|---|---|
| 1 | `POST /works`，本文 `{"title": "霧港帳本", "world": <examples/fog-harbor/world.json 的內容>}` | 201，記下回應的 `id`（以下稱 workId） |
| 2 | `POST /works/{workId}/decisions` 三次，`text` 依序是 `examples/fog-harbor/decisions.json` 的三條原話 | 201，代號依序 `d-1`、`d-2`、`d-3` |
| 3 | `PUT /works/{workId}/volumes/1`，本文貼上 `examples/fog-harbor/vol1.json` 整份 | 201，`version` 是 1 |
| 4 | `POST /works/{workId}/volumes/1/lint`，本文 `{"gate": true}` | 201，`result.errors` 是 1，那一條是第 3 章 `n-3` 的 `PLAN005`（AI 提案未經作者同意） |
| 5 | `POST /works/{workId}/volumes/1/nodes/n-3/approve`，本文 `{"text": "第三章沈青把通行證給阿禾，我同意"}` | 200，`decision.id` 是 `d-4`，`node.approved` 是 true |
| 6 | 再做一次步驟 4 | 201，`result.errors` 是 0 |
| 7 | `GET /works/{workId}/volumes/1/lint-runs` | 200，兩筆紀錄，新的在前 |

### 異常操作

| 操作 | 預期結果 |
|---|---|
| Authorize 換成作者乙的 token，`GET /works/{workId}`（作者甲的作品） | 404 `not_found`，和作品不存在時的回應完全相同 |
| 步驟 3 上傳前刪掉某一章的 `basis` | 422 `validation_failed`，`details` 列出缺的欄位 |
| 步驟 2 帶 `Idempotency-Key: demo-1` 標頭送兩次相同內容 | 第一次 201、第二次 200 且內容相同；決定只多一條 |
| 同一個 `Idempotency-Key` 改內容再送 | 409 `conflict` |
| 不帶 token 打任何路徑 | 401 `unauthorized` |

## 測試

```
python -m pytest
```

API 的測試（`tests/api/`）需要先裝 `api` extra；沒裝時整組略過，其餘測試照跑。
