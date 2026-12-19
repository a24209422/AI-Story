# ai_story

故事結構檢查器：先把故事寫成 JSON 結構檔，在 AI 動筆前用固定規則檢查，AI 提出的劇情要經作者同意才放行。程式本身不呼叫 LLM，需要 LLM 的步驟都是產生 prompt，由你貼給任何 LLM，再匯入回覆。生成大綱、幕綱是下一步，尚未實作。

| 步驟 | 指令 | 做什麼 |
|---|---|---|
| 1 | `decide` | 記下作者原話並編號（`d-1`…），「作者」節點與作者同意都引用這些代號 |
| 2 | `prompt`／`import` | 請 LLM 寫或修正結構檔，匯入時跑 lint |
| 3 | `lint` | 用固定規則檢查秘密、死亡、伏筆、因果順序，同樣的輸入永遠得到同樣的結果 |
| 4 | `review-prompt`／`review-import` | 固定規則判斷不了的劇情問題，出題給 LLM，核對回答後存成答案檔 |
| 5 | `lint --gate` | 生成大綱前的閘門：AI 提案未同意、劇情檢查沒問完，都算錯誤 |

同一套 lint 也包成 HTTP API，規則只有一份。

## 文件

| 文件 | 內容 |
|---|---|
| [產品提案](docs/proposal.md) | 客群、差異化、範圍取捨、上市與驗證計畫 |
| [成果展示](docs/demo.md)、[影片](docs/demo/demo.mp4) | 截圖與操作步驟；影片 4 分 19 秒，無聲、有字幕 |
| [資安紀錄](docs/security-record.md) | 四項資安風險的防護、驗證方式與實際結果 |
| [AI 使用紀錄](docs/ai-usage-record.md) | 代表性的提示詞、AI 出錯的例子與修正方式 |
| 設計規格 | [結構檔與 lint 規則](docs/superpowers/specs/2026-12-15-plan-json-design.md)、[API](docs/superpowers/specs/2026-12-15-api-design.md)、[半自動填寫](docs/superpowers/specs/2026-12-17-semi-auto-fill-design.md)、[劇情語意檢查](docs/superpowers/specs/2026-12-17-plot-review-design.md)、[自動填寫循環（未實作）](docs/superpowers/specs/2026-12-15-fill-loop-design.md)；實作計畫在 `docs/superpowers/plans/` |

## 快速開始

需要 Python 3.11 以上。

```
pip install -e ".[dev]"
ai-story lint examples/fog-harbor/vol1.json
python -m pytest
```

範例應該印出第 3 章一條 `PLAN005` 警告（推導帶新選擇，需要作者同意）、一條「待核對」（LLM 認為原因節點沒交代通行證怎麼幫到阿禾），最後一行 `錯誤 0、警告 1、已接受 0、待核對 1`。加 `--gate` 時 `PLAN005` 變成錯誤，結束碼 1。

`examples/` 的兩個原創範例（`fog-harbor`、`qingdeng`）都附答案檔 `vol1.review.json`，是 Claude Sonnet 5.5 實際回答題目後匯入的；題目與原始回覆在 [docs/demo/review/](docs/demo/review/)。API 的測試（`tests/api/`）要先裝 `api` extra，沒裝時整組略過。

## API

流程：建立作品 → 記作者決定 → 上傳結構檔 → lint 擋下未同意的 AI 提案 → 作者同意 → lint 通過 → 查詢結果。

```
pip install -e ".[api,dev]"
python -m ai_story.api.seed
uvicorn ai_story.api.main:createApp --factory
```

- `seed` 建立「作者甲」「作者乙」兩個測試帳號，各印一次 token；資料庫只存雜湊，重跑會換新 token、舊的失效。
- 資料庫預設是 `ai_story.db`，可用環境變數 `AI_STORY_DB` 改路徑。
- 開 `http://127.0.0.1:8000/docs`，按 Authorize 貼上作者甲的 token。

### 資料模型

SQLite，透過 SQLAlchemy ORM 存取（`ai_story/api/models.py`）。

```
users 1 ── * works 1 ── * decisions
                   1 ── * volumes 1 ── * lint_runs
```

