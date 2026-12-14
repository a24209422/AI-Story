# 先寫 JSON 的故事結構檔：設計規格（草稿）

日期：2026-12-15　狀態：草稿，第 8 節的問題已由作者決定，待作者審閱全文

## 目標

把流程從「寫大綱 → LLM 抽取事實 → 檢查」改成「LLM 填結構檔 → lint 檢查（有錯誤就退回 LLM 重寫）→ 生成大綱、幕綱」。

- ai_story 是獨立的專案，不依賴 AI_Novel_Writing（`D:\小說\AI_Novel_Writing`）。欄位與列舉值參考它的 `novel/schemas.py`，程式碼不共用。
- 事實由作者定、在寫成文字之前就先檢查，少掉「LLM 讀大綱讀錯」這一層不穩定。
- lint 只讀結構檔、作者決定紀錄與 `world.yaml`，不呼叫 LLM，同樣的輸入永遠得到同樣的結果。
- 結構檔是唯一的事實來源；大綱、幕綱是它的呈現。要改故事，先改結構檔。

## 核心原則

lint 要判斷的欄位，一律做成程式判斷得了的形狀：**列舉值、代號、數字、是非**。自由文字只給人讀，lint 不判斷。

先寫 JSON 時沒有原文可以引，原本的「原文依據（evidence）」改成兩種東西：

1. **來源（basis）**：這一項是作者定的、設定庫來的、由前面的節點推出來的，還是 AI 自己提的。
2. **節點參照**：原因、鋪墊不再引一段原文，改成指向前面某個節點的代號，由程式核對那個節點存在、在前面、而且真的提到同一個代號。

## 做法比較

| 做法 | 內容 | 取捨 |
|---|---|---|
| A. 沿用現有事實檔格式，改由 AI 先填 | 直接拿 `OUTLINE_FILE_SCHEMA` | 最省工；但欄位是為抽取設計的：`evidence` 要引原文、`assessment` 類欄位是 LLM 的判斷。先寫時沒有原文，判斷變成 AI 自評，lint 擋不住 |
| **B. 新的結構檔格式（本文採用）** | 沿用現有列舉值與代號，用來源與節點參照取代引文 | 要多一份 schema；但每一項都能被程式核對，之後也能轉成 AI_Novel_Writing 的事實檔 |
| C. 全部結構化，連事件都拆成動詞表 | 事件只能從固定動詞挑 | 最好檢查；但太僵，作者和 AI 都很難填，故事會被格式綁住 |

採用 B。

## 範圍

**做（第一批）**

- 結構檔格式：一卷一份，一章一個節點，含來源。
- 作者決定紀錄 `decisions.json`，只能用 `ai-story decide` 指令新增。
- 來源與同意機制：AI 提案、以及帶新選擇或新手段的推導，要作者同意後才能生成大綱。
- 第一批 lint 規則：代號存在、來源完整、需要同意的節點未同意、節點具體、鋪墊順序、選擇的原因、秘密知情、死亡後出場、伏筆埋設與回收。
- `--prior` 讀入前面幾卷，跨卷檢查。
- 作者接受警告的機制（第 2 節）。
- lint 的 JSON 輸出（`--format json`），讓之後的退回重寫循環接得上。
- 讀取設定庫 `world.yaml` 中第一批規則用得到的部分（見第 1 節）。

**不做（之後再設計）**

- 退回重寫循環的實作：要呼叫 LLM，連同填寫用的 prompt 之後再做。循環的規則先在第 6 節定好。
- 時間與年齡、期限、關係線同場、能力限制、弧光承載等檢查。結構檔先保留這些欄位，規則之後再加；若要改用 AI_Novel_Writing 的檢查，轉換方式見附錄。
- 生成大綱、幕綱的 prompt。
- 大綱寫出來之後的走樣檢查（預計沿用 `extract` ＋ `outline_match`，改成對照結構檔）。
- 衝突、對峙、主要抉擇、配角、阻礙與短期目標這些進階欄位（第二批）。
- 起承轉合、三幕錨點。
- 幕綱層的場景欄位（`presentation`、場景起伏）。

## 1. 檔案

一部作品的資料夾：

```
霧港帳本/
  world.yaml        設定庫
  decisions.json    作者決定紀錄（全書共用）
  vol1.json         第一卷的結構檔
  vol2.json         第二卷的結構檔
```

每卷一份結構檔：

```json
{
  "schema": "plan/1",
  "title": "霧港帳本 第一卷",
  "world": "world.yaml",
  "decisions": "decisions.json",
  "chapters": []
}
```

