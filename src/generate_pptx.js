const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");

const ROOT = path.resolve(__dirname, "..");
const DEALERS_JSON = path.join(ROOT, "output", "dealers.json");
const OUT_PPTX = path.join(ROOT, "output", "отчет_презентация.pptx");

function pickFirstExisting(candidates) {
  for (const p of candidates) {
    if (p && fs.existsSync(p)) {
      return p;
    }
  }
  return null;
}

const BG_PATH = pickFirstExisting([
  path.join(ROOT, "assets", "backgroung.png"),
  path.join(ROOT, "assets", "bg_dark.png"),
]);

const LOGO_BLUE = pickFirstExisting([
  path.join(ROOT, "assets", "LOGO V2.png"),
  path.join(ROOT, "assets", "logo_blue.png"),
  path.join(ROOT, "assets", "logo.png"),
]);

const LOGO_LIGHT = pickFirstExisting([
  path.join(ROOT, "assets", "LOGO V1.png"),
  path.join(ROOT, "assets", "LOGO_WHITE.png"),
  path.join(ROOT, "assets", "logo_white.png"),
]);

const COLORS = {
  WHITE: "FFFFFF",
  TITLE: "F7F9FF",
  MUTED: "BFC9FF",
  ACCENT: "42A5FF",
  LINE: "D8DEFF",
  HEADER_FILL: "304EA8",
  ROW_A: "1F2C74",
  ROW_B: "202862",
  PANEL_FILL: "111B4D",
  PANEL_LINE: "6A83DE",
  FALLBACK_BG: "141A4A",
};

const FONTS = {
  TITLE: "Cygre ExtraBold",
  BODY: "Cygre Medium",
  LIGHT: "Cygre Light",
  REGULAR: "Cygre Regular",
  FALLBACK: "Arial",
};

const TEAM_NAMES = {
  "Команда контента": "Тимур Ковалёв, Максим Цветков",
  "Команда технической поддержки": "Марьям Уцукова, Амаль Абдуллаев, Хадижа Расулова",
  "Команда дизайна": "Алина Пироговская",
  "Команда менеджеров": "Александр Этяков",
};

function ensureInput() {
  if (!fs.existsSync(DEALERS_JSON)) {
    throw new Error(`Input JSON not found: ${DEALERS_JSON}`);
  }
}

function loadDealers() {
  ensureInput();
  const raw = fs.readFileSync(DEALERS_JSON, "utf-8");
  const parsed = JSON.parse(raw);
  if (!Array.isArray(parsed)) {
    throw new Error("Expected dealers.json to contain an array");
  }
  return parsed;
}

function addBackground(slide) {
  if (BG_PATH) {
    slide.addImage({ path: BG_PATH, x: 0, y: 0, w: 13.333, h: 7.5 });
  } else {
    slide.background = { color: COLORS.FALLBACK_BG };
  }
}

function addLogo(slide, variant = "blue") {
  const logoPath = variant === "light" ? (LOGO_LIGHT || LOGO_BLUE) : (LOGO_BLUE || LOGO_LIGHT);
  if (logoPath) {
    slide.addImage({
      path: logoPath,
      x: 10.95,
      y: 0.22,
      w: 1.95,
      h: 0.47,
    });
    return;
  }

  slide.addText("e.car", {
    x: 11.35,
    y: 0.24,
    w: 1.45,
    h: 0.35,
    fontSize: 22,
    fontFace: FONTS.TITLE,
    color: COLORS.ACCENT,
    bold: true,
    align: "right",
    margin: 0,
  });
}

function toNum(value, fallback = 0) {
  const n = Number(value);
  return Number.isFinite(n) ? n : fallback;
}

