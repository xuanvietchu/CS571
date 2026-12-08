import { Streamlit } from "streamlit-component-lib";

const canvas = document.getElementById("canvas");
const context = canvas.getContext("2d");
const status = document.getElementById("status");
const reset = document.getElementById("reset");
const basemapToggle = document.getElementById("basemap-toggle");
const mapModes = document.getElementById("map-modes");
const panModeButton = document.getElementById("pan-mode");
const selectModeButton = document.getElementById("select-mode");
const legend = document.getElementById("legend");
const legendMin = document.getElementById("legend-min");
const legendMax = document.getElementById("legend-max");
const legendGradient = document.getElementById("legend-gradient");
const tooltip = document.getElementById("tooltip");
let props = {};
let loadedPoints = [];
let loadedNeighbourhoods = [];
let theme = {};
let width = 0;
let height = 0;
let pixelRatio = 1;
let mapView = null;
let scatterView = null;
let pointer = null;
let interactionMode = "pan";
let hoveredNeighborhood = null;
let hoveredSaleId = null;
let previousMapMode = null;
let featurePaths = [];
let salesPoints = [];
let reportTimer = null;
let currentSignature = "";
const mapTiles = new Map();
let basemapVisible = true;

const fallbackTheme = {
  backgroundColor: "#ffffff",
  secondaryBackgroundColor: "#f5f6f8",
  textColor: "#1b2430",
  primaryColor: "#2f6fed",
  borderColor: "#e2e6ec",
  font: "sans-serif",
};

function setTheme(nextTheme) {
  theme = { ...fallbackTheme, ...(nextTheme || {}) };
  const root = document.documentElement;
  root.style.setProperty("--app-bg", theme.backgroundColor);
  root.style.setProperty("--app-secondary", theme.secondaryBackgroundColor);
  root.style.setProperty("--app-text", theme.textColor);
  root.style.setProperty("--app-primary", theme.primaryColor);
  root.style.setProperty("--app-border", theme.borderColor);
  root.style.fontFamily = theme.font || fallbackTheme.font;
}

function resizeCanvas() {
  const rect = canvas.getBoundingClientRect();
  if (!rect.width || !rect.height) return;
  width = rect.width;
  height = rect.height;
  pixelRatio = window.devicePixelRatio || 1;
  canvas.width = Math.round(width * pixelRatio);
  canvas.height = Math.round(height * pixelRatio);
  context.setTransform(pixelRatio, 0, 0, pixelRatio, 0, 0);
  draw();
}

function mapDefaults() {
  const bounds = props.fullBounds;
  const latitude = (bounds.north + bounds.south) / 2;
  const longitude = (bounds.east + bounds.west) / 2;
  return { zoom: 1, centerLat: latitude, centerLon: longitude };
}

function scatterDefaults() {
  return { ...props.fullBounds };
}

function resetView() {
  if (props.kind === "map") {
    mapView = mapDefaults();
  } else {
    scatterView = scatterDefaults();
  }
}

function mapViewFromBounds(bounds) {
  const full = props.fullBounds;
  const latitude = (full.north + full.south) / 2;
  const longitude = (full.east + full.west) / 2;
  const cosine = Math.cos((latitude * Math.PI) / 180);
  const fullWidth = (full.east - full.west) * cosine;
  const fullHeight = full.north - full.south;
  const viewWidth = (bounds.east - bounds.west) * cosine;
  const viewHeight = bounds.north - bounds.south;
  const estimatedZoom = Math.max(fullWidth / viewWidth, fullHeight / viewHeight, 1);
  return {
    zoom: Number.isFinite(bounds.zoom) ? bounds.zoom : estimatedZoom,
    centerLat: (bounds.north + bounds.south) / 2,
    centerLon: (bounds.east + bounds.west) / 2,
  };
}

function mapProjection() {
  const bounds = props.fullBounds;
  const centerLat = (bounds.north + bounds.south) / 2;
  const centerLon = (bounds.east + bounds.west) / 2;
  const cosine = Math.cos((centerLat * Math.PI) / 180);
  const worldWidth = (bounds.east - bounds.west) * cosine;
  const worldHeight = bounds.north - bounds.south;
  const baseScale = Math.min((width - 32) / worldWidth, (height - 36) / worldHeight);
  const zoom = mapView?.zoom || 1;
  const viewLat = mapView?.centerLat ?? centerLat;
  const viewLon = mapView?.centerLon ?? centerLon;
  const mapX = (longitude) =>
    width / 2 + (longitude - viewLon) * cosine * baseScale * zoom;
  const mapY = (latitude) =>
    height / 2 + (viewLat - latitude) * baseScale * zoom;
  return { mapX, mapY, baseScale, cosine, centerLat, centerLon, worldWidth, worldHeight };
}

