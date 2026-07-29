const WIDTH = 384;
const canvas = document.getElementById("labelCanvas");
const ctx = canvas.getContext("2d", { willReadFrequently: true });
const statusEl = document.getElementById("status");
const controls = {};
const objectInputs = [
  "selectedText",
  "selectedX",
  "selectedY",
  "selectedW",
  "selectedH",
  "selectedSize",
  "selectedStroke",
  "selectedFont",
];

let activeTool = "select";
let selectedId = null;
let drag = null;
let nextId = 1;
let batchPreviewIndex = -1;
const objects = [];

[
  "message",
  "shape",
  "align",
  "height",
  "fontSize",
  "fontFamily",
  "border",
  "radius",
  "padX",
  "padY",
  "imageInput",
  "threshold",
  "address",
  "channel",
  "deviceSelect",
  "batchItems",
  "batchPause",
  ...objectInputs,
].forEach((id) => {
  controls[id] = document.getElementById(id);
});

function value(id) {
  return controls[id].value;
}

function numberValue(id, fallback = 0) {
  const parsed = Number.parseInt(value(id), 10);
  return Number.isFinite(parsed) ? parsed : fallback;
}

function selectedObject() {
  return objects.find((object) => object.id === selectedId) || null;
}

function setStatus(message, error = false) {
  statusEl.textContent = message;
  statusEl.classList.toggle("error", error);
}

function setTool(tool) {
  activeTool = tool;
  document.querySelectorAll(".tool[data-tool]").forEach((button) => {
    button.classList.toggle("active", button.dataset.tool === tool);
  });
}

function canvasPoint(event) {
  const rect = canvas.getBoundingClientRect();
  return {
    x: ((event.clientX - rect.left) / rect.width) * canvas.width,
    y: ((event.clientY - rect.top) / rect.height) * canvas.height,
  };
}

function roundedRectPath(context, x, y, width, height, radius) {
  const r = Math.max(0, Math.min(radius, Math.abs(width) / 2, Math.abs(height) / 2));
  context.beginPath();
  context.moveTo(x + r, y);
  context.lineTo(x + width - r, y);
  context.quadraticCurveTo(x + width, y, x + width, y + r);
  context.lineTo(x + width, y + height - r);
  context.quadraticCurveTo(x + width, y + height, x + width - r, y + height);
  context.lineTo(x + r, y + height);
  context.quadraticCurveTo(x, y + height, x, y + height - r);
  context.lineTo(x, y + r);
  context.quadraticCurveTo(x, y, x + r, y);
}

function drawArrowHead(x1, y1, x2, y2, size) {
  const angle = Math.atan2(y2 - y1, x2 - x1);
  ctx.beginPath();
  ctx.moveTo(x2, y2);
  ctx.lineTo(x2 - size * Math.cos(angle - Math.PI / 6), y2 - size * Math.sin(angle - Math.PI / 6));
  ctx.moveTo(x2, y2);
  ctx.lineTo(x2 - size * Math.cos(angle + Math.PI / 6), y2 - size * Math.sin(angle + Math.PI / 6));
  ctx.stroke();
}

function drawLabelBorder() {
  const shape = value("shape");
  const border = numberValue("border", 0);
  if (shape === "none" || border <= 0) return;
  const inset = Math.ceil(border / 2);
  ctx.strokeStyle = "#000";
  ctx.lineWidth = border;
  if (shape === "rect") {
    ctx.strokeRect(inset, inset, WIDTH - inset * 2, canvas.height - inset * 2);
  } else if (shape === "rounded") {
    roundedRectPath(ctx, inset, inset, WIDTH - inset * 2, canvas.height - inset * 2, numberValue("radius", 28));
    ctx.stroke();
  } else if (shape === "ellipse") {
    ctx.beginPath();
    ctx.ellipse(WIDTH / 2, canvas.height / 2, WIDTH / 2 - inset, canvas.height / 2 - inset, 0, 0, Math.PI * 2);
    ctx.stroke();
  }
}

