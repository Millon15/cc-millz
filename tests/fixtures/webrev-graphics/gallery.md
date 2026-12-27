# Gallery

Text before.

*Fig 1: a save before the fix*

```mermaid
sequenceDiagram
  participant B as Browser
  participant P as proxy.php
  B->>P: save
  Note over P: key replaced
  P-->>B: saved
```

*Fig 2: a save after the fix*

```mermaid
sequenceDiagram
  participant B as Browser
  participant P as proxy.php
  B->>P: save
  P-->>B: saved
```

*Fig 3: blast radius*

```mermaid
flowchart TB
  A["① Acctran handler"]:::changed -->|"acctran.a, acctran.u"| B[("② acctran")]
  B --> C["③ 支払い処理ハンドラー"]
  B --> D["④ a long label that has to stay inside of its own box without clipping at all"]
  C --> E["⑤ report"]
  D --> E
  classDef changed stroke-width:3px
```

1. The handler that changed.
2. The table it writes.
3. The payment job.
4. The long one.
5. The monthly report.

```mermaid
erDiagram
  booking ||--o{ booking_transaction : has
  booking { int bid PK }
```

```mermaid
stateDiagram-v2
  [*] --> PENDING
  PENDING --> PAID: captured
  PAID --> [*]
```

```chart
{"form": "bars", "title": "Slowest queries", "unit": "s", "rows": [
  ["search <b>x</b>", 12.4],
  ["支払い ①", 3.1],
  ["a long label, with a comma, that runs on and on", 0.4]
]}
```

```chart
{"form": "columns", "title": "Per day", "unit": "", "rows": [
  ["Mon", 4],
  ["Tue", 9],
  ["Wed", -2]
]}
```

```chart
{"form": "line", "title": "Latency", "unit": "ms", "rows": [
  ["10:00", 120],
  ["11:00", 340],
  ["12:00", 210]
]}
```

```chart
{"form": "share", "title": "Methods", "unit": "%", "rows": [
  ["card", 70],
  ["wallet", 30]
]}
```

```text
┌──┐ ascii stays
└──┘
```

> - quoted item
>
>   ```mermaid
>   flowchart LR
>     Q --> R
>   ```

End text.

```mermaid
flowchart LR
  X --> Y
  Y --> Z
```