function mapViewport() {
  const projection = mapProjection();
  const halfWidth = width / (2 * projection.baseScale * mapView.zoom * projection.cosine);
  const halfHeight = height / (2 * projection.baseScale * mapView.zoom);
  return {
    west: mapView.centerLon - halfWidth,
    east: mapView.centerLon + halfWidth,
    south: mapView.centerLat - halfHeight,
    north: mapView.centerLat + halfHeight,
    zoom: mapView.zoom,
  };
}

function scatterTransform() {
  const margins = { left: 62, right: 18, top: 16, bottom: 46 };
  const plotWidth = Math.max(1, width - margins.left - margins.right);
  const plotHeight = Math.max(1, height - margins.top - margins.bottom);
  const range = scatterView || scatterDefaults();
  const px = (value) => margins.left + ((value - range.xMin) / (range.xMax - range.xMin)) * plotWidth;
  const py = (value) => margins.top + (1 - (value - range.yMin) / (range.yMax - range.yMin)) * plotHeight;
  const xValue = (x) => range.xMin + ((x - margins.left) / plotWidth) * (range.xMax - range.xMin);
  const yValue = (y) => range.yMax - ((y - margins.top) / plotHeight) * (range.yMax - range.yMin);
  return { margins, plotWidth, plotHeight, range, px, py, xValue, yValue };
}

function mercatorTile(latitude, longitude, zoom) {
  const count = 2 ** zoom;
  const x = ((longitude + 180) / 360) * count;
  const lat = Math.max(-85.0511, Math.min(85.0511, latitude));
  const radians = (lat * Math.PI) / 180;
  const y = ((1 - Math.asinh(Math.tan(radians)) / Math.PI) / 2) * count;
  return { x, y };
}

function drawRoadAndWaterTiles(projection) {
  const bounds = mapViewport();
  const tileZoom = Math.max(10, Math.min(17, Math.round(Math.log2(
    projection.baseScale * mapView.zoom * 360 / 256,
  ))));
  const northwest = mercatorTile(bounds.north, bounds.west, tileZoom);
  const southeast = mercatorTile(bounds.south, bounds.east, tileZoom);
  const count = 2 ** tileZoom;
  const firstX = Math.floor(northwest.x);
  const lastX = Math.floor(southeast.x);
  const firstY = Math.floor(northwest.y);
  const lastY = Math.floor(southeast.y);

  for (let tileX = firstX; tileX <= lastX; tileX += 1) {
    for (let tileY = firstY; tileY <= lastY; tileY += 1) {
      if (tileY < 0 || tileY >= count) continue;
      const wrappedX = ((tileX % count) + count) % count;
      const key = `${tileZoom}/${wrappedX}/${tileY}`;
      let tile = mapTiles.get(key);
      if (!tile) {
        const image = new Image();
        tile = { image, loaded: false };
        mapTiles.set(key, tile);
        image.onload = () => { tile.loaded = true; draw(); };
        image.onerror = () => mapTiles.delete(key);
        image.src = `https://tile.openstreetmap.org/${key}.png`;
      }
      if (!tile.loaded) continue;
      const west = wrappedX / count * 360 - 180;
      const east = (wrappedX + 1) / count * 360 - 180;
      const latAt = (y) => (180 / Math.PI) * Math.atan(Math.sinh(Math.PI * (1 - 2 * y / count)));
      const north = latAt(tileY);
      const south = latAt(tileY + 1);
      const x = projection.mapX(west);
      const y = projection.mapY(north);
      const tileWidth = projection.mapX(east) - x;
      const tileHeight = projection.mapY(south) - y;
      context.drawImage(tile.image, x, y, tileWidth, tileHeight);
    }
  }
}

function scatterSale(record) {
  return [
    record.latitude,
    record.longitude,
    record.price,
    record.address,
    record.neighbourhood,
    record.id,
    record.close_date,
    record.property_class,
    record.bedrooms,
    record.bathrooms,
    record.living_area,
    record.lot_size,
    record.year_built,
  ];
}

function hexRgb(hex) {
  const value = hex.replace("#", "");
  const normalized = value.length === 3 ? value.split("").map((part) => part + part).join("") : value;
  const number = Number.parseInt(normalized, 16);
  return [(number >> 16) & 255, (number >> 8) & 255, number & 255];
}

function colorAt(value, limits) {
  const stops = props.colorScale || [];
  if (!stops.length) return theme.primaryColor;
  const low = limits[0];
  const high = limits[1] > low ? limits[1] : low + 1;
  const ratio = Math.max(0, Math.min(1, (value - low) / (high - low)));
  let index = 0;
  while (index < stops.length - 2 && ratio > stops[index + 1][0]) index += 1;
  const start = stops[index];
  const end = stops[index + 1];
  const part = (ratio - start[0]) / (end[0] - start[0]);
  const a = hexRgb(start[1]);
  const b = hexRgb(end[1]);
  return `rgb(${a.map((channel, i) => Math.round(channel + (b[i] - channel) * part)).join(",")})`;
}

