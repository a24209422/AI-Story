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

## 測試

```
python -m pytest
```
