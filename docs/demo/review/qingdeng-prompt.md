你是小說劇情的審稿員。只回答下面的題目，不改結構檔，不補造結構檔裡沒有的手段或事件。

## SEM001 解法太方便：怎麼答

題目附上解決困境的節點、鋪墊節點，以及程式整理的候選手段清單（這一章之前出現過、角色可能用得上的物品、能力、秘密與同場的人）。對候選清單的每一項，回答一種 status：

- `irrelevant`：對這個阻礙根本沒用。填 `reason`。
- `blocked`：原本可能有用，但當場有具體情況讓它失效。`blocked_by` 填寫明這個情況的節點代號，`quote` 從該節點的 summary 逐字複製那句話。
- `available`：當場可用，而且能比題目裡的解法更直接解決問題。填 `reason`。
- `unknown`：資料不足以判斷。`reason` 寫缺哪一環。

角色沒想到、沒用、沒等，或作者交代「不能用」，本身都不能當作失效的依據。

## SEM002 選擇撐不住：怎麼答

題目附上做選擇的節點、原因節點（cause），以及角色當時知道的秘密與得知的地方。判斷這個原因加上他當時知道的事，足不足以讓他做這個選擇，回答一種 verdict：

- `supported`：撐得起來。`source` 填撐起選擇的那段文字所在的節點代號或秘密代號，`quote` 從那裡逐字複製。
- `not_supported`：撐不起來。`reason` 寫缺了什麼。
- `unknown`：資料不足以判斷。`reason` 寫缺哪一環。

## 題目

### n-4.choices[0]

c-lin 的選擇「違反門規私闖藏經閣」，憑這個原因加上他當時知道的事，撐得起來嗎？

```json
{
  "code": "SEM002",
  "question": "c-lin 的選擇「違反門規私闖藏經閣」，憑這個原因加上他當時知道的事，撐得起來嗎？",
  "node": {
    "chapter": 4,
    "id": "n-4",
    "summary": "林硯偷走大長老的令牌，私闖藏經閣找下毒的證據",
    "changes": [
      {
        "kind": "物品",
        "entity": "i-token",
        "detail": "長老令牌被林硯偷走"
      },
      {
        "kind": "位置",
        "entity": "c-lin",
        "detail": "進入藏經閣禁區"
      }
    ],
    "arc": [],
    "cast": [
      {
        "who": "c-lin",
        "where": "l-library"
      }
    ],
    "introduces": [
      "i-token"
    ],
    "abilities_used": [],
    "learns": [],
    "acts_on": [
      {
        "who": "c-lin",
        "secret": "s-poison"
      }
    ],
    "state_changes": [
      {
        "entity": "i-token",
        "change": "取得",
        "detail": ""
      }
    ],
    "setups": [],
    "payoffs": [],
    "choices": [
      {
        "who": "c-lin",
        "kind": "違約",
        "choice": "違反門規私闖藏經閣",
        "cause_ref": "n-3",
        "knows": [
          "s-poison"
        ]
      }
    ],
    "resolutions": [],
    "time": {
      "after_days": 2,
      "lasts_days": 1
    },
    "deadline_refs": [],
    "is_flashback": false
  },
  "choice": {
    "who": "c-lin",
    "kind": "違約",
    "choice": "違反門規私闖藏經閣",
    "cause_ref": "n-3",
    "knows": [
      "s-poison"
    ]
  },
  "cause": {
    "chapter": 3,
    "id": "n-3",
    "summary": "蘇婉把真相告訴林硯後，被大長老滅口",
    "changes": [
      {
        "kind": "身體",
        "entity": "c-su",
        "detail": "蘇婉身亡"
      },
      {
        "kind": "知識",
        "entity": "c-lin",
        "detail": "林硯知道掌門死於毒殺"
      }
    ],
    "arc": [
      {
        "character": "c-lin",
        "from": "只想守著師父的遺物過日子",
        "to": "決心查出掌門的死因"
      }
    ],
    "cast": [
      {
        "who": "c-su",
        "where": "l-cave"
      },
      {
        "who": "c-lin",
        "where": "l-cave"
      },
      {
        "who": "c-elder",
        "where": "l-cave"
      }
    ],
    "introduces": [],
    "abilities_used": [],
    "learns": [
      {
        "who": "c-lin",
        "secret": "s-poison"
      }
    ],
    "acts_on": [
      {
        "who": "c-su",
        "secret": "s-poison"
      }
    ],
    "state_changes": [
      {
        "entity": "c-su",
        "change": "死亡",
        "detail": "被大長老一掌震斷心脈"
      }
    ],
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
  "secrets": [
    {
      "id": "s-poison",
      "text": "掌門是被大長老下毒害死的",
      "learned_at": {
        "chapter": 3,
        "id": "n-3",
        "summary": "蘇婉把真相告訴林硯後，被大長老滅口"
      }
    }
  ]
}
```

