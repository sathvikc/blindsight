# Exact color measurements

[Chart source](https://commons.wikimedia.org/wiki/File:BarChartExampleHorizontal.PNG) by Webaware (2007 version; earlier chart by Urzumph). The original upload log explicitly identifies the 2007 image as self-made and public domain. The original PNG is copied without changes.

![Horizontal bar chart with eight purple bars](chart.png)

Run from the repository root with Blindsight installed:

```sh
blindsight examples/native-measurements/chart.png --measure-color-palette --palette-limit 4 --crop .30 .16 .61 .20 -f json
```

The leading exact sample is `#9999ff`, 1749 pixels in a 159 × 13 crop. This is not a chart data value. [Continue with runs and connectivity](../../docs/guides/exact-measurements.md).
