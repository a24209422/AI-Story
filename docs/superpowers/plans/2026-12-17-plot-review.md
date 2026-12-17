# 劇情語意檢查 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 用半自動流程請 LLM 回答兩種劇情判斷題（SEM001 解法太方便、SEM002 選擇撐不住），程式核對答案並存檔，lint 依答案檔報出語意警告，閘門要求先問過。

**Architecture:** `review.py` 從結構檔出題並算題目雜湊值；`review_answers.py` 讀寫答案檔並核對單題答案；`rules_review.py` 依答案產生 SEM 代號；`runLint` 多收一個答案檔參數，不給就整組略過（API 走這條）。`review-prompt`／`review-import` 兩個指令沿用 `prompt`／`import` 的模式。

**Tech Stack:** Python 3.11、jsonschema、pytest。不新增相依套件。

**Spec:** `docs/superpowers/specs/2026-12-17-plot-review-design.md`

## Global Constraints

- 縮排 2 個空白；函式與變數用 camelCase；模組檔名沿用既有的小寫底線（例如 `rules_review.py`）。
- 註解用正體中文，只寫「為什麼」。
- 程式不呼叫任何 LLM。
- 讀文字檔一律用 `loader.readText`（UTF-8、容許 BOM）；寫檔用 `encoding="utf-8"`，JSON 用 `ensure_ascii=False, indent=2`，結尾加換行。
- 指令的結束碼沿用 `cli.py`：0 通過、1 有錯誤或被擋、2 資料或檔案問題。結束碼 2 的訊息印到 stderr，不出現 Traceback。
- 每份 prompt 最多 10 題（`MAX_QUESTIONS = 10`）。
- 代號：SEM000 語意檢查沒問過或答案已失效；SEM001 解法太方便；SEM002 選擇撐不住。
- API 的回應不能有任何改變：`runLint` 不給答案檔時，結果與 JSON 輸出和現在完全相同。
- `README.md`、`docs/demo.md` 在開工時有作者還沒 commit 的修改。Task 6 改這兩個檔案前先跑 `git status`；若仍有不是本計畫造成的修改，停下來問作者，不要把作者的修改一起 commit。
- 測試指令：`python -m pytest -q`。開工時 200 個測試全過。

## Review Focus

1. **作者同意節點後，語意答案不該失效**：同意只改 `approved`、`basis`，劇情沒變。題目內容裡的節點要拿掉這兩個欄位（Task 1 的 `test_hashIgnoresApproval`）。
2. **LLM 引用時多了頭尾空白或換行**：去掉頭尾空白後再比對，中間的字仍要逐字相同（Task 2 的 `test_quoteStripped`）。
3. **作者手改答案檔改壞了型別**（例如 `answers` 寫成陣列）：`lint` 結束碼 2，訊息指出檔名，不出現 Traceback（Task 3 的 `test_lintBadReviewFileExit2`）。
4. **結構檔還不存在就跑 `review-prompt`**：結束碼 2，訊息指出檔名（Task 4 的 `test_reviewPromptMissingPlan`）。
5. **同一份回覆匯入兩次**：第二次每題都以「不是這一批的題目」作廢，答案檔不變（Task 5 的 `test_importTwice`）。

---

### Task 1: 出題與題目雜湊值

**Files:**
- Modify: `ai_story/loader.py`（`Project` 加 `worldData`，`loadProject` 填入）
- Modify: `ai_story/workspace.py`（`Workspace.project` 傳入 `worldData`）
- Create: `ai_story/review.py`
- Test: `tests/test_review_questions.py`

**Interfaces:**
- Produces:
  - `Project.worldData: dict`（dataclass 欄位，預設 `field(default_factory=dict)`；設定庫未整理的原始資料）
  - `@dataclass(frozen=True) class Question`：`key: str`（例如 `"n-5.resolutions[0]"`）、`code: str`（`"SEM001"`／`"SEM002"`）、`nodeId: str`、`chapter: int`、`payload: dict`（交給 LLM 的全部內容）、`candidateIds: tuple[str, ...]`（SEM002 為空）、`quotable: dict[str, str]`（可以當作依據的代號 → 引用必須出自的文字）；`@property hash -> str`
  - `buildQuestions(project: Project) -> list[Question]`：已排序

- [ ] **Step 1: 寫失敗的測試**