| 欄位 | 說明 |
|---|---|
| `schema` | 固定 `plan/1`；之後改格式時遞增，lint 依版本讀檔 |
| `world` | 設定庫路徑，相對於這個檔案。格式和 AI_Novel_Writing 的 `world.yaml` 相同，同一份檔案兩邊都能用；ai_story 第一批只讀 `entities`（`id`、`type`、`name`）、`secrets`（`id`、`known_by`）、`threads`（`id`、`payoff_chapter`），其餘欄位讀到就略過，不報錯。同人的 `base:` 第一批不支援，讀到就報錯，提示作者先不要用在同人作品 |
| `decisions` | 作者決定紀錄的路徑，見第 2 節。結構檔裡不放決定內容 |
| `chapters` | 依章號排列，一章一個節點，見第 3 節 |

**章號全書連續**：第二卷從第一卷最後一章的下一號開始。這樣設定庫的 `payoff_chapter` 跨卷也能直接比較。

**跨卷檢查**：`ai-story lint vol2.json --prior vol1.json`（`--prior` 可以給多個，依卷序）。前面幾卷只當背景讀進來：秘密有沒有得知過、角色是否已死、伏筆埋了沒、節點代號存不存在，都會算進去；但前面幾卷本身的問題不報，要檢查它們就各自跑一次 lint。

## 2. 作者決定紀錄（`decisions.json`）

標「作者」來源的節點都要指到其中一條，用來證明這件事真的是作者說的。

```json
{
  "next_id": 4,
  "decisions": [
    { "id": "d-3", "text": "對質那場要靠懷錶識破假帳，不能是別人告訴她", "date": "2026-12-15", "accepts": [] }
  ]
}
```

| 欄位 | 說明 |
|---|---|
| `next_id` | 下一條決定要用的號碼。另外記下來，是因為作者手動刪掉最後一條之後，不能再發出同一個號碼 |
| `id` | `d-` 加流水號，由指令自動給，不重複，刪掉的號碼不再使用 |
| `text` | 作者原話，指令收到什麼就存什麼，不改寫、不摘要 |
| `date` | 指令執行當天的日期，自動填 |
| `accepts` | 這條決定接受了哪些警告，見下方「接受警告」；沒有就給空陣列 |

**只能用指令新增**：

```
ai-story decide "對質那場要靠懷錶識破假帳，不能是別人告訴她"
```

- LLM 不寫這個檔案，只能在結構檔裡引用 `d-…` 代號。退回重寫循環裡，LLM 只回傳結構檔內容，由程式寫檔，LLM 碰不到 `decisions.json`（第 6 節）。
- 限制：作者如果另外讓有檔案權限的 AI 工具（例如 Claude Code）直接改專案資料夾，這個保證就靠作者自己守住。程式無法證明檔案沒被別人改過。

**接受警告**：作者看過某條警告、確認是故意的，就用指令記一條決定並註明接受哪一條：

```
ai-story decide --accept PLAN010@n-4 "懷錶先用後揭曉是故意的，第六章會補交代"
```

- `accepts` 記成 `[{ "code": "PLAN010", "node": "n-4" }]`。
- 之後 lint 遇到同一個代號、同一個節點的警告，改列在「已接受」，不再算警告。
- 只能接受警告，不能接受錯誤；`--gate` 時會變成錯誤的規則（`PLAN005`）也不能用這個方式接受，要走第 4 節的同意流程。

## 3. 章（一章一個節點）

```json
{
  "chapter": 4,
  "id": "n-4",
  "summary": "對質帳本時懷錶停了，沈青當場識破假帳",
  "basis": { "kind": "作者", "refs": ["d-3"] },
  "approved": true,
  "changes": [
    { "kind": "知識", "entity": "c-shen", "detail": "知道帳本是偽造的" }
  ],
  "arc": [],
  "cast": [{ "who": "c-shen", "where": "l-office" }],
  "introduces": [],
  "abilities_used": [],
  "learns": [{ "who": "c-shen", "secret": "s-forged" }],
  "acts_on": [],
  "state_changes": [],
  "setups": [],
  "payoffs": ["t-watch"],
  "choices": [],
  "resolutions": [
    { "who": "c-shen", "obstacle": "債主拿假帳逼她認債", "means": "i-watch", "setup_ref": "n-1" }
  ],
  "time": { "after_days": 2, "lasts_days": 0 },
  "deadline_refs": []
}
```

### 欄位

