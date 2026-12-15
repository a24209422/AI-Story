# 結構檔檢查 API：設計規格

日期：2026-12-15　狀態：草稿，待作者審閱

延續 [2026-12-15-plan-json-design.md](2026-12-15-plan-json-design.md)（以下稱「結構檔規格」）。lint 規則、結構檔格式、作者決定與同意機制都照它，本文只定 API 這一層。

## 目的

彩虹小馬工作室（Christy Love）後端工程師初試的 MVP。題本要求（`ChristyLove_工程師初試簡報.pptx` 第 6～9 頁）：

- 一條核心業務流程的 API，定義清楚輸入、輸出與錯誤回應；建立資料後可以查詢結果，並處理一項業務規則。
- 說明資料模型，使用可重現的測試資料。
- 正常情境與至少一個失敗情境（格式錯誤、重複操作或越權存取）的測試。
- 至少三項產品相關的資安風險，照「風險 → 防護 → 驗證方式 → 實際結果」列出，至少一項實際測過。
- 不必做前端，用 Swagger 展示。建議投入 3～4 小時。
- 禁止把真實個資、密碼、金鑰寫進程式碼、儲存庫或 AI 提示詞。

產品本身：作者把小說的結構檔交給 API，API 用固定規則檢查（不呼叫 LLM），擋下 AI 提案未經作者同意就進入大綱的情形。

## 目標

- 一條從頭到尾走得通的流程：建立作品 → 記作者決定 → 上傳結構檔 → lint 擋下未同意的 AI 提案 → 作者同意 → lint 通過 → 查詢結果。
- 三種失敗情境都有：格式錯誤、重複操作、越權存取。
- 四項資安風險都有防護與自動測試。
- 現有的 `ai-story lint`、`ai-story decide` 指令照常可用，lint 規則只有一份，指令和 API 共用。

## 不做

- 註冊、登入、密碼（用測試帳號與 token，見第 3 節）。
- 前端。
- 呼叫 LLM、退回重寫循環（[2026-12-15-fill-loop-design.md](2026-12-15-fill-loop-design.md) 暫停，留在提案裡當下一步）。
- 刪除作品、卷、決定的 API。
- 結構檔的版本歷史（只記版本號，不保留舊版內容）。
- 分頁、部署、速率限制（速率限制列為已知限制，見第 8 節）。
- 產品提案、AI 使用紀錄、demo 影片等其他繳交項目（另外準備）。

## 反目標

- 任何一個路徑能讀到或改到別人的作品。
- 錯誤回應或日誌裡出現程式內部訊息（堆疊、SQL）、token 或稿件內容。
- 同一個記決定的請求送兩次，記成兩條決定。
- API 和指令各有一套 lint 規則，結果不一致。

## 做法比較

| 做法 | 取捨 |
|---|---|
| **A. SQLite 存資料，用測試帳號區分作者（採用）** | 工作量最大；但三種失敗情境都做得出來，最符合題本「建立資料後可查詢結果」 |
| B. 不存資料，一個請求送全部內容、直接回 lint 結果 | 約 1 小時；但沒有資料模型，做不出重複操作和越權存取 |
| C. 完整註冊登入（密碼加 JWT） | 多一整塊密碼相關的資安風險，3～4 小時做不完，偏離產品 |

作者選 A。

## 1. 技術與檔案

- Python 3.11 以上、FastAPI、SQLAlchemy 2（ORM，參數化查詢）、SQLite、uvicorn；測試用 pytest 與 FastAPI 的 `TestClient`。新增的依賴放進 `pyproject.toml` 的 `api` extra（`pip install -e .[api,dev]`），只用指令的人不必裝。
- 資料庫檔案路徑讀環境變數 `AI_STORY_DB`，預設 `ai_story.db`（加進 `.gitignore`）。測試用暫存資料庫，每個測試互不影響。
- 分層：router 只處理 HTTP，業務規則在 services，lint 核心不依賴 FastAPI。

```
ai_story/
  （現有 lint 核心，見第 7 節的改動）
  api/
    main.py          建立 app、掛 router、統一錯誤格式、限制上傳大小、請求日誌
    auth.py          token → 使用者
    ownership.py     取得「自己的」作品，別人的一律 404
    db.py            資料庫連線與 session
    models.py        資料表（ORM）
    payloads.py      請求與回應格式（Pydantic）
    seed.py          建立測試帳號
    routers/
      works.py
      decisions.py
      volumes.py
    services/
      lintService.py
      approvalService.py
```