測試用 `conftest.makeProject`。`worldData` 要另外設定：`project.worldData = {"entities": [...], "secrets": [...]}`。

```python
def test_resolutionAndChoiceQuestions():
  # n-1 介紹 i-x；n-2 用 i-y 解決困境，c-b 同場；n-3 有一個選擇
  keys = [q.key for q in buildQuestions(project)]
  assert keys == ["n-2.resolutions[0]", "n-3.choices[0]"]
  assert [q.code for q in buildQuestions(project)] == ["SEM001", "SEM002"]

def test_naturalOrder():
  # n-10（第 10 章）與 n-5（第 5 章）都有解法
  assert [q.key for q in buildQuestions(project)] == ["n-5.resolutions[0]", "n-10.resolutions[0]"]

def test_candidatesCollected():
  # 解法角色 c-a、means i-y；之前出現：introduces i-x（n-1）、取得 i-z（n-1、n-2 兩次）、
  # c-a 的能力 a-fly、c-a 得知 s-1、本章 cast 有 c-b
  q = buildQuestions(project)[0]
  assert q.candidateIds == ("a-fly", "c-b", "i-x", "i-z", "s-1")
  item = next(c for c in q.payload["candidates"] if c["id"] == "i-z")
  assert item["sources"] == ["n-1", "n-2"]
  assert item["name"] == "銅鏡"           # 取自 worldData entities[].name

def test_candidatesExcluded():
  # means 本身、之前死亡的 c-b、之前「失去」且之後沒再「取得」的 i-x、
  # 本章之後（同章或後章）才出現的手段
  assert buildQuestions(project)[0].candidateIds == ()

def test_noCandidatesNoQuestion():
  # 解法沒有任何候選時不出 SEM001
  assert [q.code for q in buildQuestions(project)] == []

def test_priorNodesAreDataOnly():
  # prior 節點有解法 → 不出題；prior 節點的 introduces 仍列為候選
  ...

def test_secretCandidateUsesSecretText():
  # 秘密的 name 取 secrets[].text

def test_choicePayload():
  # cause_ref 指向 n-1；knows ["s-1"]，c-a 在 n-2 learns s-1
  q = ...  # SEM002
  assert q.payload["cause"]["id"] == "n-1"
  assert q.payload["secrets"] == [{"id": "s-1", "text": "…", "learned_at": {"chapter": 2, "id": "n-2", "summary": "…"}}]
  assert set(q.quotable) == {"n-3", "n-1", "s-1"}   # 做選擇的節點、原因節點、秘密

def test_hashChangesWithAttachedNode():
  # 改原因節點的 summary → hash 變；改無關節點 → hash 不變

def test_hashIgnoresApproval():
  # 只改做選擇節點的 approved 與 basis.refs → hash 不變
```

- [ ] **Step 2: 跑測試，確認失敗**

Run: `python -m pytest tests/test_review_questions.py -q`
Expected: FAIL（`ModuleNotFoundError: ai_story.review`）

- [ ] **Step 3: 實作**

`loader.py`：`loadProject` 改用 `readWorldData`＋`parseWorld`，把原始資料放進 `Project.worldData`。`buildProject`（API 用）不必填。`workspace.py` 的 `Workspace.project` 傳入 `self.worldData`。

`review.py` 的規則：

- **出題範圍**：只對 `project.nodes` 出題，`priorNodes` 只當資料，從 `project.allNodes` 取。
- **附上的節點**：一律用 `plotNode(node)`，也就是去掉 `basis`、`approved` 的副本。
- **SEM001 的 payload**：`{"code", "question", "node", "resolution", "setup", "candidates", "source_nodes"}`。
  - `setup`：`setup_ref` 指向的節點，找不到或空字串就是 `None`。
  - `source_nodes`：每個候選出處節點的 `{"chapter", "id", "summary"}`，依章號排序、不重複。
- **SEM001 的候選**：只看章號小於本章的節點，以及本章的 `cast`。
  - 收錄：`introduces` 全部；`state_changes` 為「取得」的 entity；`abilities_used` 裡 `who` 是解法角色或本章 cast 成員的 `ability`；解法角色 `learns` 的 secret；本章 cast 中解法角色以外的 `who`。
  - 排除：`means` 本身；之前有「死亡」的 entity；之前最後一次「取得／失去」是「失去」的 entity。
  - 同一代號合併成一項，`sources` 依章號排序，依代號排序輸出。
  - 每一項為 `{"id", "name", "type", "sources"}`：`name` 取 `worldData` 的 `entities[].name` 或 `secrets[].text`，沒有就填空字串；`type` 取 `world.entities` 的值，秘密填 `"秘密"`。