function drawSaleMarker(sale, projection) {
  const x = projection.mapX(sale[1]);
  const y = projection.mapY(sale[0]);
  if (x < -5 || x > width + 5 || y < -5 || y > height + 5) return;
  const selected = sale[4] === props.selected;
  const pinned = String(props.pinnedSale?.id) === String(sale[5]);
  const hovered = String(hoveredSaleId) === String(sale[5]);
  context.globalAlpha = hovered || pinned ? 1 : props.selected === "All" || selected ? 0.82 : 0.18;
  context.fillStyle = colorAt(sale[2], props.salesRange);
  context.beginPath();
  context.arc(x, y, hovered || pinned ? 5 : selected ? 3.2 : 2.5, 0, Math.PI * 2);
  context.fill();
  if (hovered || pinned) {
    context.lineWidth = 1.5;
    context.strokeStyle = theme.primaryColor;
    context.stroke();
  }
  salesPoints.push({ x, y, sale });
}

function pinnedSalePoint(sale) {
  if (
    !sale
    || !Number.isFinite(sale.latitude)
    || !Number.isFinite(sale.longitude)
  ) return null;
  return [
    sale.latitude,
    sale.longitude,
    sale.price,
    sale.address,
    sale.neighbourhood,
    sale.id,
    sale.close_date,
    sale.property_class,
    sale.bedrooms,
    sale.bathrooms,
    sale.living_area,
    sale.lot_size,
    sale.year_built,
  ];
}

function drawMap() {
  const projection = mapProjection();
  context.clearRect(0, 0, width, height);
  context.fillStyle = theme.backgroundColor;
  context.fillRect(0, 0, width, height);
  if (basemapVisible) drawRoadAndWaterTiles(projection);
  featurePaths = [];

  for (const feature of props.neighbourhoods || []) {
    const path = new Path2D();
    for (const ring of feature.coordinates) {
      ring.forEach(([longitude, latitude], index) => {
        const x = projection.mapX(longitude);
        const y = projection.mapY(latitude);
        if (index === 0) path.moveTo(x, y);
        else path.lineTo(x, y);
      });
      path.closePath();
    }
    const selected = feature.name === props.selected;
    const hovered = interactionMode === "select" && feature.name === hoveredNeighborhood;
    const dimmed = props.selected !== "All" && !selected;
    const hasMedian = Number.isFinite(feature.median);
    context.globalAlpha = dimmed ? 0.22 : 0.68;
    context.fillStyle = props.mode === "Neighbourhood median price" && hasMedian
      ? colorAt(feature.median, props.medianRange)
      : theme.secondaryBackgroundColor;
    context.fill(path, "evenodd");
    if (selected || hovered) {
      context.globalAlpha = selected ? 0.22 : 0.16;
      context.fillStyle = theme.primaryColor;
      context.fill(path, "evenodd");
    }
    context.globalAlpha = hovered || selected ? 1 : dimmed ? 0.45 : 1;
    context.lineWidth = hovered ? 2.5 : selected ? 2 : 0.55;
    context.strokeStyle = hovered || selected ? theme.primaryColor : theme.borderColor;
    context.stroke(path);
    context.globalAlpha = 1;
    featurePaths.push({ path, feature });
  }

  if (basemapVisible) {
    context.globalAlpha = 0.85;
    context.fillStyle = "#273444";
    context.font = `10px ${theme.font || "sans-serif"}`;
    context.textAlign = "right";
    context.fillText("© OpenStreetMap contributors", width - 10, height - 8);
    context.globalAlpha = 1;
  }

  salesPoints = [];
  const points = props.mode === "Individual sales" ? props.points || [] : [];
  const pinnedPoint = pinnedSalePoint(props.pinnedSale);
  const pinnedIsLoaded = pinnedPoint
    && points.some((sale) => String(sale[5]) === String(pinnedPoint[5]));
  const pointLimit = props.pointLimit || points.length;
  const pointsToDraw = pinnedPoint && !pinnedIsLoaded && points.length >= pointLimit
    ? points.slice(0, Math.max(0, pointLimit - 1))
    : points;
  for (const sale of pointsToDraw) drawSaleMarker(sale, projection);
  if (pinnedPoint && !pinnedIsLoaded) {
    drawSaleMarker(pinnedPoint, projection);
  }
  context.globalAlpha = 1;
}