function drawMainText(messageOverride = null) {
  const text = (messageOverride === null ? value("message") : messageOverride).trim();
  if (!text) return;
  const fontSize = numberValue("fontSize", 42);
  const padX = numberValue("padX", 24);
  const padY = numberValue("padY", 24);
  const maxWidth = WIDTH - padX * 2;
  const lineHeight = Math.round(fontSize * 1.18);
  const fontFamily = value("fontFamily");
  const font = `700 ${fontSize}px ${fontFamily}`;
  const lines = wrapCanvasText(text.toUpperCase(), maxWidth, font);
  const blockHeight = lines.length * lineHeight;
  let y = Math.max(padY + fontSize, (canvas.height - blockHeight) / 2 + fontSize * 0.8);
  ctx.fillStyle = "#000";
  ctx.font = font;
  ctx.textBaseline = "alphabetic";
  ctx.textAlign = value("align");
  const x = value("align") === "left" ? padX : value("align") === "right" ? WIDTH - padX : WIDTH / 2;
  lines.forEach((line) => {
    ctx.fillText(line, x, y, maxWidth);
    y += lineHeight;
  });
}

function wrapCanvasText(text, maxWidth, font) {
  const words = text.split(/\s+/).filter(Boolean);
  const lines = [];
  let line = "";
  ctx.font = font;
  for (const word of words) {
    const candidate = line ? `${line} ${word}` : word;
    if (ctx.measureText(candidate).width <= maxWidth) {
      line = candidate;
      continue;
    }
    if (line) {
      lines.push(line);
      line = "";
    }
    if (ctx.measureText(word).width <= maxWidth) {
      line = word;
      continue;
    }
    let fragment = "";
    for (const character of word) {
      const next = fragment + character;
      if (fragment && ctx.measureText(next).width > maxWidth) {
        lines.push(fragment);
        fragment = character;
      } else {
        fragment = next;
      }
    }
    line = fragment;
  }
  if (line) lines.push(line);
  return lines.length ? lines : [""];
}

function requiredHeightForMessage(messageOverride = null) {
  const text = (messageOverride === null ? value("message") : messageOverride).trim();
  if (!text) return numberValue("height", 160);
  const fontSize = numberValue("fontSize", 42);
  const padX = numberValue("padX", 24);
  const padY = numberValue("padY", 24);
  const font = `700 ${fontSize}px ${value("fontFamily")}`;
  const lines = wrapCanvasText(text.toUpperCase(), WIDTH - padX * 2, font);
  return Math.ceil(lines.length * Math.round(fontSize * 1.18) + padY * 2);
}

function drawObject(object) {
  ctx.save();
  ctx.strokeStyle = "#000";
  ctx.fillStyle = "#000";
  ctx.lineWidth = object.stroke || 3;

  if (object.type === "image") {
    ctx.drawImage(object.image, object.x, object.y, object.w, object.h);
  } else if (object.type === "text") {
    ctx.font = `700 ${object.size || 28}px ${object.font || "Segoe UI, Arial, sans-serif"}`;
    ctx.textBaseline = "top";
    ctx.textAlign = "left";
    ctx.fillText(object.text || "TEXTO", object.x, object.y, object.w || 180);
  } else if (object.type === "line" || object.type === "arrow") {
    ctx.beginPath();
    ctx.moveTo(object.x, object.y);
    ctx.lineTo(object.x + object.w, object.y + object.h);
    ctx.stroke();
    if (object.type === "arrow") {
      drawArrowHead(object.x, object.y, object.x + object.w, object.y + object.h, 14 + (object.stroke || 3));
    }
  } else if (object.type === "rect") {
    ctx.strokeRect(object.x, object.y, object.w, object.h);
  } else if (object.type === "roundrect") {
    roundedRectPath(ctx, object.x, object.y, object.w, object.h, object.radius || 16);
    ctx.stroke();
  } else if (object.type === "ellipse" || object.type === "circle") {
    const rx = Math.abs(object.w) / 2;
    const ry = object.type === "circle" ? rx : Math.abs(object.h) / 2;
    ctx.beginPath();
    ctx.ellipse(object.x + object.w / 2, object.y + object.h / 2, rx, ry, 0, 0, Math.PI * 2);
    ctx.stroke();
  }

  if (object.id === selectedId) {
    drawSelection(object);
  }
  ctx.restore();
}