- **SEM002 的 payload**：`{"code", "question", "node", "choice", "cause", "secrets"}`。
  - `secrets` 每項為 `{"id", "text", "learned_at"}`。`learned_at` 是 `who` 在本章之前 `learns` 這個秘密的第一個節點（`chapter`、`id`、`summary`），找不到就是 `None`。
- **`quotable` 的對應文字**：節點代號對到 `summary`；SEM002 的做選擇節點另外接上它所有 `choices[].choice`（以換行串接）；秘密代號對到 `text`。
  - SEM001 的 `quotable`：做解法的節點、鋪墊節點、全部 `source_nodes`。
  - SEM002 的 `quotable`：做選擇的節點、原因節點、全部秘密。
- **`question` 文字**（固定字串）：
  - SEM001：「{who} 用 {means} 解決「{obstacle}」的當下，手上是否有更直接、卻沒有被阻斷的辦法？」
  - SEM002：「{who} 的選擇「{choice}」，憑這個原因加上他當時知道的事，撐得起來嗎？」
- **`hash`**：`hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()`
- **排序**：依 `(chapter, 0 if resolutions else 1, index)`。

- [ ] **Step 4: 跑測試，確認通過**

Run: `python -m pytest -q`
Expected: 全部 PASS（既有 200 個不受影響）

- [ ] **Step 5: Commit**

```bash
git add ai_story/review.py ai_story/loader.py ai_story/workspace.py tests/test_review_questions.py
git commit -m "feat: build plot review questions with content hashes"
```

---

### Task 2: 答案檔與單題核對

**Files:**
- Create: `ai_story/review_answers.py`
- Test: `tests/test_review_answers.py`

**Interfaces:**
- Consumes: `Question`（Task 1）
- Produces:
  - `reviewPath(planPath: Path) -> Path`：`vol1.json` → `vol1.review.json`
  - `reviewBackupRoot(planPath: Path) -> Path`：`vol1.json` → `vol1.review`（資料夾）
  - `@dataclass class ReviewStore`：`path: Path`、`exists: bool`、`prior: list[str]`、`asked: dict[str, str]`（題目代號 → 雜湊值）、`answers: dict[str, dict]`（題目代號 → `{"hash", "answer"}`）
    - `validAnswer(self, question: Question) -> dict | None`：雜湊值相符才回傳 answer
  - `loadStore(planPath: Path, priorPaths: list[Path]) -> ReviewStore`：檔案不存在時回傳空的、`exists=False`、`prior` 為目前的 prior 檔名；格式壞掉或 prior 不符時 `raise DataError`
  - `saveStore(store: ReviewStore) -> None`
  - `checkAnswer(question: Question, answer: Any) -> str | None`：合格回傳 `None`，不合格回傳一句作廢原因

答案檔格式（`REVIEW_FILE_SCHEMA`，用 jsonschema 驗證，`additionalProperties: False`）：

```json
{"schema": "review/1", "prior": ["vol0.json"], "asked": {"n-5.resolutions[0]": "<sha256>"},
 "answers": {"n-4.choices[0]": {"hash": "<sha256>", "answer": {...}}}}
```

LLM 單題答案的格式（`checkAnswer` 檢查的對象）：

- SEM001：`{"question": key, "candidates": [{"id", "status", "blocked_by", "quote", "reason"}]}`，`status` ∈ `irrelevant`／`blocked`／`available`／`unknown`
- SEM002：`{"question": key, "verdict", "source", "quote", "reason"}`，`verdict` ∈ `supported`／`not_supported`／`unknown`
- 不需要的欄位允許是空字串或省略。

- [ ] **Step 1: 寫失敗的測試**