| 表 | 主要欄位 | 限制與用途 |
|---|---|---|
| `users` | `name`、`token_hash` | `token_hash` 唯一，只存 token 的 SHA-256 |
| `works` | `owner_id`、`title`、`world`（JSON 設定庫）、`next_decision_id` | 一部作品屬於一位作者；`next_decision_id` 發決定代號，只增不減 |
| `decisions` | `work_id`、`code`（`d-N`）、`text`（作者原話）、`date`、`accepts`、`idempotency_key`、`request_hash` | (`work_id`, `code`) 唯一；(`work_id`, `idempotency_key`) 唯一，重送不會記兩條 |
| `volumes` | `work_id`、`number`（卷號）、`plan`（JSON 結構檔）、`version` | (`work_id`, `number`) 唯一；上傳或同意節點時 `version` 加 1 |
| `lint_runs` | `volume_id`、`volume_version`、`gate`、`errors`、`warnings`、`accepted`、`result` | 記下檢查時的卷版本；卷、設定庫或決定改過後，作品摘要標 `stale` |

- `id` 都是伺服器產生的 UUID，避免被逐號猜到別人的作品。
- 結構檔與設定庫存成 JSON 欄位：結構隨規則演進，不必每改一個欄位就改資料表。

### 驗證、錯誤與分層

**資料驗證**（寫入前擋下）：

1. 請求本文：Pydantic 檢查型別與長度。
2. 結構檔：JSON Schema 驗證，回 422 並列出前 10 個錯誤；設定庫每一項要有 `id`、不支援 `base`。
3. 業務規則：決定只能接受可接受的警告代號；同意節點時，節點不存在回 404，不需要同意、已同意過或各卷節點代號重複回 409。
4. 上傳大小：上限 1 MB，超過回 413。

**錯誤格式**：一律是 `{"error": {"code", "message", "details"}}`（`errors.py`），FastAPI 預設的 422 也轉成這個格式。未預期的例外回 500 與請求編號，完整例外只寫進伺服器日誌。同意節點的多筆改動在同一個交易裡，中途失敗就全部不改。

| 層 | 位置 | 負責 |
|---|---|---|
| router | `ai_story/api/routers/` | 只處理 HTTP：解析參數、回狀態碼 |
| 權限 | `auth.py`、`ownership.py` | token 換成使用者；每個路徑都經過 `getOwnedWork`，不是自己的作品回 404 |
| service | `ai_story/api/services/` | 業務規則：記決定（含冪等）、跑 lint、同意節點與連帶放行 |
| lint 核心 | `ai_story/`（不依賴 FastAPI） | 指令與 API 共用；改規則只動這裡，兩邊同時生效 |

每一層都有自動測試（`tests/`、`tests/api/`）。

### 正常與異常操作

2026-12-17 在本機（Python 3.13.1）啟動 uvicorn，逐一送出下列請求，實際結果都符合預期。

| 步驟 | 請求 | 結果 |
|---|---|---|
| 1 | `POST /works`，本文 `{"title": "霧港帳本", "world": <examples/fog-harbor/world.json 的內容>}` | 201，回應的 `id` 以下稱 workId |
| 2 | `POST /works/{workId}/decisions` 三次，`text` 依序是 `examples/fog-harbor/decisions.json` 的三條原話 | 201，代號 `d-1`、`d-2`、`d-3` |
| 3 | `PUT /works/{workId}/volumes/1`，本文是 `examples/fog-harbor/vol1.json` 整份 | 201，`version` 是 1 |
| 4 | `POST /works/{workId}/volumes/1/lint`，本文 `{"gate": true}` | 201，`errors` 是 1：第 3 章 `n-3` 的 `PLAN005`（推導帶新選擇，未經作者同意） |
| 5 | `POST /works/{workId}/volumes/1/nodes/n-3/approve`，本文 `{"text": "第三章沈青把通行證給阿禾，我同意"}` | 200，`decision.id` 是 `d-4`，`node.approved` 是 true |
| 6 | 再做一次步驟 4 | 201，`errors` 是 0 |
| 7 | `GET /works/{workId}/volumes/1/lint-runs` | 200，兩筆紀錄，新的在前 |