function buildCompactRows(labels) {
  const sorted = [...(labels || [])].sort((a, b) => {
    const l = toNum(a["Кол-во задач по метке"]);
    const r = toNum(b["Кол-во задач по метке"]);
    return r - l;
  });

  return sorted.map((label) => {
    const avg = toNum(label["Среднее время выполнения (часы)"]).toFixed(1);
    const total = toNum(label["Общее время выполнения (часы)"]).toFixed(1);
    const weekend = toNum(label["Задачи с выходными (%)"]).toFixed(1);
    const responsible = String(label["Основные ответственные"] || "—");
    return {
      metric: String(label["Метка"] || "без метки"),
      tasks: String(label["Кол-во задач по метке"] ?? "0"),
      time: `${avg} / ${total}`,
      details: `${weekend}% | ${responsible}`,
    };
  });
}

function addTitleSlide(pres, dealers) {
  const slide = pres.addSlide();
  addBackground(slide);
  addLogo(slide, "blue");

  const periods = dealers.map((d) => d.period).filter(Boolean);
  const periodText = periods.length ? `Период: ${periods[0]}${periods.length > 1 ? ` ... ${periods[periods.length - 1]}` : ""}` : "";

  slide.addText("Аналитический отчет\nпо дилерам", {
    x: 0.72,
    y: 0.62,
    w: 7.7,
    h: 1.4,
    fontSize: 43,
    fontFace: FONTS.TITLE,
    color: COLORS.TITLE,
    bold: true,
    margin: 0,
    valign: "top",
    lineSpacingMultiple: 1.05,
  });

  slide.addShape(pres.shapes.LINE, {
    x: 0.72,
    y: 2.08,
    w: 4.2,
    h: 0,
    line: { color: COLORS.ACCENT, pt: 1.25 },
  });

  slide.addText("Распределение задач по типам и динамике выполнения", {
    x: 0.72,
    y: 2.3,
    w: 7.2,
    h: 0.35,
    fontSize: 14,
    fontFace: FONTS.LIGHT,
    color: COLORS.MUTED,
    margin: 0,
  });

  if (periodText) {
    slide.addText(periodText, {
      x: 0.72,
      y: 2.62,
      w: 6.5,
      h: 0.28,
      fontSize: 12,
      fontFace: FONTS.BODY,
      color: COLORS.WHITE,
      margin: 0,
    });
  }
}

function addDealerTable(slide, dealer) {
  const tableHeaders = [
    {
      text: "Метка",
      options: {
        bold: true,
        color: COLORS.WHITE,
        fill: { color: COLORS.HEADER_FILL },
        fontSize: 11,
        fontFace: FONTS.BODY,
        align: "left",
        valign: "middle",
      },
    },
    {
      text: "Задач",
      options: {
        bold: true,
        color: COLORS.WHITE,
        fill: { color: COLORS.HEADER_FILL },
        fontSize: 11,
        fontFace: FONTS.BODY,
        align: "center",
        valign: "middle",
      },
    },
    {
      text: "Время (ср/общ, ч)",
      options: {
        bold: true,
        color: COLORS.WHITE,
        fill: { color: COLORS.HEADER_FILL },
        fontSize: 11,
        fontFace: FONTS.BODY,
        align: "center",
        valign: "middle",
      },
    },
    {
      text: "Выходные / Ответственные",
      options: {
        bold: true,
        color: COLORS.WHITE,
        fill: { color: COLORS.HEADER_FILL },
        fontSize: 11,
        fontFace: FONTS.BODY,
        align: "left",
        valign: "middle",
      },
    },
  ];

  const rows = buildCompactRows(dealer.labels);
  const tableRows = [tableHeaders];
  rows.forEach((row, idx) => {
    const rowFill = idx % 2 === 0 ? COLORS.ROW_A : COLORS.ROW_B;
    tableRows.push([
      {
        text: row.metric,
        options: {
          fontSize: 10,
          fontFace: FONTS.BODY,
          fill: { color: rowFill },
          color: COLORS.WHITE,
          align: "left",
          valign: "middle",
        },
      },
      {
        text: row.tasks,
        options: {
          fontSize: 10,
          fontFace: FONTS.BODY,
          fill: { color: rowFill },
          color: COLORS.WHITE,
          align: "center",
          valign: "middle",
        },
      },
      {
        text: row.time,
        options: {
          fontSize: 10,
          fontFace: FONTS.BODY,
          fill: { color: rowFill },
          color: COLORS.WHITE,
          align: "center",
          valign: "middle",
        },
      },
      {
        text: row.details,
        options: {
          fontSize: 9,
          fontFace: FONTS.REGULAR,
          fill: { color: rowFill },
          color: COLORS.WHITE,
          align: "left",
          valign: "middle",
        },
      },
    ]);
  });

  const tableX = 0.7;
  const tableY = 1.23;
  const tableWidth = 8.65;
  const maxTableHeight = 5.75;
  const rowH = Math.max(0.24, Math.min(0.55, maxTableHeight / Math.max(tableRows.length, 2)));

  slide.addTable(tableRows, {
    x: tableX,
    y: tableY,
    w: tableWidth,
    colW: [2.35, 1.0, 1.5, 3.8],
    rowH,
    border: { pt: 0.7, color: COLORS.LINE, type: "solid" },
    margin: [3, 4, 3, 4],
  });
}