| 欄位 | 類型 | 說明 | 對應 AI_Novel_Writing 的欄位 |
|---|---|---|---|
| `chapter` | 數字 | 章號，全書連續，不重複 | 沿用 `chapter` |
| `id` | 代號 | `n-` 加流水號，依建立順序給，之後不再改、刪掉的號碼不再使用。不用章號當代號，是因為之後插章、搬章時章號會變，代號不能跟著變，改版影響分析才對得上 | 新增 |
| `summary` | 自由文字 | 一句話寫這章發生的事，給人讀；lint 不判斷 | 取代 `event` |
| `basis` | 物件 | 這一章的來源，見第 4 節 | 新增，取代 `evidence` |
| `approved` | 是非 | 作者是否同意。不需要同意的節點固定為 `true`；需要同意的節點一開始是 `false`（第 4 節） | 新增 |
| `changes` | 陣列 | 外在改變：`kind` 用 `EXTERNAL_CHANGES` 列舉，`entity` 填設定庫代號，`detail` 給人讀 | 取代 `external_change`＋`camera_test` |
| `arc` | 陣列 | 承載的弧光，`{character, from, to}`，代號來自設定庫 | 沿用 `arc` |
| `cast` | 陣列 | 出場角色與所在地點 | 沿用 |
| `introduces` | 代號陣列 | 這一章讓讀者第一次看到的手段（能力、物品、人脈、知識的設定庫代號） | 新增 |
| `abilities_used` | 陣列 | 用到的能力與目擊者 | 沿用 |
| `learns`／`acts_on` | 陣列 | 誰得知、誰依據哪個秘密行動 | 沿用 |
| `state_changes` | 陣列 | 死亡、受傷、復原、取得、失去 | 沿用（`entity` 必須是代號） |
| `setups`／`payoffs` | 代號陣列 | 埋下、回收的伏筆，只能填設定庫 `threads` 的代號 | 沿用，但不再接受自由描述 |
| `choices` | 陣列 | 轉向的選擇，見下表 | 改寫 |
| `resolutions` | 陣列 | 解決困境的手段，見下表 | 改寫 |
| `time` | 物件 | `after_days`、`lasts_days`，沒交代填 `-1` | 沿用，拿掉 `evidence` |
| `deadline_refs` | 陣列 | `{deadline, days_left}`；第一批不讀設定庫的 `deadlines`，所以不檢查這裡的代號 | 沿用，拿掉 `evidence` |
| `is_flashback` | 是非 | 這一章是不是回憶；`PLAN031` 用來排除回憶裡出場的已死角色 | 沿用 |

拿掉的欄位：`evidence` 與各處引文（沒有原文可引）、`unknown_names`（先寫時只能用代號，不認得的名字直接是錯誤）、`soft_rule_flags`（敘述規則要讀文字才能判斷，留到大綱寫出來之後）、`camera_test`（改由 `changes` 有沒有東西判斷）。

### 選擇（`choices`）

```json
{ "who": "c-shen", "kind": "放手", "choice": "把唯一的通行證給阿禾", "cause_ref": "n-2", "knows": [] }
```

| 欄位 | 說明 |
|---|---|
| `who` | 角色代號 |
| `kind` | 轉向類型，列舉：幫助對立的一方、背叛、倒戈、放手、違約、替人說謊、救敵人 |
| `choice` | 給人讀的一句話 |
| `cause_ref` | 讓角色這樣選的那件事，所在的節點代號；同一章自己不算 |
| `knows` | 這個選擇依據的秘密代號；沒有就給空陣列 |

### 解法（`resolutions`）

| 欄位 | 說明 |
|---|---|
| `who` | 角色代號 |
| `obstacle` | 給人讀的一句話 |
| `means` | 手段的設定庫代號；設定庫還沒有，就先加進 `world.yaml`，不接受自由文字 |
| `setup_ref` | 讀者第一次看到這個手段的節點代號；同一章自己不算；全書第 1 章可以留空字串 |

## 4. 來源（`basis`）

```json
{ "kind": "推導", "refs": ["n-2"] }
```

| `kind` | `refs` 填什麼 | 意思 |
|---|---|---|
| `作者` | 作者決定代號（`d-…`），至少一個 | 作者明確說過 |
| `設定庫` | 設定庫代號，至少一個 | `world.yaml` 已經定案的設定直接推出 |
| `推導` | 前面的節點代號，至少一個 | 由前面已定案的事推出來的必然結果 |
| `AI提案` | 可以空 | AI 為了補因果自己加的事 |

**需要作者同意的節點**，符合任一項：

1. `kind` 是 `AI提案`。
2. `kind` 是 `推導`，但這一章有 `choices`（角色做了新的決定）或 `introduces`（出現新的手段）。這兩樣不是「必然結果」，所以和 AI 提案一樣處理，避免 AI 把自己新編的事標成推導來跳過同意。
3. `kind` 是 `推導`，而 `refs` 指到的節點本身還沒同意。