function drawSelection(object) {
  const box = objectBounds(object);
  ctx.save();
  ctx.setLineDash([5, 4]);
  ctx.lineWidth = 1;
  ctx.strokeStyle = "#0f766e";
  ctx.strokeRect(box.x - 3, box.y - 3, box.w + 6, box.h + 6);
  ctx.restore();
}

function objectBounds(object) {
  if (object.type === "line" || object.type === "arrow") {
    const x = Math.min(object.x, object.x + object.w);
    const y = Math.min(object.y, object.y + object.h);
    return { x, y, w: Math.abs(object.w), h: Math.abs(object.h) };
  }
  if (object.type === "text") {
    return { x: object.x, y: object.y, w: object.w || 180, h: object.size || 28 };
  }
  return { x: object.x, y: object.y, w: object.w, h: object.h };
}

function hitTest(point) {
  for (let index = objects.length - 1; index >= 0; index -= 1) {
    const object = objects[index];
    const box = objectBounds(object);
    if (point.x >= box.x - 8 && point.x <= box.x + box.w + 8 && point.y >= box.y - 8 && point.y <= box.y + box.h + 8) {
      return object;
    }
  }
  return null;
}

function previewMessage() {
  const items = batchItems();
  if (batchPreviewIndex < 0 || batchPreviewIndex >= items.length) return null;
  return items[batchPreviewIndex];
}

function render(messageOverride = previewMessage()) {
  const height = Math.max(64, numberValue("height", 160), requiredHeightForMessage(messageOverride));
  canvas.width = WIDTH;
  canvas.height = height;
  ctx.fillStyle = "#fff";
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  drawLabelBorder();
  objects.forEach(drawObject);
  drawMainText(messageOverride);
}

function createObject(type, point) {
  const base = { id: nextId++, type, x: point.x, y: point.y, w: 96, h: 56, stroke: 3 };
  if (type === "text") {
    Object.assign(base, {
      text: "TEXTO",
      w: 170,
      h: 32,
      size: 28,
      font: value("fontFamily"),
    });
  } else if (type === "line" || type === "arrow") {
    Object.assign(base, { w: 120, h: 0 });
  } else if (type === "circle") {
    Object.assign(base, { w: 72, h: 72 });
  } else if (type === "roundrect") {
    Object.assign(base, { radius: 16 });
  }
  objects.push(base);
  selectedId = base.id;
  syncSelectedPanel();
  render();
}

function syncSelectedPanel() {
  const object = selectedObject();
  objectInputs.forEach((id) => {
    controls[id].disabled = !object;
  });
  document.getElementById("deleteObjectBtn").disabled = !object;
  if (!object) {
    objectInputs.forEach((id) => (controls[id].value = ""));
    return;
  }
  controls.selectedText.value = object.text || "";
  controls.selectedX.value = Math.round(object.x);
  controls.selectedY.value = Math.round(object.y);
  controls.selectedW.value = Math.round(object.w || 0);
  controls.selectedH.value = Math.round(object.h || 0);
  controls.selectedSize.value = object.size || "";
  controls.selectedStroke.value = object.stroke || 3;
  controls.selectedFont.value = object.font || value("fontFamily");
}