```python
def test_missingStoreIsEmpty(tmp_path):
  store = loadStore(tmp_path / "vol2.json", [tmp_path / "vol1.json"])
  assert (store.exists, store.prior, store.asked, store.answers) == (False, ["vol1.json"], {}, {})

def test_saveAndLoadRoundTrip(tmp_path): ...

def test_priorMismatch(tmp_path):
  # 存檔時 prior ["vol1.json"]，讀檔時沒給 --prior
  with pytest.raises(DataError, match="--prior vol1.json"):
    loadStore(planPath, [])

def test_priorOrderIgnored(tmp_path):
  # prior 依檔名排序後比對，給的順序不同仍算相符

def test_badStoreFormat(tmp_path):
  # answers 寫成陣列 → DataError，訊息含檔名

def test_validAnswerNeedsMatchingHash(): ...

# checkAnswer：每條規則各一個作廢案例，外加合格案例
def test_sem001Valid(): assert checkAnswer(q, goodAnswer) is None
def test_sem001MissingCandidate(): assert "沒有作答" in checkAnswer(q, ...)
def test_sem001ExtraCandidate(): assert "不在候選清單" in checkAnswer(q, ...)
def test_badStatus(): ...
def test_blockedByNotAttached(): ...
def test_quoteNotVerbatim(): ...
def test_quoteStripped(): assert checkAnswer(q, answerWithQuote("  " + quote + "\n")) is None
def test_reasonRequired():  # irrelevant／available／unknown／not_supported 的 reason 空白 → 作廢
def test_sem002SourceIsSecret(): # source 是秘密代號，quote 取自秘密 text → 合格
def test_answerNotObject(): assert checkAnswer(q, "是") is not None
```

- [ ] **Step 2: 跑測試，確認失敗**

Run: `python -m pytest tests/test_review_answers.py -q`
Expected: FAIL（`ModuleNotFoundError`）

- [ ] **Step 3: 實作**

- prior 比對：用 `sorted(p.name for p in priorPaths)` 和 `sorted(store["prior"])` 比較。
- 不符時的 DataError 訊息：「{答案檔} 是用 --prior {清單} 問的，這次也要給同樣的 --prior；要換前幾卷，請刪掉答案檔重新問」。清單為空時寫「沒有 --prior」。
- 檔案壞掉的訊息格式比照 `loader.loadDecisions`。

- [ ] **Step 4: 跑測試，確認通過**

Run: `python -m pytest -q`
Expected: 全部 PASS

- [ ] **Step 5: Commit**

```bash
git add ai_story/review_answers.py tests/test_review_answers.py
git commit -m "feat: review answer file and per-question answer checks"
```

---

### Task 3: lint 報出語意檢查結果

**Files:**
- Create: `ai_story/rules_review.py`
- Modify: `ai_story/findings.py`、`ai_story/lint.py`、`ai_story/report.py`、`ai_story/decisions.py`、`ai_story/cli.py`（`lint` 指令）
- Test: `tests/test_rules_review.py`；修改 `tests/test_lint.py`、`tests/test_cli.py`

**Interfaces:**
- Consumes: `buildQuestions`、`Question`（Task 1）；`ReviewStore`、`loadStore`（Task 2）
- Produces:
  - `@dataclass(frozen=True) class PendingItem`：`chapter: int`、`node: str`、`key: str`、`reason: str`
  - `reviewFindings(project: Project, store: ReviewStore) -> tuple[list[Finding], list[PendingItem]]`
  - `@dataclass class ReviewSummary`：`pending: list[PendingItem]`、`skipped: bool`
  - `LintResult.review: ReviewSummary | None = None`
  - `runLint(project: Project, gate: bool, store: ReviewStore | None = None) -> LintResult`

- [ ] **Step 1: 寫失敗的測試**

