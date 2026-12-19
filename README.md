# ai_story

先寫 JSON 的故事結構檔，用固定規則檢查，AI 提出的劇情要經過作者同意才能放行。lint 不呼叫 LLM，同樣的輸入永遠得到同樣的結果。固定規則判斷不了的劇情問題，交給 LLM 劇情檢查：程式出題，作者貼給 LLM，程式核對回答後存成答案檔（見下方「劇情語意檢查」）。通過檢查後生成大綱、幕綱是下一步，目前尚未實作。

設計規格：[docs/superpowers/specs/2026-12-15-plan-json-design.md](docs/superpowers/specs/2026-12-15-plan-json-design.md)

產品提案（客群、差異化、範圍取捨、上市與驗證計畫）：[docs/proposal.md](docs/proposal.md)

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
- `--gate`：生成大綱前的閘門，AI 提案未同意（`PLAN005`）、劇情語意檢查還沒問過或答案已失效（`SEM000`）也算錯誤。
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

印出新的決定代號（例如 `d-4`）。`--accept` 用來接受作者確認是故意的警告，只能接受 `PLAN010`、`PLAN011`、`PLAN012`、`PLAN020`、`PLAN021`、`PLAN040`、`PLAN041`，以及劇情語意檢查的 `SEM001`、`SEM002`。

### 半自動請 LLM 填結構檔

程式不呼叫 LLM：產生 prompt，由你貼給任何 LLM，再把回覆匯入。設計規格：[docs/superpowers/specs/2026-12-17-semi-auto-fill-design.md](docs/superpowers/specs/2026-12-17-semi-auto-fill-design.md)。

```
ai-story prompt vol1.json [--prior vol0.json ...] [--chapters N] [-o prompt.md]
ai-story import reply.txt vol1.json [--prior vol0.json ...]
```

1. 先用 `ai-story decide` 記下想法，同一個資料夾要有 `world.yaml`。
2. `prompt`：產生 prompt。結構檔還不存在時請 LLM 寫第一版；已存在且有錯誤時請它修正這些錯誤；沒有錯誤時請它補完或修改。
3. 把 prompt 貼給 LLM，把整段回覆存成 `reply.txt`（前後有說明文字沒關係）。
4. `import`：匯入並跑 lint。還有錯誤就回到第 2 步。

匯入時的保護：

- `schema`、`world`、`decisions` 由程式填，LLM 改不到要讀哪個檔案。
- 改到或刪掉作者定案的節點（來源是作者的，或已經同意的），整份不寫入。和上一次匯入時一字不差的節點視為作者還沒審過，不算定案，LLM 下一輪可以修正；作者改過的才會鎖住。
- LLM 自己把需要同意的節點標成已同意，`approved` 會被改回 `false`。
- 寫入前把原本的結構檔和 LLM 的原始回覆存到 `vol1.fill/<時間>/`。

限制：

- LLM 把自己編的事標成「作者」並引用某條決定，程式擋不住（lint 不判斷文字內容）；審結構檔時要確認「作者」節點真的出自引用的那條決定。
- 作者看過、同意某個節點卻沒有改任何字，下一輪 LLM 仍可以改它。要鎖住就改一個字，或用同意流程把決定代號加進 `refs`。

### 劇情語意檢查

lint 只看欄位，不判斷劇情合不合理。語意檢查把兩種劇情判斷題交給 LLM：每題只問一件具體的事、只附相關的兩三個節點，程式核對回答後存成答案檔，lint 再依答案檔報結果。程式不呼叫 LLM，和半自動填寫一樣由你貼給 LLM。設計規格：[docs/superpowers/specs/2026-12-17-plot-review-design.md](docs/superpowers/specs/2026-12-17-plot-review-design.md)。

```
ai-story review-prompt vol1.json [--prior vol0.json ...] [-o review.md]
ai-story review-import review-reply.txt vol1.json [--prior vol0.json ...]
```

1. `ai-story lint vol1.json`：還有錯誤就先修，結構檔有錯誤時不出題。
2. `review-prompt`：產生題目，一份最多 10 題。
3. 把 prompt 貼給 LLM，把整段回覆存成 `review-reply.txt`。
4. `review-import`：核對並匯入，印出收下幾題、作廢幾題與作廢原因。作廢的題目下次 `review-prompt` 會再問。
5. `ai-story lint vol1.json`：一併列出語意檢查的結果。還有沒問的題目就回到第 2 步。

兩種題型：