function niceStep(range) {
  const rough = range / 5;
  const power = 10 ** Math.floor(Math.log10(Math.max(rough, 1e-10)));
  const fraction = rough / power;
  return (fraction < 1.5 ? 1 : fraction < 3.5 ? 2 : fraction < 7.5 ? 5 : 10) * power;
}

function drawScatter() {
  context.clearRect(0, 0, width, height);
  context.fillStyle = theme.backgroundColor;
  context.fillRect(0, 0, width, height);
  const transform = scatterTransform();
  const { range, margins, px, py } = transform;
  const xRange = range.xMax - range.xMin;
  const defaultXStep = niceStep(xRange);
  const xStep = props.variable === "lot_size"
    ? Math.min(defaultXStep, 100)
    : props.variable === "year_built"
      ? Math.min(defaultXStep, 10)
      : defaultXStep;
  const yStep = niceStep(range.yMax - range.yMin);
  context.font = `11px ${theme.font || "sans-serif"}`;
  context.lineWidth = 1;
  context.strokeStyle = theme.borderColor;
  context.fillStyle = theme.textColor;
  context.globalAlpha = 0.75;
  context.textAlign = "left";

  context.beginPath();
  for (let value = Math.ceil(range.xMin / xStep) * xStep; value <= range.xMax; value += xStep) {
    const x = px(value);
    context.moveTo(x, margins.top);
    context.lineTo(x, height - margins.bottom);
    context.fillText(
      formatAxis(value, false, props.variable, xStep),
      x - 15,
      height - margins.bottom + 18,
    );
  }
  context.textAlign = "right";
  for (let value = Math.ceil(range.yMin / yStep) * yStep; value <= range.yMax; value += yStep) {
    const y = py(value);
    context.moveTo(margins.left, y);
    context.lineTo(width - margins.right, y);
    context.fillText(formatAxis(value, true), margins.left - 8, y + 4);
  }
  context.stroke();
  context.globalAlpha = 1;

  context.save();
  context.beginPath();
  context.rect(margins.left, margins.top, transform.plotWidth, transform.plotHeight);
  context.clip();
  context.fillStyle = theme.primaryColor;
  salesPoints = [];
  const drawPoint = (xValue, sale) => {
    const x = px(xValue);
    const y = py(sale[2]);
    if (x < margins.left || x > width - margins.right || y < margins.top || y > height - margins.bottom) return;
    const hovered = String(hoveredSaleId) === String(sale[5]);
    const pinned = String(props.pinnedSale?.id) === String(sale[5]);
    context.globalAlpha = hovered || pinned ? 1 : 0.58;
    context.beginPath();
    context.arc(x, y, hovered || pinned ? 5 : 2.7, 0, Math.PI * 2);
    context.fill();
    if (hovered || pinned) {
      context.lineWidth = 1.5;
      context.strokeStyle = theme.textColor;
      context.stroke();
    }
    salesPoints.push({ x, y, sale, axisValue: xValue });
  };
  const points = props.points || [];
  const pinnedValue = props.pinnedSaleValue;
  const pinnedId = props.pinnedSale?.id;
  const pinnedIsLoaded = points.some(
    (point) => String(point.sale?.id) === String(pinnedId),
  );
  const pinnedInView = props.pinnedSale
    && Number.isFinite(pinnedValue)
    && Number.isFinite(props.pinnedSale.price)
    && pinnedValue >= range.xMin
    && pinnedValue <= range.xMax
    && props.pinnedSale.price >= range.yMin
    && props.pinnedSale.price <= range.yMax;
  const showPinnedSale = pinnedInView && !pinnedIsLoaded;
  const pointLimit = props.pointLimit || points.length;
  const pointsToDraw = showPinnedSale && points.length >= pointLimit
    ? points.slice(0, Math.max(0, pointLimit - 1))
    : points;
  for (const point of pointsToDraw) {
    drawPoint(point.x, scatterSale(point.sale));
  }
  if (showPinnedSale) drawPoint(pinnedValue, scatterSale(props.pinnedSale));
  context.restore();
  context.globalAlpha = 1;
  context.fillStyle = theme.textColor;
  context.font = `12px ${theme.font || "sans-serif"}`;
  context.textAlign = "center";
  context.fillText(props.xLabel || "", margins.left + transform.plotWidth / 2, height - 7);
  context.save();
  context.translate(8, margins.top + transform.plotHeight / 2);
  context.rotate(-Math.PI / 2);
  context.fillText("Sale price", 0, 0);
  context.restore();
  context.textAlign = "left";
}