```python
# tests/test_rules_review.py
def test_unansweredGivesSem000PerNode():
  # n-2 有兩個 resolution 都沒答 → 一筆 SEM000，訊息列出兩個題目代號
  assert [(f.code, f.node) for f in findings] == [("SEM000", "n-2")]
  assert "n-2.resolutions[0]" in findings[0].message and "n-2.resolutions[1]" in findings[0].message

def test_staleAnswerGivesSem000(): ...
def test_availableGivesSem001():
  assert findings[0].code == "SEM001" and "i-x" in findings[0].message
def test_unknownGoesPending():
  # 沒有 available、有 unknown → 無 finding，pending 一筆，reason 是 LLM 的 reason
def test_notSupportedGivesSem002(): ...
def test_supportedNothing(): assert reviewFindings(project, store) == ([], [])

# tests/test_lint.py
def test_noStoreSkipsReview():
  result = runLint(projectWithChoice, gate=True)
  assert result.review is None and result.errors == []

def test_gateSem000IsError():
  result = runLint(projectWithChoice, gate=True, store=emptyStore)
  assert [f.code for f in result.errors] == ["SEM000"]

def test_draftSem000IsWarning(): ...

def test_reviewSkippedOnPlanErrors():
  # PLAN002 錯誤 + 有題目 → 沒有任何 SEM 代號，review.skipped is True
def test_gateOnlyPlan005DoesNotSkip():
  # 只有 PLAN005（閘門才是錯誤）→ 語意規則照跑

def test_acceptSem001():
  # decisions accepts [{"code": "SEM001", "node": "n-2"}] → 進 accepted

def test_reportPendingSection():
  lines = formatText(result).splitlines()
  assert "待核對：" in lines
  assert "第2章 n-2 n-2.resolutions[0]：缺 n-1 之後誰拿著鑰匙" in lines
  assert lines[-1] == "錯誤 0、警告 0、已接受 0、待核對 1"

def test_reportSkippedLine():
  assert "語意檢查略過：先修錯誤" in formatText(result)

def test_jsonUnchangedWithoutReview():
  data = json.loads(formatJson(runLint(project, gate=False)))
  assert "pending" not in data and "review_skipped" not in data

def test_jsonPending():
  data = json.loads(formatJson(resultWithPending))
  assert data["pending"] == [{"chapter": 2, "node": "n-2", "question": "n-2.resolutions[0]", "reason": "…"}]
  assert data["review_skipped"] is False

def test_parseAcceptSem(): assert parseAccept("SEM001@n-5") == {"code": "SEM001", "node": "n-5"}
def test_parseAcceptSem000Refused():
  with pytest.raises(ValueError): parseAccept("SEM000@n-5")

# tests/test_cli.py
def test_lintBadReviewFileExit2(tmp_path, capsys):
  # 在複製的範例旁寫壞掉的 vol1.review.json → 結束碼 2，stderr 含 "vol1.review.json"，沒有 Traceback
def test_lintPriorMismatchExit2(tmp_path, capsys): ...
```

既有的 `test_exampleDraft`、`test_exampleAfterApprovalPasses` 會因為 fog-harbor 還沒有答案檔而多出 SEM000。這兩個測試留到 Task 6 補答案檔後再改，這個 task 先標 `@pytest.mark.skip(reason="Task 6 補範例答案檔後恢復")`。

- [ ] **Step 2: 跑測試，確認失敗**

Run: `python -m pytest tests/test_rules_review.py tests/test_lint.py tests/test_cli.py -q`
Expected: FAIL

- [ ] **Step 3: 實作**

- **`findings.py`**：`DRAFT_SEVERITY` 加入 `"SEM000": WARNING, "SEM001": WARNING, "SEM002": WARNING`；`GATE_SEVERITY` 加入 `"SEM000": ERROR`。`ACCEPTABLE_CODES` 的算法不動。
- **`decisions.py`**：`ACCEPT_PATTERN = re.compile(r"^((?:PLAN|SEM)\d{3})@(\S+)$")`；錯誤訊息的例子不變。
- **`rules_review.py`**：
  - SEM000 每個節點一筆，訊息「語意檢查還沒問過或答案已失效：{題目代號以、串接}」。
  - SEM001 每題一筆，訊息「{key}：用 {means} 解決困境，但 {name}（{id}）當場可用：{reason}」；有多個 available 時以「；」串接。
  - SEM002 訊息「{key}：選擇撐不住：{reason}」。
  - pending：SEM001 取第一個 unknown 的 `「{id}：{reason}」`；SEM002 取 reason。
- **`lint.py`**：
  - 先跑 `RULES`。`store` 不是 `None` 時，用 `DRAFT_SEVERITY` 判斷 PLAN 規則是否有錯誤：有錯誤就 `ReviewSummary(pending=[], skipped=True)`；沒有錯誤就把 `reviewFindings` 的 findings 併入，再走同一套嚴重程度與 accepted 分類。
  - `store` 是 `None` 時，`review` 維持 `None`。