**同意機制**

- 需要同意的節點，`approved` 一開始是 `false`。作者同意後改成 `true`，並用 `ai-story decide` 記一條作者原話，把這條決定的代號加進 `refs`，保留「原本是 AI 提的或推導的」這件事，之後查得到。
- 作者不同意就刪掉節點，或改成作者給的版本（`kind` 改成 `作者`）。
- 其他節點的 `approved` 固定為 `true`。

## 5. lint 規則（第一批）

指令（暫定）：

```
ai-story lint vol2.json [--prior vol1.json ...] [--gate] [--format json]
```

- `--gate`：生成大綱前的閘門，有任何錯誤就不准生成。
- `--format json`：輸出機器讀得懂的結果（代號、節點、訊息、嚴重程度），給退回重寫循環用；不加時輸出給人讀的文字。

| 代號 | 檢查 | 草稿時 | `--gate` |
|---|---|---|---|
| `PLAN001` | 不符合 schema（包括結構檔裡直接寫了決定內容） | 錯誤 | 錯誤 |
| `PLAN002` | 引用不存在的代號（設定庫、節點、作者決定） | 錯誤 | 錯誤 |
| `PLAN003` | 節點代號或章號重複（包括和 `--prior` 的檔案重複） | 錯誤 | 錯誤 |
| `PLAN004` | `basis` 不完整：`作者`／`設定庫`／`推導` 的 `refs` 是空的；或需要同意的節點已同意（`approved: true`），`refs` 卻沒有作者決定代號；或不需要同意的節點 `approved` 是 `false` | 錯誤 | 錯誤 |
| `PLAN005` | 需要同意的節點還沒同意；訊息註明是第 4 節的哪一項 | 警告 | 錯誤 |
| `PLAN006` | 抽象節點：`changes` 是空的 | 錯誤 | 錯誤 |
| `PLAN010` | 解法的 `setup_ref` 指到的節點在這一章之後，或就是同一章 | 警告 | 警告 |
| `PLAN011` | 解法的 `setup_ref` 指到的節點沒有讓這個手段出場（`introduces`、`abilities_used`、`state_changes` 的「取得」都沒有它） | 警告 | 警告 |
| `PLAN012` | 解法缺 `setup_ref`（全書第 1 章除外） | 警告 | 警告 |
| `PLAN020` | 選擇的 `cause_ref` 在這一章之後，或就是同一章 | 警告 | 警告 |
| `PLAN021` | 選擇的 `cause_ref` 指到的節點沒有外在改變 | 警告 | 警告 |
| `PLAN030` | 依據秘密行動（`acts_on`、選擇的 `knows`），但角色在這之前沒有得知、也不在 `known_by` 裡 | 錯誤 | 錯誤 |
| `PLAN031` | 角色死亡之後還出場或行動（回憶除外） | 錯誤 | 錯誤 |
| `PLAN040` | 伏筆回收之前沒有埋下 | 警告 | 警告 |
| `PLAN041` | 伏筆到了設定庫的 `payoff_chapter` 還沒回收 | 警告 | 警告 |

「之前、之後」看章號。一章只有一個節點，所以同一章裡的先後不需要比。

鋪墊、原因放錯位置維持警告，和 AI_Novel_Writing 的「動機與鋪墊」檢查一致：刻意的謎有可能先用後揭曉，交給作者決定，作者確認是故意的就用 `--accept` 接受（第 2 節）。

## 6. 流程

1. 作者在對話中說想法，用 `ai-story decide` 把原話記進 `decisions.json`。
2. LLM 填結構檔；AI 自己補的事標 `AI提案`。
3. 退回重寫循環（規則如下）。
4. 作者看警告：故意的用 `--accept` 接受，不是故意的就改。
5. 作者審需要同意的節點：同意、改寫或刪掉。
6. 跑 `ai-story lint vol2.json --prior vol1.json --gate`，沒有錯誤才生成大綱、幕綱。
7. 大綱寫出來之後，用走樣檢查對照結構檔（之後另外設計）。

**退回重寫循環的規則**（第一批只定規則，實作之後再做）：