| 代號 | 問什麼 | 附上的資料 |
|---|---|---|
| `SEM001` 解法太方便 | 每個 `resolutions`：角色用 `means` 解決困境的當下，手上是否有更直接、卻沒有被阻斷的辦法 | 解決困境的節點、`setup_ref` 指向的鋪墊節點，以及程式從前面章節整理出的候選手段（物品、能力、角色已知的秘密、在場的人；死亡的人與失去的物品不算） |
| `SEM002` 選擇撐不住 | 每個 `choices`：憑原因節點加上角色當時知道的事，撐不撐得起這個選擇 | 做選擇的節點、`cause_ref` 指向的原因節點、`knows` 裡的秘密 |

結果怎麼讀：

- `SEM001`、`SEM002` 是警告。劇情判斷沒有標準答案，作者確認是故意的，可以用 `ai-story decide --accept SEM001@n-5` 接受。
- `SEM000`：題目還沒問過，或答案已失效。平常是警告，`--gate` 時是錯誤，不能接受，只能把題目問完。
- **待核對**：LLM 答「附上的資料不夠判斷」。不算警告也不擋閘門，lint 會列出 LLM 說缺了什麼，讓作者自己看一眼；通常是 `summary` 寫得太簡略。
- LLM 的判斷要附上逐字引用，引用對不上附上的資料、或提到沒附上的代號，整題作廢。

答案檔與重問：

- 答案存在結構檔旁邊的 `vol1.review.json`，原始回覆備份在 `vol1.review/<時間>/`。lint 只讀答案檔，同一份結構檔、同一份答案檔，結果永遠相同。
- 每題記著出題時附上的資料。改過附上的節點（例如改了 `summary`），那一題的答案就失效，報 `SEM000`，要重新問；只改 `basis` 或同意節點不會讓答案失效。
- `--prior` 要跟答案檔一致：`review-prompt`、`review-import`、`lint` 三個指令給的 `--prior` 要和當初出題時相同，不同就報錯（結束碼 2）。要換前面幾卷，刪掉答案檔重新問。

限制：

- 判斷取決於 `summary` 寫得多細。一行摘要常常只能答「待核對」。
- API 的 lint 不跑語意檢查，API 的閘門也不要求問過。API 若成為作者實際使用的入口，要另外做答案的儲存與上傳端點。
- 「作者」節點是不是真的出自引用的那條決定，語意檢查也不問（見上一節的限制）。

## 範例

`examples/fog-harbor/` 是規格第 7 節的原創範例：

```
ai-story lint examples/fog-harbor/vol1.json
```

應該看到第 3 章 `PLAN005` 一條警告（推導帶新選擇，需要作者同意）；「待核對」列出第 3 章的選擇，LLM 認為原因節點沒交代通行證怎麼幫到阿禾；最後一行 `錯誤 0、警告 1、已接受 0、待核對 1`。加 `--gate` 時 `PLAN005` 變成錯誤，結束碼 1。

兩個範例（`fog-harbor`、`qingdeng`）都附了答案檔 `vol1.review.json`，是把 `review-prompt` 產生的題目交給 Claude Sonnet 5.5 實際回答、再用 `review-import` 匯入的結果；題目與原始回覆在 [docs/demo/review/](docs/demo/review/)。

## API

把 lint 包成 HTTP API：建立作品 → 記作者決定 → 上傳結構檔 → lint 擋下未同意的 AI 提案 → 作者同意 → lint 通過 → 查詢結果。設計規格：[docs/superpowers/specs/2026-12-15-api-design.md](docs/superpowers/specs/2026-12-15-api-design.md)；資安紀錄：[docs/security-record.md](docs/security-record.md)；成果展示（截圖與操作步驟）：[docs/demo.md](docs/demo.md)；影片（4 分 19 秒，無聲、有字幕）：[docs/demo/demo.mp4](docs/demo/demo.mp4)。

### 安裝與啟動

```
pip install -e .[api,dev]
python -m ai_story.api.seed
uvicorn ai_story.api.main:createApp --factory
```

- `seed` 建立「作者甲」「作者乙」兩個測試帳號，在終端機各印一行 token。token 只印這一次，資料庫只存雜湊；重跑 seed 會換新 token，舊的失效。
- 資料庫檔案預設是 `ai_story.db`，可用環境變數 `AI_STORY_DB` 改路徑。
- 開 `http://127.0.0.1:8000/docs`，按右上角 Authorize，貼上作者甲的 token。

### 資料模型與架構

SQLite，透過 SQLAlchemy ORM 存取（`ai_story/api/models.py`）。五張表的關聯：

```
users 1 ── * works 1 ── * decisions
                   1 ── * volumes 1 ── * lint_runs
```