- **`report.py`**：
  - `formatText`：在統計列前，`review.skipped` 時加一行「語意檢查略過：先修錯誤」；有 pending 時加「待核對：」一行，接著每項一行「第{chapter}章 {node} {key}：{reason}」。
  - `review` 不是 `None` 時，統計列尾端加「、待核對 {n}」。
  - `resultToDict`：只在 `review` 不是 `None` 時加 `pending`、`review_skipped`。
- **`cli.py`**：`runLintCommand` 在 `project` 不是 `None` 時呼叫 `loadStore(args.plan, args.prior)`，再把 store 傳給 `runLint`；`DataError` 照既有方式回結束碼 2。

- [ ] **Step 4: 跑測試，確認通過**

Run: `python -m pytest -q`
Expected: 全部 PASS（兩個暫時 skip），API 測試照舊通過

- [ ] **Step 5: Commit**

```bash
git add ai_story/rules_review.py ai_story/findings.py ai_story/lint.py ai_story/report.py ai_story/decisions.py ai_story/cli.py tests/test_rules_review.py tests/test_lint.py tests/test_cli.py
git commit -m "feat: lint reports plot review results; gate requires review"
```

---

### Task 4: `ai-story review-prompt`

**Files:**
- Create: `ai_story/review_prompt.py`
- Modify: `ai_story/cli.py`
- Test: `tests/test_review_prompt.py`

**Interfaces:**
- Consumes: `buildQuestions`（Task 1）；`loadStore`、`saveStore`（Task 2）；`runLint`（Task 3）
- Produces:
  - `MAX_QUESTIONS = 10`
  - `@dataclass class ReviewPromptOutcome`：`text: str | None`、`asked: list[str]`、`remaining: int`、`lintErrors: list[Finding]`
  - `buildReviewPrompt(planPath: Path, priorPaths: list[Path]) -> ReviewPromptOutcome`：結構檔不存在時 `raise DataError`
  - CLI：`review-prompt plan [--prior ...] [-o OUTPUT]`

- [ ] **Step 1: 寫失敗的測試**

```python
def test_reviewPromptMissingPlan(tmp_path, capsys):
  assert main(["review-prompt", str(tmp_path / "vol1.json")]) == 2
  assert "vol1.json" in capsys.readouterr().err

def test_refusesOnLintErrors(tmp_path, capsys):
  # 範例改出 PLAN002 → 結束碼 1，輸出含「先修錯誤」，沒有寫答案檔

def test_promptContents(tmp_path):
  # fog-harbor 複本：每個題目代號都在 prompt 裡；含判斷規則句
  # 「角色沒想到、沒用、沒等，或作者交代「不能用」，本身都不能當作失效的依據」；
  # 含輸出格式說明與 "answers"
def test_recordsAsked(tmp_path):
  # 答案檔被寫出，asked 的鑰匙等於出題代號，值等於 question.hash；prior 記錄目前的 --prior 檔名
def test_maxTenQuestions(tmp_path, capsys):
  # 造 12 題 → prompt 只含前 10 題，終端機印「還有 2 題，匯入後再跑一次」
def test_skipsAnswered(tmp_path):
  # 已有有效答案的題目不再出
def test_allAnswered(tmp_path, capsys):
  assert main([...]) == 0
  assert "語意檢查都問過了" in capsys.readouterr().out   # 且沒寫 -o 檔案
def test_askedMerged(tmp_path):
  # 跑兩次：第二次同一題以新雜湊值覆蓋，其他題保留
```

- [ ] **Step 2: 跑測試，確認失敗**

Run: `python -m pytest tests/test_review_prompt.py -q`
Expected: FAIL

- [ ] **Step 3: 實作**

- 用 `loadProject` 讀檔；結構檔不存在時先檢查並 `raise DataError(f"找不到 {planPath}，請先寫好結構檔")`。
- schema 錯誤或 `runLint(project, False)` 有錯誤時，回傳 `lintErrors`，不寫檔。
- 沒有有效答案的題目取前 `MAX_QUESTIONS` 題；`store.asked` 以 key 合併覆蓋；`store.prior` 設成目前的 prior 檔名；`saveStore`。
- prompt 的段落：
  1. 角色：「你是小說劇情的審稿員，只回答下面的題目，不改結構檔，不補造結構檔裡沒有的手段或事件。」
  2. SEM001 的判斷規則：四種 status 的意思（照規格第 2 節的表），以及 AI_Novel_Writing 的規則句（見測試）。
  3. SEM002 的判斷規則：三種 verdict 的意思。
  4. 題目：每題一節，標題是題目代號，`question` 文字，加上 payload 的 JSON 區塊。
  5. 輸出格式：只回一段 JSON `{"answers": [...]}`，附兩種題型各一個範例；`quote` 要從題目附上的文字逐字複製。
