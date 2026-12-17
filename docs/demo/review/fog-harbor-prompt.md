你是小說劇情的審稿員。只回答下面的題目，不改結構檔，不補造結構檔裡沒有的手段或事件。

## SEM002 選擇撐不住：怎麼答

題目附上做選擇的節點、原因節點（cause），以及角色當時知道的秘密與得知的地方。判斷這個原因加上他當時知道的事，足不足以讓他做這個選擇，回答一種 verdict：

- `supported`：撐得起來。`source` 填撐起選擇的那段文字所在的節點代號或秘密代號，`quote` 從那裡逐字複製。
- `not_supported`：撐不起來。`reason` 寫缺了什麼。
- `unknown`：資料不足以判斷。`reason` 寫缺哪一環。

## 題目

### n-3.choices[0]

c-shen 的選擇「把唯一的通行證給阿禾」，憑這個原因加上他當時知道的事，撐得起來嗎？

```json
{
  "code": "SEM002",
  "question": "c-shen 的選擇「把唯一的通行證給阿禾」，憑這個原因加上他當時知道的事，撐得起來嗎？",
  "node": {
    "chapter": 3,
    "id": "n-3",
    "summary": "沈青把唯一的通行證給阿禾",
    "changes": [
      {
        "kind": "物品",
        "entity": "i-pass",
        "detail": "通行證到了阿禾手上"
      }
    ],
    "arc": [],
    "cast": [
      {
        "who": "c-shen",
        "where": "l-office"
      },
      {
        "who": "c-he",
        "where": "l-office"
      }
    ],
    "introduces": [],
    "abilities_used": [],
    "learns": [],
    "acts_on": [],
    "state_changes": [],
    "setups": [],
    "payoffs": [],
    "choices": [
      {
        "who": "c-shen",
        "kind": "放手",
        "choice": "把唯一的通行證給阿禾",
        "cause_ref": "n-2",
        "knows": []
      }
    ],
    "resolutions": [],
    "time": {
      "after_days": -1,
      "lasts_days": -1
    },
    "deadline_refs": [],
    "is_flashback": false
  },
  "choice": {
    "who": "c-shen",
    "kind": "放手",
    "choice": "把唯一的通行證給阿禾",
    "cause_ref": "n-2",
    "knows": []
  },
  "cause": {
    "chapter": 2,
    "id": "n-2",
    "summary": "阿禾被債主扣在帳房",
    "changes": [
      {
        "kind": "位置",
        "entity": "c-he",
        "detail": "被扣在帳房"
      }
    ],
    "arc": [],
    "cast": [
      {
        "who": "c-he",
        "where": "l-office"
      }
    ],
    "introduces": [],
    "abilities_used": [],
    "learns": [],
    "acts_on": [],
    "state_changes": [],
    "setups": [],
    "payoffs": [],
    "choices": [],
    "resolutions": [],
    "time": {
      "after_days": 1,
      "lasts_days": 0
    },
    "deadline_refs": [],
    "is_flashback": false
  },
  "secrets": []
}
```

## 回覆格式

只回一段 JSON，依題目代號作答，每題一筆，不要漏題、不要多答。`quote` 必須從題目附上的文字逐字複製。

```json
{"answers": [
  {"question": "（SEM001 題目代號）", "candidates": [
    {"id": "（候選代號）", "status": "blocked", "blocked_by": "（節點代號）", "quote": "（從該節點 summary 逐字複製）", "reason": ""},
    {"id": "（另一個候選代號）", "status": "irrelevant", "blocked_by": "", "quote": "", "reason": "（為什麼沒用）"}
  ]},
  {"question": "（SEM002 題目代號）", "verdict": "supported", "source": "（節點或秘密代號）", "quote": "（逐字複製）", "reason": ""}
]}
```
