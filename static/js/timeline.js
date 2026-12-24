// Biểu đồ đường theo thời gian. Mỗi đơn vị một khung riêng, chung trục thời gian: hai đơn vị trên
// cùng một trục đứng thì không so được. Bảng số liệu bên dưới có đủ các con số.
// Không khai báo tên `top` ở cấp file: trùng với `window.top` thì trình duyệt từ chối cả file.
const CHART = { legend: 24, name: 28, plot: 220, gap: 52, bottom: 8 };
// Màu theo thứ tự cố định, đã kiểm người mù màu phân biệt được hai màu liền nhau.
const COLORS = [
  "#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647",
];
const SYMBOLS = ["circle", "rect", "triangle", "diamond"];
const MANY_POINTS = 80;
const numbers = new Intl.NumberFormat("en-US", { maximumFractionDigits: 3 });

function units(series) {
  return [...new Set(series.map((item) => item.unit))];
}

function firstGrid(series) {
  return CHART.name + (series.length > 1 ? CHART.legend : 0);
}

// Mức ngưỡng của luật bảo trì; chỉ có nghĩa trên số đo đầu tiên (giá trị).
function limitLine(limits, ink) {
  return {
    symbol: "none",
    silent: true,
    lineStyle: { type: "dashed", width: 1.5, color: "#da1e28" },
    label: {
      position: "insideEndTop",
      color: ink,
      formatter: ({ value }) => `Ngưỡng ${numbers.format(value)}`,
    },
    data: limits.map((value) => ({ yAxis: value })),
  };
}

function options(data, measure, width) {
  const style = getComputedStyle(document.documentElement);
  const ink = style.getPropertyValue("--tblr-secondary-color").trim();
  const line = style.getPropertyValue("--app-line").trim();
  const names = units(data.series);
  // Khung nào cũng cùng hai đầu thời gian, để nhìn thẳng cột so được các khung.
  // Mốc dạng ISO nên so chữ được.
  const times = data.series
    .flatMap((item) => [item.points[0][0], item.points[item.points.length - 1][0]])
    .sort();
  // Trục chỉ tự giãn theo điểm đo; ngưỡng nằm ngoài khoảng đó thì phải nới trục mới thấy.
  const limitsOf = (unit) =>
    measure === 0
      ? data.series.filter((item) => item.unit === unit).flatMap((item) => item.limits)
      : [];
  const bound = (unit, pick, edge) =>
    limitsOf(unit).length ? (range) => pick(range[edge], ...limitsOf(unit)) : null;
  const place = (index) => firstGrid(data.series) + index * (CHART.plot + CHART.gap);
  return {
    animation: false,
    color: COLORS,
    textStyle: { fontFamily: style.getPropertyValue("--tblr-font-sans-serif"), color: ink },
    legend: {
      show: data.series.length > 1,
      type: "scroll",
      left: 0,
      top: 0,
      right: 0,
      textStyle: { color: ink },
    },
    axisPointer: { link: [{ xAxisIndex: "all" }] },
    // richText: chú giải dạng HTML dùng style nội tuyến nên bị CSP chặn.
    tooltip: {
      trigger: "axis",
      renderMode: "richText",
      confine: true,
      valueFormatter: (value) => (value == null ? "–" : numbers.format(value)),
    },
    grid: names.map((_, index) => ({
      left: 8,
      right: 16,
      top: place(index),
      height: CHART.plot,
      containLabel: true,
    })),
    xAxis: names.map((_, index) => ({
      type: "time",
      gridIndex: index,
      min: times[0],
      max: times[times.length - 1],
      splitNumber: width < 500 ? 3 : 8,
      axisLine: { lineStyle: { color: line } },
      axisLabel: {
        color: ink,
        hideOverlap: true,
        formatter: {
          year: "{yyyy}",
          month: "{MM}/{yyyy}",
          day: "{dd}/{MM}",
          hour: "{HH}:{mm}",
          minute: "{HH}:{mm}",
        },
      },
      axisPointer: {
        label: {
          formatter: ({ value }) => echarts.time.format(value, "{dd}-{MM}-{yyyy} {HH}:{mm}", false),
        },
      },
    })),
    yAxis: names.map((name, index) => ({
      type: "value",
      gridIndex: index,
      name,
      nameTextStyle: { color: ink, align: "left" },
      // Đường chỉ cần thấy mức thay đổi; bắt đầu từ 0 thì giờ chạy 90.000 thành đường thẳng.
      scale: true,
      min: bound(name, Math.min, "min"),
      max: bound(name, Math.max, "max"),
      splitLine: { lineStyle: { color: line } },
      axisLabel: { color: ink, formatter: (value) => numbers.format(value) },
    })),
    series: data.series.map((item, index) => ({
      type: "line",
      name: item.name,
      xAxisIndex: names.indexOf(item.unit),
      yAxisIndex: names.indexOf(item.unit),
      symbol: SYMBOLS[index % SYMBOLS.length],
      symbolSize: 8,
      showSymbol: item.points.length <= MANY_POINTS,
      lineStyle: { width: 2 },
      markLine:
        measure === 0 && item.limits.length ? limitLine(item.limits, ink) : undefined,
      data: item.points.map((point) => [point[0], point[measure + 1]]),
    })),
  };
}

function start(root) {
  const part = (name) => root.querySelector(`[data-${name}]`);
  const [canvas, status, problem, measures] = ["canvas", "status", "problem", "measures"].map(part);
  let chart = null;
  let data = null;

  function draw(measure) {
    measures.querySelectorAll("button").forEach((button, index) => {
      button.setAttribute("aria-pressed", String(index === measure));
    });
    chart.setOption(options(data, measure, canvas.clientWidth), true);
  }

  function show() {
    const count = units(data.series).length;
    status.textContent =
      data.total > data.shown
        ? `Biểu đồ vẽ ${numbers.format(data.shown)} điểm mới nhất trong ${numbers.format(data.total)}. Chọn khoảng ngày để xem phần cũ hơn.`
        : "";
    const chartsHeight = count * (CHART.plot + CHART.gap) - CHART.gap;
    canvas.style.height = `${firstGrid(data.series) + chartsHeight + CHART.bottom}px`;
    chart = echarts.init(canvas);
    measures.replaceChildren(...data.measures.map((label, index) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "btn btn-sm";
      button.textContent = label;
      button.addEventListener("click", () => draw(index));
      return button;
    }));
    measures.hidden = false;
    draw(0);
    window.addEventListener("resize", () => chart.resize());
    root.dataset.ready = "true";
  }

  async function load() {
    problem.hidden = true;
    status.textContent = "Đang tải biểu đồ…";
    try {
      const response = await fetch(root.dataset.timeline);
      if (!response.ok) throw new Error(String(response.status));
      data = await response.json();
      show();
    } catch {
      status.textContent = "";
      problem.hidden = false;
    }
  }

  part("retry").addEventListener("click", load);
  load();
}

document.querySelectorAll("[data-timeline]").forEach(start);