function addInsightPanel(pres, slide, dealer) {
  const panelX = 9.65;
  const panelY = 1.24;
  const panelW = 2.95;
  const panelH = 5.7;

  slide.addShape(pres.shapes.RECTANGLE, {
    x: panelX,
    y: panelY,
    w: panelW,
    h: panelH,
    fill: { color: COLORS.PANEL_FILL, transparency: 14 },
    line: { color: COLORS.PANEL_LINE, pt: 1.1 },
  });

  slide.addText("Вывод", {
    x: panelX + 0.18,
    y: panelY + 0.16,
    w: panelW - 0.36,
    h: 0.34,
    fontSize: 14,
    fontFace: FONTS.TITLE,
    color: COLORS.WHITE,
    bold: true,
    margin: 0,
  });

  slide.addText(String(dealer.conclusion || "Недостаточно данных для выводов."), {
    x: panelX + 0.18,
    y: panelY + 0.52,
    w: panelW - 0.36,
    h: 2.5,
    fontSize: 10,
    fontFace: FONTS.BODY,
    color: COLORS.WHITE,
    margin: 0,
    fit: "shrink",
    valign: "top",
    lineSpacingMultiple: 1.15,
  });

  slide.addShape(pres.shapes.LINE, {
    x: panelX + 0.18,
    y: panelY + 3.2,
    w: panelW - 0.36,
    h: 0,
    line: { color: COLORS.LINE, pt: 0.8 },
  });

  const teamsText = Array.isArray(dealer.teams)
    ? dealer.teams
      .filter((t) => TEAM_NAMES[t])
      .map((t) => `${t}\n${TEAM_NAMES[t]}`)
      .join("\n\n")
    : "";

  slide.addText("Команды", {
    x: panelX + 0.18,
    y: panelY + 3.34,
    w: panelW - 0.36,
    h: 0.28,
    fontSize: 11,
    fontFace: FONTS.BODY,
    color: COLORS.MUTED,
    bold: true,
    margin: 0,
  });

  slide.addText(teamsText || "Нет данных по командам", {
    x: panelX + 0.18,
    y: panelY + 3.66,
    w: panelW - 0.36,
    h: 2.94,
    fontSize: 8.5,
    fontFace: FONTS.LIGHT,
    color: COLORS.WHITE,
    margin: 0,
    fit: "shrink",
    valign: "top",
    lineSpacingMultiple: 1.08,
  });
}