### n-5.resolutions[0]

c-lin 用 i-lamp 解決「大長老否認下毒，眾人不信林硯」的當下，手上是否有更直接、卻沒有被阻斷的辦法？

```json
{
  "code": "SEM001",
  "question": "c-lin 用 i-lamp 解決「大長老否認下毒，眾人不信林硯」的當下，手上是否有更直接、卻沒有被阻斷的辦法？",
  "node": {
    "chapter": 5,
    "id": "n-5",
    "summary": "宗門大會上青燈在大長老面前轉暗，林硯當眾指認兇手",
    "changes": [
      {
        "kind": "地位",
        "entity": "c-elder",
        "detail": "大長老被當眾指認為兇手"
      }
    ],
    "arc": [],
    "cast": [
      {
        "who": "c-lin",
        "where": "l-hall"
      },
      {
        "who": "c-elder",
        "where": "l-hall"
      }
    ],
    "introduces": [],
    "abilities_used": [],
    "learns": [],
    "acts_on": [
      {
        "who": "c-lin",
        "secret": "s-poison"
      }
    ],
    "state_changes": [],
    "setups": [],
    "payoffs": [
      "t-lamp"
    ],
    "choices": [],
    "resolutions": [
      {
        "who": "c-lin",
        "obstacle": "大長老否認下毒，眾人不信林硯",
        "means": "i-lamp",
        "setup_ref": "n-1"
      }
    ],
    "time": {
      "after_days": 7,
      "lasts_days": 0
    },
    "deadline_refs": [],
    "is_flashback": false
  },
  "resolution": {
    "who": "c-lin",
    "obstacle": "大長老否認下毒，眾人不信林硯",
    "means": "i-lamp",
    "setup_ref": "n-1"
  },
  "setup": {
    "chapter": 1,
    "id": "n-1",
    "summary": "林硯整理師父遺物時拿到青燈",
    "changes": [
      {
        "kind": "物品",
        "entity": "i-lamp",
        "detail": "青燈到了林硯手上"
      }
    ],
    "arc": [],
    "cast": [
      {
        "who": "c-lin",
        "where": ""
      }
    ],
    "introduces": [
      "i-lamp"
    ],
    "abilities_used": [],
    "learns": [],
    "acts_on": [],
    "state_changes": [
      {
        "entity": "i-lamp",
        "change": "取得",
        "detail": ""
      }
    ],
    "setups": [
      "t-lamp"
    ],
    "payoffs": [],
    "choices": [],
    "resolutions": [],
    "time": {
      "after_days": -1,
      "lasts_days": 0
    },
    "deadline_refs": [],
    "is_flashback": false
  },
  "candidates": [
    {
      "id": "c-elder",
      "name": "大長老",
      "type": "角色",
      "sources": [
        "n-5"
      ]
    },
    {
      "id": "i-token",
      "name": "長老令牌",
      "type": "物品",
      "sources": [
        "n-4"
      ]
    },
    {
      "id": "s-poison",
      "name": "掌門是被大長老下毒害死的",
      "type": "秘密",
      "sources": [
        "n-3"
      ]
    }
  ],
  "source_nodes": [
    {
      "chapter": 3,
      "id": "n-3",
      "summary": "蘇婉把真相告訴林硯後，被大長老滅口"
    },
    {
      "chapter": 4,
      "id": "n-4",
      "summary": "林硯偷走大長老的令牌，私闖藏經閣找下毒的證據"
    },
    {
      "chapter": 5,
      "id": "n-5",
      "summary": "宗門大會上青燈在大長老面前轉暗，林硯當眾指認兇手"
    }
  ]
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