- 由程式跑：lint → 有錯誤就把錯誤（`--format json` 的結果）連同設定庫、作者決定、目前的結構檔交給 LLM → LLM 回傳整份結構檔 → 程式檢查格式後寫檔 → 再 lint。
- **只有錯誤會退回**。警告不退回，留給作者看，避免 LLM 為了讓 lint 通過去改作者刻意的安排。
- **最多重寫 3 次**。3 次後還有錯誤就停下來，保留最後一版和 lint 結果交給作者。
- LLM 碰不到 `decisions.json`，也不能新增決定代號；回傳的結構檔引用了不存在的 `d-…`，`PLAN002` 會擋下。
- 我的判斷，需要作者確認：重寫時不能動作者定的節點。程式比對重寫前後，`basis.kind` 是 `作者`、或 `approved` 已是 `true` 的需要同意的節點，只要內容被改，這次重寫就作廢（仍算一次）。錯誤出在這些節點上時，LLM 修不了，循環會在 3 次後交給作者。

## 7. 完整範例（原創，四章）

`world.yaml`：

```yaml
entities:
  - { id: c-shen, type: 角色, name: 沈青, main: true }
  - { id: c-he, type: 角色, name: 阿禾 }
  - { id: i-watch, type: 物品, name: 舊懷錶 }
  - { id: l-office, type: 地點, name: 帳房 }
secrets:
  - { id: s-forged, text: 債主手上的帳本是偽造的 }
threads:
  - { id: t-watch, text: 懷錶在有人說謊時會停, status: 未回收, payoff_chapter: 4 }
```

`decisions.json`：`d-1`（懷錶要從當鋪贖回來）、`d-2`（阿禾被扣在帳房）、`d-3`（對質要靠懷錶識破假帳）。

`vol1.json`（只列重點欄位，其餘為空陣列或預設值）：

| 章 | 節點 | 發生的事 | 來源 | 重點欄位 |
|---|---|---|---|---|
| 1 | `n-1` | 沈青從當鋪贖回舊懷錶 | 作者 `d-1` | `changes: 物品 i-watch`、`introduces: [i-watch]`、`setups: [t-watch]` |
| 2 | `n-2` | 阿禾被債主扣在帳房 | 作者 `d-2` | `changes: 位置 c-he` |
| 3 | `n-3` | 沈青把唯一的通行證給阿禾 | 推導 `n-2`，`approved: false` | `choices: 放手，cause_ref n-2` |
| 4 | `n-4` | 對質時懷錶停了，沈青識破假帳 | 作者 `d-3` | `learns s-forged`、`payoffs: [t-watch]`、`resolutions: i-watch，setup_ref n-1` |

草稿時 lint 的結果：`n-3` 標成推導，但有新的選擇，算需要同意的節點，報 `PLAN005` 警告；加 `--gate` 時同一條變成錯誤，擋下生成大綱。作者用 `ai-story decide` 記下同意（例如 `d-4`），`n-3` 改成 `approved: true`、`refs` 加上 `d-4` 後，其餘 `PLAN` 規則全部通過。

## 8. 已決定事項

| 問題 | 決定 |
|---|---|
| 一份結構檔對應多少 | 一卷一份；`--prior` 讀入前面幾卷；章號全書連續 |
| 一章幾個節點 | 一個 |
| 作者決定紀錄誰寫 | 只能用 `ai-story decide` 指令新增，LLM 只能引用代號；存在獨立的 `decisions.json` |
| lint 抓到問題怎麼辦 | 錯誤自動退回 LLM 重寫，最多 3 次；警告列給作者，作者可用 `--accept` 接受 |
| `推導` 要不要保留 | 保留；推導節點有 `choices` 或 `introduces` 時，視同 AI 提案，要作者同意 |

## 附錄：之後要改用 AI_Novel_Writing 的檢查時

第一批不做。之後如果想用 AI_Novel_Writing 現有的時間與年齡、期限、關係線同場、能力限制、弧光承載檢查，可以把結構檔轉成它的 `outline_facts.json`，再在那邊跑 `novel check outline`；ai_story 本身不 import 它的程式。它的大綱事實也是一章一筆，所以一個節點直接對應一筆。轉換規則：

- `summary` 當 `event`。
- `changes` 有值 → `external_change` 取 `kind`（去重），`camera_test` 填 `true`。
- 選擇：`cause` 填 `cause_ref` 節點的 `summary`，`cause_chapter` 填那個節點的章號。
- 解法：`setup` 填 `setup_ref` 節點的 `summary`，`setup_chapter` 填那個節點的章號；`setup_ref` 空就填空字串和 `0`。
- 引文類欄位一律填空字串；`segment`、`anchor`、`irreversible_action` 填空字串，`raises`、`answers` 給空陣列，`reframes_prior` 填 `false`，最外層 `structure` 填 `none`。
- 第二批之前沒有的欄位（衝突、對峙等）不輸出，讀檔時本來就是選填。

轉換後若有現有檢查因為這些預設值誤報，實作時逐條確認後再排除。
