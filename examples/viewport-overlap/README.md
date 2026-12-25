# Two overlapping viewport screenshots

These are actual 1024×720 screenshots of the U.S. Web Design System
[table component page](https://designsystem.digital.gov/components/table/),
captured in sandboxed Chrome for Testing 156 with downloaded static
assets replayed offline, scripts disabled, DPR 1. USWDS is a public-domain
[CC0 project](https://designsystem.digital.gov/about/contribute/).
The screenshots are unchanged, not mock imagery; no endorsement or
accessibility certification is implied.

| First (browser scrollY 180) | Second (browser scrollY 420) |
|---|---|
| ![USWDS table page at 180](first.png) | ![USWDS table page at 420](second.png) |

```sh
blindsight examples/viewport-overlap/first.png --overlap-with examples/viewport-overlap/second.png -f json
```

The result is `aligned`, offset **+240 pixels**, first geometric overlap
`[0,240,1024,720]`, second `[0,0,1024,480]`.
118 of 133 eligible informative tiles agree (mean matched tile RGB error
0), with six screen-fixed tiles excluded. Those matched tiles cover
49.2% of the geometric overlap, not every pixel.

[Result contract](../../docs/reference/viewport-overlap.md) and
[frozen benchmark across six public source families](../../benchmark/viewport-overlap/README.md).