function formatAxis(value, currency = false, variable = null, step = null) {
  const prefix = currency ? "$" : "";
  if (variable === "year_built") return `${Math.round(value)}`;
  if (Math.abs(value) >= 1e6) return `${prefix}${(value / 1e6).toFixed(value % 1e6 ? 1 : 0)}M`;
  if (Math.abs(value) >= 1e3) {
    if (variable === "lot_size" && step < 100) {
      return `${prefix}${Math.round(value).toLocaleString()}`;
    }
    const thousands = variable === "lot_size"
      ? (value / 1e3).toFixed(1).replace(/\.0$/, "")
      : Math.round(value / 1e3);
    return `${prefix}${thousands}K`;
  }
  return `${prefix}${Math.round(value)}`;
}

function draw() {
  if (!width || !height || !props.kind) return;
  if (props.kind === "map") drawMap();
  else drawScatter();
  const total = props.total ?? 0;
  const shown = props.kind === "map" ? salesPoints.length : props.points?.length ?? 0;
  const pointsLabel = props.kind === "map" && props.mode !== "Individual sales"
    ? (props.pinnedSale ? "1 selected sale" : "")
    : `Showing ${shown.toLocaleString()} of ${total.toLocaleString()} sales in this view`;
  status.textContent = pointsLabel;
  if (props.kind === "map") {
    const limits = props.mode === "Neighbourhood median price" ? props.medianRange : props.salesRange;
    const scale = props.colorScale || [];
    legend.hidden = false;
    legendMin.textContent = formatMoney(limits[0]);
    legendMax.textContent = formatMoney(limits[1]);
    legendGradient.style.background = `linear-gradient(90deg, ${scale.map(([stop, color]) => `${color} ${stop * 100}%`).join(", ")})`;
  } else {
    legend.hidden = true;
  }
}

function formatMoney(value) {
  if (!Number.isFinite(value)) return "n/a";
  if (Math.abs(value) >= 1e6) return `$${(value / 1e6).toFixed(1)}M`;
  return `$${Math.round(value / 1e3)}K`;
}

function setComponentView() {
  if (props.kind === "map") {
    return { bounds: mapViewport() };
  }
  return { ...scatterView };
}

function sendEvent(event, details = {}) {
  Streamlit.setComponentValue({
    kind: props.kind,
    event,
    view: setComponentView(),
    eventId: `${Date.now()}-${Math.random()}`,
    ...details,
  });
}

function scheduleViewportReport() {
  window.clearTimeout(reportTimer);
  reportTimer = window.setTimeout(() => sendEvent("viewport"), 220);
}

function reportViewportIfNeeded() {
  if (props.kind !== "map" || props.mode === "Individual sales") {
    scheduleViewportReport();
  }
}

function mapWorldAt(x, y) {
  const projection = mapProjection();
  const scale = projection.baseScale * mapView.zoom;
  return {
    longitude: mapView.centerLon + (x - width / 2) / (scale * projection.cosine),
    latitude: mapView.centerLat - (y - height / 2) / scale,
  };
}

function zoomMap(x, y, multiplier) {
  const before = mapWorldAt(x, y);
  const nextZoom = Math.max(1, Math.min(80, mapView.zoom * multiplier));
  if (nextZoom === mapView.zoom) return;
  mapView.zoom = nextZoom;
  mapView.centerLon = before.longitude - (x - width / 2) /
    (mapProjection().baseScale * nextZoom * mapProjection().cosine);
  mapView.centerLat = before.latitude + (y - height / 2) /
    (mapProjection().baseScale * nextZoom);
  if (nextZoom === 1) mapView = mapDefaults();
}

function zoomScatter(x, y, multiplier) {
  const transform = scatterTransform();
  const anchorX = transform.xValue(x);
  const anchorY = transform.yValue(y);
  const next = {
    xMin: anchorX - (anchorX - scatterView.xMin) / multiplier,
    xMax: anchorX + (scatterView.xMax - anchorX) / multiplier,
    yMin: anchorY - (anchorY - scatterView.yMin) / multiplier,
    yMax: anchorY + (scatterView.yMax - anchorY) / multiplier,
  };
  if (next.xMax - next.xMin <= (props.fullBounds.xMax - props.fullBounds.xMin) / 1000) return;
  scatterView = next;
}

function panMap(dx, dy) {
  const projection = mapProjection();
  const scale = projection.baseScale * mapView.zoom;
  mapView.centerLon -= dx / (scale * projection.cosine);
  mapView.centerLat += dy / scale;
}

function panScatter(dx, dy) {
  const transform = scatterTransform();
  const xShift = (dx / transform.plotWidth) * (scatterView.xMax - scatterView.xMin);
  const yShift = (dy / transform.plotHeight) * (scatterView.yMax - scatterView.yMin);
  scatterView = {
    xMin: scatterView.xMin - xShift,
    xMax: scatterView.xMax - xShift,
    yMin: scatterView.yMin + yShift,
    yMax: scatterView.yMax + yShift,
  };
}