| 異常操作 | 結果 |
|---|---|
| 換成作者乙的 token，`GET /works/{workId}`（作者甲的作品） | 404 `not_found`，除了請求編號，和作品不存在時的回應相同 |
| 上傳卷之前刪掉某一章的 `basis` | 422 `validation_failed`，`details` 是 `chapters/0: 'basis' is a required property`；之後讀那一卷是 404，沒有寫入 |
| 步驟 2 帶 `Idempotency-Key: demo-1` 標頭送兩次相同內容 | 第一次 201、第二次 200，代號相同，決定只多一條 |
| 同一個 `Idempotency-Key` 改內容再送 | 409 `conflict` |
| 不帶 token | 401 `unauthorized`（以 `GET /works/{workId}` 測試） |

## 指令

### lint：檢查結構檔

```
ai-story lint vol2.json [--prior vol1.json ...] [--gate] [--format text|json]
```

- `--prior`：前面幾卷，只當背景（秘密、死亡、伏筆、節點代號），它們本身的問題不報。
- `--gate`：生成大綱前的閘門，`PLAN005`（AI 提案未同意）與 `SEM000`（劇情檢查沒問過或答案已失效）也算錯誤。
- `--format json`：給程式讀的輸出。
- 結束碼：`0` 沒有錯誤（可以有警告）；`1` 有錯誤，包括格式錯誤 `PLAN001`；`2` 讀檔失敗（檔案不存在、JSON/YAML 壞掉、前面幾卷或決定紀錄格式不對、`world.yaml` 有 `base:`）。

### decide：記錄作者決定

```
ai-story decide "作者原話" [--accept PLAN010@n-4 ...] [--file decisions.json]
```

印出新的決定代號（例如 `d-4`）。`--accept` 接受作者確認是故意的警告，只限 `PLAN010`～`PLAN012`、`PLAN020`、`PLAN021`、`PLAN040`、`PLAN041`、`SEM001`、`SEM002`。

### prompt／import：半自動請 LLM 填結構檔

```
ai-story prompt vol1.json [--prior vol0.json ...] [--chapters N] [-o prompt.md]
ai-story import reply.txt vol1.json [--prior vol0.json ...]
```

1. 先用 `decide` 記下想法；同一個資料夾要有 `world.yaml`。
2. `prompt` 產生 prompt：結構檔不存在時請 LLM 寫第一版，有錯誤時請它修正，沒有錯誤時請它補完或修改。
3. 把 prompt 貼給 LLM，整段回覆存成 `reply.txt`（前後有說明文字沒關係）。
4. `import` 匯入並跑 lint，還有錯誤就回到第 2 步。

匯入時的保護：

- `schema`、`world`、`decisions` 由程式填，LLM 改不到要讀哪個檔案。
- 改到或刪掉作者定案的節點（來源是作者，或已經同意），整份不寫入。和上次匯入一字不差的節點視為作者還沒審，LLM 下一輪可以改；作者改過才鎖住。
- LLM 自己標成已同意的節點，`approved` 會改回 `false`。
- 寫入前把原本的結構檔和原始回覆備份到 `vol1.fill/<時間>/`。

限制：LLM 把自己編的事標成「作者」並引用某條決定，程式擋不住，審結構檔時要自己確認；作者同意某個節點卻沒改任何字，下一輪 LLM 仍可以改它，要鎖住就改一個字，或用同意流程把決定代號加進 `refs`。

### review-prompt／review-import：劇情語意檢查

lint 只看欄位，不判斷劇情合不合理。語意檢查出劇情判斷題給 LLM，每題只問一件事、只附相關的兩三個節點。

```
ai-story review-prompt vol1.json [--prior vol0.json ...] [-o review.md]
ai-story review-import review-reply.txt vol1.json [--prior vol0.json ...]
```

1. 先讓 `lint` 沒有錯誤，結構檔有錯誤時不出題。
2. `review-prompt` 產生題目，一份最多 10 題。
3. 把 prompt 貼給 LLM，整段回覆存成 `review-reply.txt`。
4. `review-import` 核對並匯入，印出收下幾題、作廢幾題與原因；作廢的題目下次會再問。
5. 再跑 `lint`，一併列出語意檢查的結果。還有沒問的題目就回到第 2 步。