function addDealerSlide(pres, dealer) {
  const slide = pres.addSlide();
  addBackground(slide);
  addLogo(slide, "blue");

  slide.addText(String(dealer.dealer || "Дилер"), {
    x: 0.7,
    y: 0.3,
    w: 8.9,
    h: 0.45,
    fontSize: 25,
    fontFace: FONTS.TITLE,
    color: COLORS.WHITE,
    bold: true,
    margin: 0,
  });

  slide.addText(`Задач: ${dealer.total_tasks || 0}${dealer.period ? ` | ${dealer.period}` : ""}`, {
    x: 0.7,
    y: 0.79,
    w: 8.6,
    h: 0.26,
    fontSize: 11,
    fontFace: FONTS.LIGHT,
    color: COLORS.MUTED,
    margin: 0,
  });

  slide.addShape(pres.shapes.LINE, {
    x: 0.7,
    y: 1.06,
    w: 4.4,
    h: 0,
    line: { color: COLORS.ACCENT, pt: 1.1 },
  });

  addDealerTable(slide, dealer);
  addInsightPanel(pres, slide, dealer);
}

function addSummarySlide(pres, dealers) {
  const slide = pres.addSlide();
  addBackground(slide);
  addLogo(slide, "blue");

  const totalDealers = dealers.length;
  const totalTasks = dealers.reduce((sum, d) => sum + toNum(d.total_tasks), 0);
  const avgTasks = totalDealers > 0 ? Math.round(totalTasks / totalDealers) : 0;

  slide.addText("Сводка по отчету", {
    x: 0.72,
    y: 0.55,
    w: 5.2,
    h: 0.6,
    fontSize: 34,
    fontFace: FONTS.TITLE,
    color: COLORS.WHITE,
    bold: true,
    margin: 0,
  });

  const cards = [
    { label: "Дилеров", value: String(totalDealers) },
    { label: "Задач", value: String(totalTasks) },
    { label: "Ср. задач / дилер", value: String(avgTasks) },
  ];

  cards.forEach((card, idx) => {
    const x = 0.72 + idx * 2.95;
    slide.addShape(pres.shapes.RECTANGLE, {
      x,
      y: 1.4,
      w: 2.55,
      h: 1.55,
      fill: { color: COLORS.PANEL_FILL, transparency: 12 },
      line: { color: COLORS.LINE, pt: 1.1 },
    });
    slide.addText(card.value, {
      x,
      y: 1.68,
      w: 2.55,
      h: 0.66,
      fontSize: 42,
      fontFace: FONTS.TITLE,
      color: COLORS.WHITE,
      bold: true,
      align: "center",
      margin: 0,
    });
    slide.addText(card.label, {
      x,
      y: 2.38,
      w: 2.55,
      h: 0.26,
      fontSize: 11,
      fontFace: FONTS.BODY,
      color: COLORS.MUTED,
      align: "center",
      margin: 0,
    });
  });

  slide.addText("Команды", {
    x: 0.72,
    y: 3.45,
    w: 2.2,
    h: 0.3,
    fontSize: 14,
    fontFace: FONTS.TITLE,
    color: COLORS.WHITE,
    bold: true,
    margin: 0,
  });

  let y = 3.82;
  Object.entries(TEAM_NAMES).forEach(([team, members]) => {
    slide.addText(`${team}: ${members}`, {
      x: 0.72,
      y,
      w: 12.0,
      h: 0.24,
      fontSize: 10,
      fontFace: FONTS.LIGHT,
      color: COLORS.MUTED,
      margin: 0,
    });
    y += 0.32;
  });
}

function main() {
  const dealers = loadDealers();

  const pres = new pptxgen();
  pres.layout = "LAYOUT_WIDE";
  pres.author = "e.car Report Automation";
  pres.company = "e.car";
  pres.subject = "Аналитика по дилерам";
  pres.title = "Отчёт по дилерам — e.car";
  pres.theme = {
    lang: "ru-RU",
    headFontFace: FONTS.TITLE,
    bodyFontFace: FONTS.BODY,
  };

  addTitleSlide(pres, dealers);
  dealers.forEach((dealer) => addDealerSlide(pres, dealer));
  addSummarySlide(pres, dealers);

  pres.writeFile({ fileName: OUT_PPTX })
    .then(() => {
      console.log(`Presentation saved: ${OUT_PPTX} (${dealers.length + 2} slides)`);
    })
    .catch((err) => {
      console.error("Error:", err);
      process.exit(1);
    });
}

main();