- CLI 輸出：
  - 有 lintErrors：印錯誤列與「先修錯誤再做語意檢查」，結束碼 1。
  - 沒有題目：印「語意檢查都問過了」，結束碼 0。
  - 其他：照 `prompt` 指令的方式輸出；`remaining > 0` 時印「還有 {n} 題，匯入後再跑一次」，結束碼 0。

- [ ] **Step 4: 跑測試，確認通過**

Run: `python -m pytest -q`
Expected: 全部 PASS

- [ ] **Step 5: Commit**

```bash
git add ai_story/review_prompt.py ai_story/cli.py tests/test_review_prompt.py
git commit -m "feat: review-prompt command"
```

---

### Task 5: `ai-story review-import`

**Files:**
- Create: `ai_story/review_import.py`
- Modify: `ai_story/reply.py`（抽出 `newBackupDir`）、`ai_story/cli.py`
- Test: `tests/test_review_import.py`

**Interfaces:**
- Consumes: Task 1–4 的全部介面；`reply.extractJson`
- Produces:
  - `newBackupDir(root: Path, now: datetime) -> Path`（在 `reply.py`，`makeBackup` 改用它；同一秒重複時加 `-2`、`-3`……，行為不變）
  - `@dataclass class ReviewImportOutcome`：`backupDir: Path`、`accepted: list[str]`、`rejected: list[tuple[str, str]]`（題目代號，原因）、`project: Project`、`store: ReviewStore`
  - `importReview(replyPath: Path, planPath: Path, priorPaths: list[Path], now: datetime) -> ReviewImportOutcome`
  - CLI：`review-import reply plan [--prior ...]`

- [ ] **Step 1: 寫失敗的測試**

```python
def test_importAcceptsValid(tmp_path, capsys):
  # review-prompt → 依題目造合格回覆（外面包說明文字與 ```json）→ review-import
  # 答案寫進答案檔、從 asked 移除；輸出「收下 2 題、作廢 0 題」；最後印 lint 報告
def test_importRejectsInvalid(tmp_path, capsys):
  # 一題 quote 不是原文 → 作廢、留在 asked；輸出含題目代號與原因
def test_notInAsked(tmp_path): # 回覆裡有 asked 以外的題目代號 → 作廢「不是這一批的題目」
def test_duplicateAnswer(tmp_path): # 同一題答兩次 → 兩筆都作廢
def test_questionChangedSinceAsked(tmp_path):
  # review-prompt 後改了原因節點的 summary → 這題作廢「題目在問了之後改過」
def test_importTwice(tmp_path): # 同一份回覆匯入兩次，第二次全部作廢，答案檔內容不變
def test_dropsAnswersForRemovedQuestions(tmp_path):
  # 答案檔裡有結構檔已沒有的題目代號 → 匯入後被清掉