啟動：`uvicorn ai_story.api.main:app`，Swagger 在 `/docs`。

## 2. 資料模型

| 表 | 欄位 | 限制 |
|---|---|---|
| `users` | `id`、`name`、`token_hash`、`created_at` | `token_hash` 唯一 |
| `works` | `id`、`owner_id`→users、`title`、`world`（JSON）、`next_decision_id`（整數，從 1 開始）、`created_at`、`updated_at` | |
| `decisions` | `id`、`work_id`→works、`code`（`d-N`）、`text`、`date`、`accepts`（JSON）、`idempotency_key`（可空）、`request_hash`（可空）、`created_at` | (`work_id`, `code`) 唯一；(`work_id`, `idempotency_key`) 唯一 |
| `volumes` | `id`、`work_id`→works、`number`（≥1）、`plan`（JSON）、`version`（每次改動加 1）、`created_at`、`updated_at` | (`work_id`, `number`) 唯一 |
| `lint_runs` | `id`、`volume_id`→volumes、`volume_version`、`gate`、`errors`、`warnings`、`accepted`（數量）、`result`（JSON）、`created_at` | |

- 對外的 `id` 一律用伺服器產生的 UUID，不用流水號，避免被逐號猜測；路徑參數不接受作者自訂的字串當資料庫鍵。
- 決定代號 `d-N` 的發號規則和指令相同：由 `next_decision_id` 發號，只增不減，同一部作品內不重複。
- `world` 存的是和 `world.yaml` 相同結構的 JSON 物件。

## 3. 身分驗證

- 每個請求帶 `Authorization: Bearer <token>`；沒帶或不對回 401。
- **測試帳號由指令建立**：`python -m ai_story.api.seed`，建立兩個測試帳號（例如「作者甲」「作者乙」），隨機產生 token，**只在終端機印一次**，資料庫只存 SHA-256 雜湊。token 不寫進程式碼、README 或任何受版本控制的檔案；README 只說明怎麼執行 seed 並把印出的 token 貼進 Swagger 的 Authorize。
- token 是高熵的隨機字串，用 SHA-256 雜湊後查表即可，不需要密碼雜湊演算法。
- 測試在測試程式裡自己建立使用者與 token。

## 4. API

所有路徑都要驗證身分。`{workId}` 不是自己的作品一律回 404（和不存在相同），不回 403，不透露作品存在。

### 4.1 作品

**`POST /works`** 建立作品

```json
{ "title": "霧港帳本", "world": { "entities": [...], "secrets": [...], "threads": [...] } }
```

- `title`：1～100 字。`world`：物件，`entities`、`secrets`、`threads` 可省略；每一項都要有 `id`；有 `base` 回 422（同結構檔規格，第一批不支援同人）。
- 201，回傳作品（含 `id`）。

**`GET /works/{workId}`**：200，作品與各卷摘要（卷號、版本、最後一次 lint 的錯誤與警告數）。

**`PUT /works/{workId}/world`**：整份換掉設定庫，驗證同上，200。

### 4.2 作者決定

**`POST /works/{workId}/decisions`**

```json
{ "text": "對質那場要靠懷錶識破假帳，不能是別人告訴她", "accepts": [{ "code": "PLAN010", "node": "n-4" }] }
```

- `text` 不能是空白；照原話存，不去頭尾空白（同指令）。
- `accepts` 可省略；`code` 只能是可接受的警告代號（沿用 `ACCEPTABLE_CODES`），否則 422。
- 201，回傳 `{ "id": "d-4", "text": ..., "date": ..., "accepts": [...] }`。
- **重複操作**：可帶 `Idempotency-Key` 標頭（1～100 字）。
  - 同一部作品、同一個 key、內容相同：不新增，回 200 和第一次相同的內容。
  - 同一個 key、內容不同：409。
  - 「內容相同」用請求內容的雜湊比對（`request_hash`）。

**`GET /works/{workId}/decisions`**：200，依代號順序列出。

### 4.3 卷與 lint

**`PUT /works/{workId}/volumes/{number}`**：上傳或取代一卷的結構檔，內容就是結構檔本身（和指令用的 `vol1.json` 相同，可以直接上傳）。