function featureAt(x, y) {
  const canvasX = x * pixelRatio;
  const canvasY = y * pixelRatio;
  for (let index = featurePaths.length - 1; index >= 0; index -= 1) {
    const item = featurePaths[index];
    if (!item.feature.name) continue;
    if (context.isPointInPath(item.path, canvasX, canvasY, "evenodd")) return item.feature;
  }
  return null;
}

function salePointAt(x, y) {
  let closest = null;
  let closestDistance = 8;
  for (const point of salesPoints) {
    const distance = Math.hypot(point.x - x, point.y - y);
    if (distance <= closestDistance) {
      closest = point;
      closestDistance = distance;
    }
  }
  return closest;
}

function hitNeighborhood(x, y) {
  const feature = featureAt(x, y);
  return feature?.name || null;
}

function setInteractionMode(mode) {
  interactionMode = mode;
  hoveredNeighborhood = null;
  hoveredSaleId = null;
  panModeButton.setAttribute("aria-pressed", String(mode === "pan"));
  selectModeButton.setAttribute("aria-pressed", String(mode === "select"));
  canvas.classList.toggle("select-mode", mode === "select");
  canvas.classList.remove("has-feature");
  canvas.classList.remove("has-sale");
  if (props.kind) draw();
  showTooltip("", {});
}

function updateMapHover(x, y, event) {
  const point = props.mode === "Individual sales" || props.pinnedSale
    ? salePointAt(x, y)
    : null;
  if (point) {
    hoveredNeighborhood = null;
    const saleId = point.sale[5];
    if (hoveredSaleId !== saleId) {
      hoveredSaleId = saleId;
      drawMap();
    }
    canvas.classList.remove("has-feature");
    canvas.classList.add("has-sale");
    showSaleTooltip(point.sale, event);
    return;
  }

  hoveredSaleId = null;
  const feature = featureAt(x, y);
  const neighbourhood = feature?.name || null;
  if (hoveredNeighborhood !== neighbourhood) {
    hoveredNeighborhood = neighbourhood;
    drawMap();
  }
  canvas.classList.toggle("has-feature", Boolean(neighbourhood));
  canvas.classList.remove("has-sale");
  if (!feature) {
    showTooltip("", event);
    return;
  }
  let message = feature.name;
  if (Number.isFinite(feature.median)) {
    message += `\nMedian: $${Math.round(feature.median).toLocaleString()}`;
  }
  if (feature.sales) message += `\nSales: ${feature.sales.toLocaleString()}`;
  showTooltip(message, event);
}

function updateScatterHover(x, y, event) {
  const point = salePointAt(x, y);
  const saleId = point?.sale[5] ?? null;
  if (hoveredSaleId !== saleId) {
    hoveredSaleId = saleId;
    drawScatter();
  }
  canvas.classList.toggle("has-sale", Boolean(point));
  if (point) {
    showSaleTooltip(
      point.sale,
      event,
      [props.xLabel || "Characteristic", Number(point.axisValue).toLocaleString()],
    );
  }
  else showTooltip("", event);
}

function tooltipElement(className, text) {
  const element = document.createElement("div");
  element.className = className;
  element.textContent = text;
  return element;
}

function showSaleTooltip(sale, event, extraDetail = null) {
  tooltip.classList.add("sale-tooltip");
  tooltip.replaceChildren();

  const header = document.createElement("div");
  header.className = "sale-tooltip-header";
  header.append(
    tooltipElement("sale-tooltip-address", sale[3] || "Address not recorded"),
    tooltipElement("sale-tooltip-neighbourhood", sale[4] || "Neighbourhood not recorded"),
    tooltipElement("sale-tooltip-price", `$${Math.round(sale[2]).toLocaleString()}`),
  );
  const details = [
    ["Close date", sale[6]],
    ["Property class", sale[7]],
    ["Bedrooms", sale[8]],
    ["Bathrooms", sale[9]],
    ["Living area", sale[10] === null ? null : `${Number(sale[10]).toLocaleString()} sq ft`],
    ["Lot size", sale[11] === null ? null : Number(sale[11]).toLocaleString()],
    ["Year built", sale[12]],
  ];
  if (
    extraDetail
    && !details.some(([label]) => label.toLowerCase() === extraDetail[0].toLowerCase())
  ) {
    details.push(extraDetail);
  }
  const grid = document.createElement("div");
  grid.className = "sale-tooltip-meta";
  for (const [label, value] of details) {
    if (value === null || value === undefined || value === "") continue;
    const item = document.createElement("div");
    item.className = "sale-tooltip-meta-item";
    item.append(
      tooltipElement("sale-tooltip-meta-label", label),
      tooltipElement("sale-tooltip-meta-value", String(value)),
    );
    grid.append(item);
  }
  tooltip.append(header, grid);
  tooltip.style.display = "block";
  positionTooltip(event);
}