def test_backupAlways(tmp_path): # 全部作廢時仍在 vol1.review/<時間>/reply.txt 備份
def test_noJsonExit2(tmp_path, capsys): # 回覆抽不出 JSON → 結束碼 2
def test_exitCodeFollowsLint(tmp_path): # 匯入後 lint 有錯誤 → 結束碼 1
```

- [ ] **Step 2: 跑測試，確認失敗**

Run: `python -m pytest tests/test_review_import.py tests/test_reply.py -q`
Expected: 新測試 FAIL，`test_reply.py` 照舊 PASS

- [ ] **Step 3: 實作**

- 順序：`loadProject` → `loadStore` → 讀回覆 → `newBackupDir(reviewBackupRoot(planPath), now)` 寫入 `reply.txt` → `extractJson` → 逐題處理 → 清掉不存在題目的答案 → `saveStore`。
- 回覆的 `answers` 不是陣列：視為抽不出答案，`raise DataError`（結束碼 2）。
- 作廢原因的固定字串：「不是這一批的題目」「同一題答了不只一次」「題目在問了之後改過」，以及 `checkAnswer` 回傳的原因。
- 收下的答案存成 `{"hash": question.hash, "answer": answer}`，並從 `asked` 移除。
- CLI 輸出：「LLM 的原始回覆已備份到 {dir}」「收下 {n} 題、作廢 {m} 題」，每筆作廢一行「  {key}：{reason}」，接著印 `runLint(project, False, store)` 的報告。結束碼同 `lint`。

- [ ] **Step 4: 跑測試，確認通過**

Run: `python -m pytest -q`
Expected: 全部 PASS

- [ ] **Step 5: Commit**

```bash
git add ai_story/review_import.py ai_story/reply.py ai_story/cli.py tests/test_review_import.py
git commit -m "feat: review-import command"
```

---

### Task 6: 範例答案檔（真的 LLM 回覆）與文件

**Files:**
- Create: `examples/fog-harbor/vol1.review.json`、`examples/qingdeng/vol1.review.json`
- Create: `docs/demo/review/fog-harbor-prompt.md`、`docs/demo/review/fog-harbor-reply.txt`、`docs/demo/review/qingdeng-prompt.md`、`docs/demo/review/qingdeng-reply.txt`
- Modify: `tests/test_cli.py`（恢復 Task 3 暫時 skip 的兩個測試）、`README.md`、`ai_story/cli.py` 的模組 docstring
- 備份資料夾 `examples/*/vol1.review/` 不 commit：加進 `.gitignore`

- [ ] **Step 1: 確認作者的未 commit 修改**

Run: `git status --short README.md docs/demo.md`
如果仍有不是本計畫造成的修改，停下來問作者。

- [ ] **Step 2: 產生題目**

Run: `ai-story review-prompt examples/fog-harbor/vol1.json -o docs/demo/review/fog-harbor-prompt.md`，qingdeng 照做。
Expected: 兩份 prompt。若某個範例沒有任何題目（印出「語意檢查都問過了」），就不建那個範例的 prompt、reply 與答案檔，並在 README 註明原因。

- [ ] **Step 3: 取得真的 LLM 回覆**

開一個新的 subagent，只給它 prompt 檔的全文，請它照 prompt 作答，不給專案的其他內容。把它的原始回覆原樣存成 `*-reply.txt`，並記下所用模型的名稱，Step 6 要寫進 README。

- [ ] **Step 4: 匯入**

Run: `ai-story review-import docs/demo/review/fog-harbor-reply.txt examples/fog-harbor/vol1.json`，qingdeng 照做。
Expected: 全部收下。有作廢的題目時，照實記錄作廢原因，再跑一次 `review-prompt`／取得回覆／`review-import`，直到沒有作廢；每一輪的 prompt 和回覆都保留，檔名加 `-2`、`-3`。

- [ ] **Step 5: 恢復 CLI 測試**

拿掉 Task 3 加的 skip。依實際答案修改 `test_exampleDraft`、`test_exampleAfterApprovalPasses` 的預期統計列：LLM 答出的 SEM 警告與待核對照實計入。`test_exampleAfterApprovalPasses` 修改的只有 `approved` 和 `basis.refs`，閘門應該照樣通過（Review Focus 第 1 點）。另外加一個測試：在範例複本上改 n-3 的 `summary`，閘門出現 SEM000。

Run: `python -m pytest -q`
Expected: 全部 PASS，沒有 skip

- [ ] **Step 6: 寫文件**

- `README.md` 加「劇情語意檢查」一節：
  - 四個指令的流程（照規格第 1 節）；
  - 兩種題型；
  - 「待核對」的意思；
  - `--prior` 要跟答案檔一致；
  - 改過附上的節點要重新問。
- 「真的可用／模擬」對照表加一列：指令可用且有自動測試；範例答案檔是用哪個模型實際回答的，連到 `docs/demo/review/`。
- 限制加兩點：
  - 判斷取決於 `summary` 寫得多細，一行摘要常常只能答「待核對」；
  - API 的閘門不要求語意檢查，API 若成為作者實際使用的入口，要另外做答案的儲存與上傳端點。
- `cli.py` 的模組 docstring 加上 `review-prompt`／`review-import`。
- `.gitignore` 加 `*.review/`。

- [ ] **Step 7: Commit**

```bash
git add examples/fog-harbor/vol1.review.json examples/qingdeng/vol1.review.json docs/demo/review tests/test_cli.py README.md ai_story/cli.py .gitignore
git commit -m "docs: plot review example answers from a real LLM round; README"
```