function applySelectedPanel() {
  const object = selectedObject();
  if (!object) return;
  if (object.type === "text") object.text = value("selectedText");
  object.x = numberValue("selectedX", object.x);
  object.y = numberValue("selectedY", object.y);
  object.w = numberValue("selectedW", object.w);
  object.h = numberValue("selectedH", object.h);
  if (object.type === "text") object.size = numberValue("selectedSize", object.size || 28);
  if (object.type === "text") object.font = value("selectedFont");
  object.stroke = numberValue("selectedStroke", object.stroke || 3);
  render();
}

function packedRaster(messageOverride = null) {
  render(messageOverride);
  const threshold = numberValue("threshold", 150);
  const imageData = ctx.getImageData(0, 0, canvas.width, canvas.height).data;
  const rowBytes = Math.ceil(canvas.width / 8);
  const out = new Uint8Array(rowBytes * canvas.height);
  for (let y = 0; y < canvas.height; y += 1) {
    for (let x = 0; x < canvas.width; x += 1) {
      const p = (y * canvas.width + x) * 4;
      const gray = imageData[p] * 0.299 + imageData[p + 1] * 0.587 + imageData[p + 2] * 0.114;
      if (gray < threshold) out[y * rowBytes + Math.floor(x / 8)] |= 1 << (7 - (x % 8));
    }
  }
  let binary = "";
  out.forEach((byte) => {
    binary += String.fromCharCode(byte);
  });
  const packed = { rasterBase64: btoa(binary), height: canvas.height };
  render();
  return packed;
}

function batchItems() {
  return value("batchItems")
    .split(/\r?\n/)
    .map((item) => item.trim())
    .filter(Boolean);
}

function updateBatchPreview(index = batchPreviewIndex) {
  const items = batchItems();
  const position = document.getElementById("batchPreviewPosition");
  if (!items.length) {
    batchPreviewIndex = -1;
    position.textContent = "No batch preview";
  } else {
    batchPreviewIndex = Math.max(0, Math.min(index < 0 ? 0 : index, items.length - 1));
    position.textContent = `${batchPreviewIndex + 1} / ${items.length}: ${items[batchPreviewIndex]}`;
  }
  document.getElementById("previousBatchBtn").disabled = batchPreviewIndex <= 0;
  document.getElementById("nextBatchBtn").disabled =
    batchPreviewIndex < 0 || batchPreviewIndex >= items.length - 1;
  render();
}