function saleDetails(sale) {
  return {
    id: sale[5],
    latitude: sale[0],
    longitude: sale[1],
    close_date: sale[6],
    address: sale[3],
    neighbourhood: sale[4],
    price: sale[2],
    property_class: sale[7],
    bedrooms: sale[8],
    bathrooms: sale[9],
    living_area: sale[10],
    lot_size: sale[11],
    year_built: sale[12],
  };
}

function showTooltip(text, event) {
  tooltip.classList.remove("sale-tooltip");
  if (!text) {
    tooltip.style.display = "none";
    return;
  }
  tooltip.textContent = text;
  tooltip.style.display = "block";
  positionTooltip(event);
}

function positionTooltip(event) {
  const margin = 8;
  const offset = 12;
  const viewportWidth = document.documentElement.clientWidth || window.innerWidth;
  const viewportHeight = document.documentElement.clientHeight || window.innerHeight;
  const tooltipWidth = tooltip.offsetWidth;
  const tooltipHeight = tooltip.offsetHeight;
  let left = event.clientX + offset;
  let top = event.clientY + offset;

  if (left + tooltipWidth > viewportWidth - margin) {
    left = event.clientX - tooltipWidth - offset;
  }
  if (top + tooltipHeight > viewportHeight - margin) {
    top = event.clientY - tooltipHeight - offset;
  }
  left = Math.max(margin, Math.min(left, viewportWidth - tooltipWidth - margin));
  top = Math.max(margin, Math.min(top, viewportHeight - tooltipHeight - margin));
  tooltip.style.left = `${left}px`;
  tooltip.style.top = `${top}px`;
}

function showChartTooltip(x, y, event) {
  if (props.kind === "map") {
    if (interactionMode === "select") updateMapHover(x, y, event);
    else showTooltip("", event);
    return;
  }

  updateScatterHover(x, y, event);
}

canvas.addEventListener("wheel", (event) => {
  event.preventDefault();
  const rect = canvas.getBoundingClientRect();
  const x = event.clientX - rect.left;
  const y = event.clientY - rect.top;
  const multiplier = event.deltaY < 0 ? 1.25 : 0.8;
  if (props.kind === "map") zoomMap(x, y, multiplier);
  else zoomScatter(x, y, multiplier);
  draw();
  reportViewportIfNeeded();
}, { passive: false });

canvas.addEventListener("pointerdown", (event) => {
  if (event.button !== 0) return;
  const mode = interactionMode === "select" ? "select" : "pan";
  pointer = {
    x: event.clientX,
    y: event.clientY,
    lastX: event.clientX,
    lastY: event.clientY,
    moved: false,
    mode,
  };
  canvas.setPointerCapture(event.pointerId);
});

canvas.addEventListener("pointermove", (event) => {
  const rect = canvas.getBoundingClientRect();
  const x = event.clientX - rect.left;
  const y = event.clientY - rect.top;
  if (interactionMode === "select") {
    if (pointer && Math.hypot(event.clientX - pointer.x, event.clientY - pointer.y) > 4) {
      pointer.moved = true;
    }
    showChartTooltip(x, y, event);
    return;
  }
  if (pointer) {
    const dx = event.clientX - pointer.lastX;
    const dy = event.clientY - pointer.lastY;
    if (Math.hypot(event.clientX - pointer.x, event.clientY - pointer.y) > 4) pointer.moved = true;
    if (pointer.moved) {
      if (props.kind === "map") panMap(dx, dy);
      else panScatter(dx, dy);
      pointer.lastX = event.clientX;
      pointer.lastY = event.clientY;
      draw();
      showTooltip("", event);
    } else {
      showChartTooltip(x, y, event);
    }
    return;
  }

  showChartTooltip(x, y, event);
});

canvas.addEventListener("pointerup", (event) => {
  if (!pointer) return;
  const activePointer = pointer;
  const moved = pointer.moved;
  pointer = null;
  canvas.classList.remove("dragging");
  if (moved) {
    if (activePointer.mode === "pan") reportViewportIfNeeded();
    return;
  }
  if (activePointer.mode === "select") {
    const rect = canvas.getBoundingClientRect();
    const x = event.clientX - rect.left;
    const y = event.clientY - rect.top;
    if (props.kind === "map") {
      updateMapHover(x, y, event);
      const point = props.mode === "Individual sales" || props.pinnedSale
        ? salePointAt(x, y)
        : null;
      if (point) {
        sendEvent("select_sale", { sale: saleDetails(point.sale) });
        return;
      }
      const neighbourhood = hitNeighborhood(x, y);
      if (neighbourhood) sendEvent("select_neighbourhood", { neighbourhood });
    } else {
      const point = salePointAt(x, y);
      if (point) sendEvent("select_sale", { sale: saleDetails(point.sale) });
    }
  }
});