| 代號 | 問什麼 | 附上的資料 |
|---|---|---|
| `SEM001` 解法太方便 | 每個 `resolutions`：角色用 `means` 解決困境時，手上是否有更直接、沒被阻斷的辦法 | 解決困境的節點、`setup_ref` 指向的鋪墊節點、程式從前面章節整理出的候選手段（物品、能力、角色已知的秘密、在場的人；不含死者與失去的物品） |
| `SEM002` 選擇撐不住 | 每個 `choices`：原因節點加上角色當時知道的事，撐不撐得起這個選擇 | 做選擇的節點、`cause_ref` 指向的原因節點、`knows` 裡的秘密 |

- `SEM001`、`SEM002` 是警告；劇情判斷沒有標準答案，作者確認是故意的，可以用 `decide --accept SEM001@n-5` 接受。
- `SEM000`：題目還沒問過或答案已失效。平常是警告，`--gate` 時是錯誤，不能接受，只能把題目問完。
- **待核對**：LLM 答「附上的資料不夠判斷」。不算警告也不擋閘門，lint 會列出缺了什麼；通常是 `summary` 寫得太簡略。
- LLM 的判斷要附逐字引用；引用對不上附上的資料，或提到沒附上的代號，整題作廢。
- 答案存在 `vol1.review.json`，原始回覆備份在 `vol1.review/<時間>/`。lint 只讀答案檔，同一份結構檔與答案檔，結果永遠相同。
- 改過附上的節點（例如 `summary`），該題答案就失效、報 `SEM000`；只改 `basis` 或同意節點不會失效。
- `review-prompt`、`review-import`、`lint` 的 `--prior` 要和出題時相同，不同就報錯（結束碼 2）；要換前面幾卷，刪掉答案檔重問。

限制：判斷取決於 `summary` 寫得多細，一行摘要常常只能答「待核對」；API 的 lint 不跑語意檢查，閘門也不要求問過；「作者」節點是否真的出自引用的決定，語意檢查也不問。

## 哪些真的可用、哪些是模擬

| 項目 | 狀態 |
|---|---|
| lint 規則、作者決定、同意節點（含連帶放行）、跨卷檢查 | 可用，指令與 API 共用同一份規則 |
| API、SQLite 資料庫、資安防護 | 可用，見[資安紀錄](docs/security-record.md) |
| 帳號 | 模擬：只有 seed 建立的兩個測試帳號，沒有註冊、登入與密碼 |
| 結構檔的來源 | 半自動，只有指令、沒有 API 端點；可用且有自動測試，已用 Claude 的回覆實際跑過一輪（[成果展示](docs/demo.md)第 4 段）。API 要上傳事先準備好的結構檔，例如 `examples/` 的範例 |
| 劇情語意檢查 | 只有指令，可用且有自動測試；範例的答案檔是 Claude Sonnet 5.5 實際回答的。API 不跑 |
| 程式自動呼叫 LLM、lint 有錯誤時自動退回重寫、生成大綱與幕綱 | 尚未實作，是下一步；半自動版的 prompt 與匯入保護可以沿用 |

API 的已知限制：沒有速率限制；token 不會過期也不能撤銷；同一部作品同時送多個寫入請求沒有加鎖；SQLite 只適合單機展示。

## 來源與本次貢獻

本次初試製作（看到題目後才設計與實作）：

- lint 核心：結構檔格式、15 條規則、`lint`／`decide` 指令（commit `46bcfeb`～`0134755`）。為什麼改成「先寫結構檔、再用固定規則檢查」，見 [AI 使用紀錄](docs/ai-usage-record.md)第 3 段。
- API、資料模型、身分驗證、資安防護與測試、資安紀錄、本 README 的驗收紀錄（commit `1e56f71` 之後），以及為了 API 對 lint 核心做的拆分（`buildProject`、`parseWorld` 等，指令行為不變）。
- `prompt`／`import`（commit `3026f8f`）與 `review-prompt`／`review-import`（commit `0046811`～`274d3c4`）。

參考了既有個人作品 AI_Novel_Writing 的欄位與列舉值、`world.yaml` 格式，以及劇情語意檢查的判斷規則；程式碼不共用，ai_story 不 import 它。

**AI 的角色**：用 Claude Code 開發。作者提出需求與取捨，AI 起草設計規格與實作計畫，作者審閱後定案；AI 依計畫分段實作程式與測試，每段完成後跑完整測試並審查，作者驗收。