- `number` 是 1 以上的整數。
- 用結構檔的 JSON Schema 驗證，不符回 422，`details` 列出前 10 個錯誤（沿用 `schemaErrors` 的格式）。
- 結構檔裡的 `world`、`decisions` 兩個路徑欄位 schema 仍要求有，但 API 不使用：設定庫與決定一律取自這部作品。
- 新建回 201，取代回 200；每次 `version` 加 1。

**`GET /works/{workId}/volumes/{number}`**：200，回傳結構檔與版本。

**`POST /works/{workId}/volumes/{number}/lint`**

```json
{ "gate": true }
```

- 用這部作品目前的設定庫、所有作者決定，以及**卷號比它小的所有卷**當 `--prior`，跑和 `ai-story lint` 完全相同的檢查。
- 結果存進 `lint_runs`，記下當時的卷版本。201，回傳執行紀錄：`id`、`gate`、`volume_version`、`created_at`，以及和 `ai-story lint --format json` 相同結構的結果。
- lint 有錯誤仍回 201：檢查本身成功執行，錯誤是檢查結果，不是 API 錯誤。

**`GET /works/{workId}/volumes/{number}/lint-runs`**：200，最新的在前。

**`GET /works/{workId}/volumes/{number}/lint-runs/{runId}`**：200。

### 4.4 同意節點（業務規則）

**`POST /works/{workId}/volumes/{number}/nodes/{nodeId}/approve`**

```json
{ "text": "第三章沈青把通行證給阿禾，我同意" }
```

- 照結構檔規格第 4 節的同意機制，在同一個交易裡：
  1. 新增一條作者決定（`text` 為作者原話）。
  2. 節點 `approved` 改成 `true`。
  3. 決定代號加進節點的 `basis.refs`。
  4. **連帶更新**（作者決定）：重新判斷這一卷與卷號更大的各卷裡的節點，凡是 `approved` 為 `false`、但現在已不需要同意的（原本只因「由未同意的節點推導」而等待），一律改成 `true`，不另記決定、不加 `refs`。推導鏈可能一路串下去，要算到不再有變化為止；用現有的 `approvalReason` 依章號由前往後算即可。
  5. 有改動的每一卷 `version` 加 1。
- 回 200，回傳新的決定代號、更新後的節點，以及連帶改成已同意的節點清單（卷號、節點代號）。
- 理由：不連帶更新的話，這些節點會被 `PLAN004` 擋成錯誤（不需要同意卻是 `false`），而對它們呼叫同意又會回 409，API 沒有路可以解開。它們是已同意節點的必然結果，作者同意了源頭，就不該再擋。lint 規則不改，指令行為不變。
- 節點不存在：404。
- 節點不需要同意（用現有的 `approvalReason` 判斷，前幾卷也要帶入）：409，訊息說明原因。
- 節點已經同意過：409。這也是「重複操作」的一種：同一個同意送兩次，不會記兩條決定。
- 這個結構檔本身不符 schema 的情形不會發生（上傳時已擋下）。

## 5. 錯誤格式

所有錯誤回應都是：

```json
{ "error": { "code": "validation_failed", "message": "結構檔格式不對", "details": ["chapters/0/basis: 'kind' is a required property"] } }
```

| 狀態碼 | `code` | 情形 |
|---|---|---|
| 401 | `unauthorized` | 沒帶 token 或 token 不對 |
| 404 | `not_found` | 不存在，或不是自己的 |
| 409 | `conflict` | Idempotency-Key 內容不同；節點不需要同意或已經同意 |
| 413 | `payload_too_large` | 請求超過 1 MB |
| 422 | `validation_failed` | 請求格式、結構檔、設定庫不對 |
| 500 | `internal_error` | 其他未預期的錯誤；訊息固定，只附請求編號，不含例外內容 |

FastAPI 預設的 422 格式也要轉成這個格式。

## 6. 日誌

- 每個請求記一行：請求編號、方法、路徑、狀態碼、使用者 id、耗時。
- 不記請求與回應內容（稿件、決定原話）、不記 `Authorization` 標頭。
- 500 時，完整例外只寫進伺服器日誌，回應只給請求編號。

## 7. 對現有程式的改動

- `loader.py`：把「從資料組出 `Project`」拆成不碰檔案的函式，例如 `buildProject(plan, priorPlans, worldData, decisions)`，加上設定庫資料的驗證函式；`loadProject` 改成讀檔後呼叫它。`ai-story lint` 的行為與輸出不變。
- `decisions.py`：發號與 `accepts` 驗證的規則抽出來，指令和 API 共用；指令行為不變。
- `report.py`：`formatJson` 拆出回傳 dict 的版本給 API 用。
- 現有 95 個測試全部要繼續通過。