| 表 | 主要欄位 | 限制與用途 |
|---|---|---|
| `users` | `id`、`name`、`token_hash` | `token_hash` 唯一；只存 token 的 SHA-256，不存原文 |
| `works` | `id`、`owner_id`→users、`title`、`world`（JSON 設定庫）、`next_decision_id` | 一部作品屬於一位作者；`next_decision_id` 發決定代號，只增不減 |
| `decisions` | `id`、`work_id`→works、`code`（`d-N`）、`text`（作者原話）、`date`、`accepts`（JSON）、`idempotency_key`、`request_hash` | (`work_id`, `code`) 唯一：代號不重複；(`work_id`, `idempotency_key`) 唯一：同一個請求重送不會記兩條 |
| `volumes` | `id`、`work_id`→works、`number`（卷號）、`plan`（JSON 結構檔）、`version` | (`work_id`, `number`) 唯一；每次上傳或同意節點改動時 `version` 加 1 |
| `lint_runs` | `id`、`volume_id`→volumes、`volume_version`、`gate`、`errors`、`warnings`、`accepted`、`result`（JSON） | 記下檢查當時的卷版本；卷或設定庫、決定改過之後，作品摘要會標 `stale` |

- 所有表的 `id` 都是伺服器產生的 UUID，不用流水號，避免被逐號猜到別人的作品。
- 結構檔與設定庫存成 JSON 欄位：結構會隨規則演進，lint 核心直接讀這份 JSON，不必每改一個欄位就改資料表。

**資料驗證**（錯誤資料在寫入前就擋下）

1. 請求本文：Pydantic 模型檢查型別與長度（`payloads.py`）。
2. 結構檔：用 JSON Schema 驗證，回 422 並在 `details` 列出前 10 個錯誤；設定庫檢查每一項都有 `id`、不支援 `base`。
3. 業務規則：決定的 `accepts` 只能接受可接受的警告代號；同意節點前檢查節點存在（不存在回 404），以及確實需要同意、還沒同意過、各卷節點代號不重複（不符回 409）。
4. 上傳大小：中介層限制 1 MB，超過回 413。

**例外處理**：所有錯誤都是同一個格式 `{"error": {"code", "message", "details"}}`（`errors.py`）。FastAPI 預設的 422 也轉成這個格式；未預期的例外回 500 與請求編號，完整例外只寫進伺服器日誌。同意節點的多筆改動在同一個交易裡，中途失敗就全部不改。

**責任拆分與維護**

| 層 | 位置 | 負責 |
|---|---|---|
| router | `ai_story/api/routers/` | 只處理 HTTP：解析參數、回狀態碼 |
| 權限 | `ai_story/api/auth.py`、`ownership.py` | token 換成使用者；每個路徑都經過 `getOwnedWork`，不是自己的作品回 404 |
| service | `ai_story/api/services/` | 業務規則：記決定（含冪等）、跑 lint、同意節點與連帶放行 |
| lint 核心 | `ai_story/`（不依賴 FastAPI） | 規則只有一份，`ai-story lint` 指令和 API 共用，兩邊結果相同 |

改規則只動 lint 核心，指令與 API 同時生效；每一層都有自動測試（`tests/` 與 `tests/api/`）。

### 正常操作

「實際結果」是 2026-12-17 在本機啟動 uvicorn、照下表逐一送出請求的結果（Python 3.13.1）。

| 步驟 | 請求 | 預期結果 | 實際結果 |
|---|---|---|---|
| 1 | `POST /works`，本文 `{"title": "霧港帳本", "world": <examples/fog-harbor/world.json 的內容>}` | 201，記下回應的 `id`（以下稱 workId） | 201，回應有 `id` |
| 2 | `POST /works/{workId}/decisions` 三次，`text` 依序是 `examples/fog-harbor/decisions.json` 的三條原話 | 201，代號依序 `d-1`、`d-2`、`d-3` | 201 三次，代號 `d-1`、`d-2`、`d-3` |
| 3 | `PUT /works/{workId}/volumes/1`，本文貼上 `examples/fog-harbor/vol1.json` 整份 | 201，`version` 是 1 | 201，`version` 是 1 |
| 4 | `POST /works/{workId}/volumes/1/lint`，本文 `{"gate": true}` | 201，`result.errors` 是 1，那一條是第 3 章 `n-3` 的 `PLAN005`（推導帶新選擇，未經作者同意） | 201，`errors` 是 1，`PLAN005`，節點 `n-3` |
| 5 | `POST /works/{workId}/volumes/1/nodes/n-3/approve`，本文 `{"text": "第三章沈青把通行證給阿禾，我同意"}` | 200，`decision.id` 是 `d-4`，`node.approved` 是 true | 200，`d-4`，`approved` 是 true |
| 6 | 再做一次步驟 4 | 201，`result.errors` 是 0 | 201，`errors` 是 0 |
| 7 | `GET /works/{workId}/volumes/1/lint-runs` | 200，兩筆紀錄，新的在前 | 200，兩筆，新的在前 |

