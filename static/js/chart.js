// Trang danh sách có một biểu đồ, Bảng làm việc có thể có nhiều.
document.querySelectorAll("[data-bars]").forEach((target) => {
  const bars = JSON.parse(target.dataset.bars);
  const style = getComputedStyle(document.documentElement);
  const ink = style.getPropertyValue("--tblr-secondary-color").trim();
  const line = style.getPropertyValue("--app-line").trim();
  const chart = echarts.init(target);
  chart.setOption({
    animation: false,
    textStyle: { fontFamily: style.getPropertyValue("--tblr-font-sans-serif"), color: ink },
    grid: { left: 8, right: 16, top: 24, bottom: 8, containLabel: true },
    // richText: chú giải dạng HTML dùng style nội tuyến nên bị CSP chặn.
    tooltip: { trigger: "axis", renderMode: "richText", axisPointer: { type: "shadow" } },
    xAxis: {
      type: "category",
      data: bars.map((bar) => bar.label.replace("Tháng ", "")),
      axisTick: { show: false },
      axisLine: { lineStyle: { color: line } },
      axisLabel: { color: ink },
    },
    yAxis: { type: "value", minInterval: bars.every((bar) => Number.isInteger(bar.value)) ? 1 : 0, splitLine: { lineStyle: { color: line } }, axisLabel: { color: ink } },
    series: [
      {
        type: "bar",
        name: target.dataset.measure,
        barMaxWidth: 32,
        data: bars.map((bar) => bar.value),
        itemStyle: { color: style.getPropertyValue("--tblr-primary").trim(), borderRadius: [4, 4, 0, 0] },
      },
    ],
  });
  chart.on("click", (event) => {
    const { url } = bars[event.dataIndex];
    if (url) window.location.assign(url);
  });
  window.addEventListener("resize", () => chart.resize());
});