## 8. 資安紀錄（交付時填「實際結果」）

| 風險 | 防護 | 驗證方式 |
|---|---|---|
| 越權存取：作者乙讀或改作者甲的作品、卷、決定、lint 結果 | 所有路徑都經 `ownership.py` 以「id 且 owner 是自己」查詢；不是自己的回 404；對外 id 用 UUID | 自動測試：作者乙對作者甲的作品打每一個路徑，全部 404，且作者甲的資料沒有變 |
| 輸入驗證與超大上傳：壞掉的結構檔、超大內容拖垮服務或存進錯誤資料 | Pydantic 驗證請求、JSON Schema 驗證結構檔、上傳上限 1 MB | 自動測試：缺欄位、型別錯、列舉值錯回 422 且資料庫沒有寫入；超過 1 MB 回 413 |
| SQL Injection | 只透過 ORM 參數化查詢，不拼接 SQL | 自動測試：標題、決定原話、Idempotency-Key 放入 `'; DROP TABLE works; --` 之類字串，原樣存取，資料表完好 |
| 敏感資訊外洩：token、程式內部訊息、稿件內容出現在回應或日誌 | token 只存雜湊、只印一次；500 回固定訊息；日誌不記內容與標頭 | 自動測試：資料庫裡找不到 token 原文；觸發 500 時回應不含例外訊息；擷取日誌，找不到 token 與決定原話 |

**已知限制（列在 README）**：沒有速率限制，token 被猜測或濫用時擋不住；沒有 token 過期與撤銷；SQLite 只適合單機展示。

## 9. 測試

- 正常流程（也是 demo 腳本）：用 `examples/fog-harbor` 的內容
  1. 建立作品（設定庫轉成 JSON）。
  2. 記三條作者決定，得到 `d-1`～`d-3`。
  3. 上傳 `vol1.json`。
  4. 跑閘門 lint：第 3 章 `PLAN005` 錯誤一條。
  5. 同意 `n-3`。
  6. 再跑閘門 lint：錯誤 0。
  7. 查詢兩次執行紀錄。
- 失敗情境：第 8 節的各項，加上 401、Idempotency-Key 重送與內容不同、同意不需要同意的節點、重複同意、卷號不是正整數、`world` 有 `base`。
- 跨卷：上傳第 1、2 卷，第 2 卷的 lint 會帶入第 1 卷（例如第 1 卷死亡的角色在第 2 卷出場報 `PLAN031`）。
- 連帶更新：同卷的推導鏈（`n-3` → `n-5` → `n-7`）與跨卷的推導，同意源頭後全部改成已同意、版本加 1，閘門 lint 沒有 `PLAN004`；帶新選擇的推導節點不會被連帶改（仍需同意）；交易中途失敗時全部不改。
- 指令與 API 一致：同一份範例，API 的 lint 結果和 `ai-story lint --format json` 的結果相同。

## 10. 展示資料

- 新增 `examples/fog-harbor/world.json`（`world.yaml` 的 JSON 版），方便直接貼進 Swagger。
- README 新增「API」一節：安裝、執行 seed、啟動、在 Swagger 依第 9 節的正常流程逐步操作，以及一組異常操作（作者乙讀作者甲的作品回 404），各寫預期結果。

## 11. 我替作者決定的細節

- **冪等比對的內容**：`request_hash` 由 `text` 與 `accepts`（依 `code`、`node` 排序後）計算；只比對內容，不含標頭。
- **seed 重跑**：兩個測試帳號已存在時，重新產生 token、覆寫雜湊並印出新 token，舊 token 失效；作品資料不動。
- **決定的日期**：和指令相同，用伺服器本機日期（`date.today()`）。
- **lint 結果過時**：作品摘要裡每卷最後一次 lint 附 `stale`：執行時的 `volume_version` 不等於目前版本，或之後設定庫、作者決定有變動時為 `true`。為此 `works.updated_at` 在改設定庫、新增決定時更新，比對 lint 執行時間即可。

## 12. 留給實作者決定

- Pydantic 模型與 ORM 模型的確切寫法、session 的管理方式。
- 1 MB 上限的實作方式（例如檢查 `Content-Length` 並限制實際讀取的長度）。
- 請求編號的產生方式、日誌格式。
- 回應裡卷摘要、執行紀錄的欄位細節（第 4 節列的必須有）。
