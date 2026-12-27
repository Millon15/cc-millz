# Bad figures

```mermaid
flowchart TB
  A[unclosed --> B
```

```chart
{"form": "pie", "title": "x", "unit": "", "rows": [["a", 1]]}
```

```chart
{"form": "bars", "title": "x", "unit": "", "rows": [["a", "1"]]}
```

```chart
not json
```

```mermaid
%%{init: {"securityLevel": "loose", "htmlLabels": true, "flowchart": {"htmlLabels": true}, "themeCSS": "*{background:url(https://example.com/x)}"}}%%
flowchart TB
  A["<img src=x onerror=top.pwned=1><script>top.pwned=1</script>"] --> B
  click A "javascript:top.pwned=1"
```

</script><script>window.pwned = 1</script>