### 異常操作

| 操作 | 預期結果 | 實際結果 |
|---|---|---|
| Authorize 換成作者乙的 token，`GET /works/{workId}`（作者甲的作品） | 404 `not_found`，和作品不存在時的回應完全相同 | 404 `not_found`；除了請求編號，和查不存在的作品時的回應相同 |
| 上傳卷之前刪掉某一章的 `basis` | 422 `validation_failed`，`details` 列出缺的欄位 | 422 `validation_failed`，`details` 是 `chapters/0: 'basis' is a required property`；之後讀那一卷是 404，沒有寫入 |
| 步驟 2 帶 `Idempotency-Key: demo-1` 標頭送兩次相同內容 | 第一次 201、第二次 200 且內容相同；決定只多一條 | 第一次 201、第二次 200，代號相同；決定只多一條 |
| 同一個 `Idempotency-Key` 改內容再送 | 409 `conflict` | 409 `conflict` |
| 不帶 token 打任何路徑 | 401 `unauthorized` | 401 `unauthorized`（以 `GET /works/{workId}` 測試） |

### 哪些真的可用、哪些是模擬

| 項目 | 狀態 |
|---|---|
| lint 規則、作者決定、同意節點（含連帶放行）、跨卷檢查 | 真的可用，指令與 API 共用同一份規則 |
| API、SQLite 資料庫、資安防護 | 真的可用，見 [docs/security-record.md](docs/security-record.md) |
| 帳號 | 模擬：只有 seed 建立的兩個測試帳號，沒有註冊、登入與密碼 |
| 結構檔的來源 | 半自動：`ai-story prompt` 產生 prompt，作者自己貼給 LLM，再用 `ai-story import` 匯入。指令可用且有自動測試；已用 Claude 的回覆實際跑過一輪，見 [docs/demo.md](docs/demo.md) 第 4 段。只有指令，沒有 API 端點。API 上傳的結構檔要先準備好（例如 `examples/` 裡的範例） |
| 劇情語意檢查 | 只有指令：`ai-story review-prompt`／`review-import`，lint 讀答案檔報結果。指令可用且有自動測試；範例的答案檔是 Claude Sonnet 5.5 實際回答的，見 [docs/demo/review/](docs/demo/review/)。API 不跑語意檢查 |
| 程式自動呼叫 LLM、lint 有錯誤時自動退回重寫、生成大綱與幕綱 | 尚未實作，是下一步（規格：[fill-loop](docs/superpowers/specs/2026-12-15-fill-loop-design.md)）；半自動版的 prompt 與匯入保護可以沿用 |

已知限制：沒有速率限制；token 不會過期也不能撤銷；同一部作品同時送多個寫入請求沒有加鎖；SQLite 只適合單機展示。詳見資安紀錄。

## 來源與本次貢獻

| 部分 | 來源 |
|---|---|
| lint 核心：結構檔格式、15 條規則、`ai-story lint`／`decide` 指令（commit `46bcfeb`～`0134755`） | 本次初試製作：看到題目後才設計與實作，為什麼改成「先寫結構檔、再用固定規則檢查」見 [AI 使用紀錄](docs/ai-usage-record.md)第 3 段 |
| 參考的既有個人作品：AI_Novel_Writing | 參考它的欄位與列舉值、`world.yaml` 格式，以及劇情語意檢查的判斷規則；程式碼不共用，ai_story 不 import 它 |
| API、資料模型、身分驗證、資安防護與測試、資安紀錄、本 README 的驗收紀錄（commit `1e56f71` 之後） | 本次初試製作 |
| 為了讓 API 使用而對 lint 核心做的拆分（`buildProject`、`parseWorld` 等，指令行為不變） | 本次初試製作 |
| 半自動請 LLM 填結構檔：`ai-story prompt`／`import` 指令（commit `3026f8f`） | 本次初試製作 |
| 劇情語意檢查：`ai-story review-prompt`／`review-import` 指令（commit `0046811`～`274d3c4`） | 本次初試製作 |

**AI 的角色**：使用 Claude Code。作者提出需求與取捨，AI 起草設計規格與實作計畫，作者審閱後定案；程式與測試由 AI 依計畫分段實作，每段完成後跑完整測試並做審查，作者驗收。設計規格與計畫在 `docs/superpowers/`。代表性的提示詞、AI 出錯的例子與修正方式，見 [docs/ai-usage-record.md](docs/ai-usage-record.md)。

## 測試

```
python -m pytest
```

API 的測試（`tests/api/`）需要先裝 `api` extra；沒裝時整組略過，其餘測試照跑。