canvas.addEventListener("pointercancel", () => {
  pointer = null;
  canvas.classList.remove("dragging");
});
canvas.addEventListener("gotpointercapture", () => {
  if (pointer?.mode === "pan") canvas.classList.add("dragging");
});
canvas.addEventListener("lostpointercapture", () => canvas.classList.remove("dragging"));
canvas.addEventListener("pointerleave", () => {
  if (!pointer) {
    hoveredNeighborhood = null;
    hoveredSaleId = null;
    canvas.classList.remove("has-feature");
    canvas.classList.remove("has-sale");
    if (props.kind === "map" && interactionMode === "select") drawMap();
    else if (props.kind === "scatter") drawScatter();
    showTooltip("", {});
  }
});

panModeButton.addEventListener("click", () => setInteractionMode("pan"));
selectModeButton.addEventListener("click", () => setInteractionMode("select"));
basemapToggle.addEventListener("click", () => {
  basemapVisible = !basemapVisible;
  basemapToggle.textContent = `Basemap: ${basemapVisible ? "On" : "Off"}`;
  basemapToggle.setAttribute("aria-pressed", String(basemapVisible));
  draw();
});

reset.addEventListener("click", () => {
  resetView();
  draw();
  if (props.kind !== "map" || props.mode === "Individual sales") {
    sendEvent("viewport");
  }
});

Streamlit.events.addEventListener(Streamlit.RENDER_EVENT, (event) => {
  const nextProps = event.detail.args || {};
  const signature = `${nextProps.kind}:${nextProps.variable || ""}`;
  if (signature !== currentSignature) {
    currentSignature = signature;
    mapView = null;
    scatterView = null;
    previousMapMode = null;
    loadedPoints = [];
    loadedNeighbourhoods = [];
  }
  const previousFocusSaleId = props.focusSaleId;
  if (Array.isArray(nextProps.points)) loadedPoints = nextProps.points;
  if (Array.isArray(nextProps.neighbourhoods)) {
    loadedNeighbourhoods = nextProps.neighbourhoods;
  }
  props = {
    ...nextProps,
    points: loadedPoints,
    neighbourhoods: loadedNeighbourhoods,
  };
  setTheme(event.detail.theme);
  if (props.kind === "map") {
    const modeChanged = previousMapMode !== null && previousMapMode !== props.mode;
    const focusChanged = previousFocusSaleId !== props.focusSaleId;
    if (focusChanged && props.focusSaleId !== null && props.view?.bounds) {
      mapView = mapViewFromBounds(props.view.bounds);
    } else if (!mapView) {
      mapView = props.view?.bounds ? mapViewFromBounds(props.view.bounds) : mapDefaults();
    }
    previousMapMode = props.mode;
    canvas.style.height = `${props.height || 500}px`;
    if (modeChanged && props.mode === "Individual sales") {
      scheduleViewportReport();
    }
  } else {
    scatterView = props.view || scatterView || scatterDefaults();
    canvas.style.height = `${props.height || 390}px`;
  }
  mapModes.hidden = false;
  basemapToggle.hidden = props.kind !== "map";
  basemapToggle.textContent = `Basemap: ${basemapVisible ? "On" : "Off"}`;
  basemapToggle.setAttribute("aria-pressed", String(basemapVisible));
  canvas.classList.toggle("select-mode", interactionMode === "select");
  panModeButton.setAttribute("aria-label", props.kind === "map" ? "Pan map" : "Pan scatterplot");
  panModeButton.title = props.kind === "map" ? "Drag to pan the map" : "Drag to pan the scatterplot";
  selectModeButton.setAttribute(
    "aria-label",
    props.kind === "map" ? "Select neighbourhood or sale" : "Select sale",
  );
  selectModeButton.title = props.kind === "map"
    ? "Hover and click a neighbourhood or sale"
    : "Hover for details, click a sale to select it";
  panModeButton.setAttribute("aria-pressed", String(interactionMode === "pan"));
  selectModeButton.setAttribute("aria-pressed", String(interactionMode === "select"));
  reset.hidden = props.kind === "map" && props.mode !== "Individual sales" && mapView?.zoom === 1;
  status.style.fontFamily = theme.font || fallbackTheme.font;
  Streamlit.setFrameHeight((props.height || 390) + 30);
  resizeCanvas();
});

new ResizeObserver(resizeCanvas).observe(canvas);
Streamlit.setComponentReady();