async function sendPrint(dryRun, useBatch = false) {
  const items = useBatch ? batchItems() : [];
  if (useBatch && !items.length) {
    setStatus("Add at least one non-empty line to the batch list", true);
    return;
  }
  setStatus(dryRun ? "Preparing..." : useBatch ? `Printing batch of ${items.length} labels...` : "Printing...");
  const payload = {
    address: value("address"),
    channel: numberValue("channel", 1),
    width: WIDTH,
    height: canvas.height,
    dryRun,
  };
  if (useBatch) {
    payload.labels = items.map((item) => packedRaster(item));
    payload.pause = Number.parseFloat(value("batchPause"));
  } else {
    Object.assign(payload, packedRaster());
  }
  try {
    const response = await fetch("/api/print", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const result = await response.json();
    if (!result.ok) throw new Error(result.error || "Error");
    setStatus(
      dryRun
        ? `Prepared ${result.jobs} label(s): ${result.bytes} bytes`
        : `Printed ${result.jobs} label(s): ${result.bytes} bytes in ${result.chunks} chunks`,
    );
  } catch (error) {
    setStatus(error.message, true);
  }
}

async function refreshDevices() {
  setStatus("Scanning paired Bluetooth devices...");
  try {
    const response = await fetch("/api/devices");
    const result = await response.json();
    if (!result.ok) throw new Error(result.error || "No se pudo buscar");
    controls.deviceSelect.innerHTML = "";
    const manual = new Option("Manual address", "");
    controls.deviceSelect.add(manual);
    result.devices.forEach((device) => {
      controls.deviceSelect.add(new Option(`${device.name} (${device.address})`, device.address));
    });
    const preferred = result.devices.find((device) => device.name.toUpperCase().includes("TP2")) || result.devices[0];
    if (preferred) {
      controls.deviceSelect.value = preferred.address;
      controls.address.value = preferred.address;
    }
    setStatus(result.devices.length ? `${result.devices.length} device(s) found` : "No paired Bluetooth devices found; use manual address");
  } catch (error) {
    setStatus(error.message, true);
  }
}

function addImageFromFile(file) {
  if (!file) return;
  const url = URL.createObjectURL(file);
  const img = new Image();
  img.onload = () => {
    const maxWidth = 160;
    const scale = Math.min(1, maxWidth / img.width);
    const object = {
      id: nextId++,
      type: "image",
      image: img,
      x: WIDTH / 2 - (img.width * scale) / 2,
      y: canvas.height / 2 - (img.height * scale) / 2,
      w: img.width * scale,
      h: img.height * scale,
      stroke: 1,
    };
    objects.push(object);
    selectedId = object.id;
    syncSelectedPanel();
    URL.revokeObjectURL(url);
    render();
  };
  img.src = url;
}

document.getElementById("toolstrip").addEventListener("click", (event) => {
  const tool = event.target.dataset.tool;
  if (tool) setTool(tool);
});

canvas.addEventListener("pointerdown", (event) => {
  const point = canvasPoint(event);
  if (activeTool !== "select") {
    createObject(activeTool, point);
    setTool("select");
    return;
  }
  const object = hitTest(point);
  selectedId = object ? object.id : null;
  syncSelectedPanel();
  render();
  if (object) {
    drag = { id: object.id, dx: point.x - object.x, dy: point.y - object.y };
    canvas.setPointerCapture(event.pointerId);
  }
});

canvas.addEventListener("pointermove", (event) => {
  if (!drag) return;
  const object = selectedObject();
  if (!object || object.id !== drag.id) return;
  const point = canvasPoint(event);
  object.x = point.x - drag.dx;
  object.y = point.y - drag.dy;
  syncSelectedPanel();
  render();
});

canvas.addEventListener("pointerup", (event) => {
  drag = null;
  try {
    canvas.releasePointerCapture(event.pointerId);
  } catch (_) {}
});

["input", "change"].forEach((eventName) => {
  ["message", "shape", "align", "height", "fontSize", "fontFamily", "border", "radius", "padX", "padY", "threshold"].forEach((id) => {
    controls[id].addEventListener(eventName, render);
  });
  objectInputs.forEach((id) => controls[id].addEventListener(eventName, applySelectedPanel));
});

controls.deviceSelect.addEventListener("change", () => {
  if (controls.deviceSelect.value) controls.address.value = controls.deviceSelect.value;
});
document.getElementById("refreshDevicesBtn").addEventListener("click", refreshDevices);
document.getElementById("dryRunBtn").addEventListener("click", () => sendPrint(true));
document.getElementById("printBtn").addEventListener("click", () => sendPrint(false));
document.getElementById("printBatchBtn").addEventListener("click", () => sendPrint(false, true));
document.getElementById("previousBatchBtn").addEventListener("click", () => {
  updateBatchPreview(batchPreviewIndex - 1);
});
document.getElementById("nextBatchBtn").addEventListener("click", () => {
  updateBatchPreview(batchPreviewIndex + 1);
});
document.getElementById("addImageBtn").addEventListener("click", () => controls.imageInput.click());
document.getElementById("deleteObjectBtn").addEventListener("click", () => {
  const index = objects.findIndex((object) => object.id === selectedId);
  if (index >= 0) objects.splice(index, 1);
  selectedId = null;
  syncSelectedPanel();
  render();
});
controls.imageInput.addEventListener("change", () => addImageFromFile(controls.imageInput.files[0]));
controls.batchItems.addEventListener("input", () => updateBatchPreview(batchPreviewIndex));

syncSelectedPanel();
updateBatchPreview();
render();
refreshDevices();
