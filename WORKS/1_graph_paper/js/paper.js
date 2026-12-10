const colsInput = document.getElementById("colsInput");
const rowsInput = document.getElementById("rowsInput");
const cellSizeInput = document.getElementById("cellSizeInput");
const modeSelect = document.getElementById("modeSelect");
const textInput = document.getElementById("textInput");
const sheetsContainer = document.getElementById("sheetsContainer");
const statsText = document.getElementById("statsText");
const cellImeInput = document.getElementById("cellImeInput");

// マス目側の選択状態（スロットインデックス基準）
let activeSlot = 0;
let selAnchor = 0;
let selFocus = 0;
let isDragging = false;
let isComposing = false;
let gridFocused = false;
let lastSlots = [];

function clampInt(val, min, max, fallback) {
    const n = parseInt(val, 10);
    if (Number.isNaN(n)) return fallback;
    return Math.min(max, Math.max(min, n));
}

/**
 * 各スロットが元の文字列(rawText)のどの位置(rawIndex)に対応するか記録する
 */
function buildSlotsWithMapping(rawText, cols, rows, mode) {
    const normalized = rawText.replace(/\r\n/g, "\n");
    const lineCapacity = mode === "vertical" ? rows : cols;
    const slots = [];

    for (let i = 0; i < normalized.length; i++) {
    const ch = normalized[i];
    if (ch === "\n") {
        const remainder = slots.length % lineCapacity;
        if (remainder !== 0) {
        const fillCount = lineCapacity - remainder;
        for (let f = 0; f < fillCount; f++) {
            slots.push({
            char: "",
            rawIndex: i,
            isPad: true,
            isNewlineEnd: f === fillCount - 1
            });
        }
        } else {
        // 行末ちょうどで改行した場合の目印スロット
        slots.push({
            char: "",
            rawIndex: i,
            isPad: true,
            isNewlineEnd: true
        });
        }
    } else {
        slots.push({
        char: ch,
        rawIndex: i,
        isPad: false,
        isNewlineEnd: false
        });
    }
    }

    return { normalized, slots };
}

function getSelectionRange() {
    const start = Math.min(selAnchor, selFocus);
    const end = Math.max(selAnchor, selFocus);
    return { start, end };
}

function hasMultiSelection() {
    return selAnchor !== selFocus;
}

/**
 * スロット範囲 [start, end] を rawText 上の文字インデックス範囲 [rawStart, rawEnd) に変換
 */
function slotRangeToRawRange(start, end, slots, rawLength) {
    if (slots.length === 0) {
    return { rawStart: rawLength, rawEnd: rawLength };
    }
    const clampedStart = Math.max(0, Math.min(start, slots.length - 1));
    const clampedEnd = Math.max(0, Math.min(end, slots.length - 1));

    let rawStart = rawLength;
    for (let i = clampedStart; i <= clampedEnd; i++) {
    if (slots[i] && slots[i].rawIndex !== null && slots[i].rawIndex !== undefined) {
        rawStart = slots[i].rawIndex;
        break;
    }
    }

    let rawEnd = rawStart;
    for (let i = clampedEnd; i >= clampedStart; i--) {
    if (slots[i] && slots[i].rawIndex !== null && slots[i].rawIndex !== undefined) {
        rawEnd = slots[i].rawIndex + 1;
        break;
    }
    }

    return { rawStart, rawEnd };
}

/**
 * スロットインデックスから rawText への挿入位置を計算
 */
function slotIndexToInsertPos(slotIdx, slots, rawLength) {
    if (slotIdx >= slots.length) return rawLength;
    const target = slots[slotIdx];
    if (!target || target.rawIndex === null || target.rawIndex === undefined) {
    return rawLength;
    }
    return target.rawIndex;
}

function applyRawTextUpdate(newText, nextSlotIndex) {
    textInput.value = newText;
    if (typeof nextSlotIndex === "number") {
    activeSlot = Math.max(0, nextSlotIndex);
    selAnchor = activeSlot;
    selFocus = activeSlot;
    }
    render();
    if (gridFocused) {
    focusCellInput();
    }
}

function focusCellInput() {
    gridFocused = true;
    cellImeInput.value = "";
    cellImeInput.focus({ preventScroll: true });
}

function insertTextAtSelection(insertedText) {
    const { normalized, slots } = buildSlotsWithMapping(
    textInput.value,
    clampInt(colsInput.value, 1, 40, 20),
    clampInt(rowsInput.value, 1, 40, 15),
    modeSelect.value === "horizontal" ? "horizontal" : "vertical"
    );

    let insertPos;
    if (hasMultiSelection()) {
    const { start, end } = getSelectionRange();
    const { rawStart, rawEnd } = slotRangeToRawRange(start, end, slots, normalized.length);
    const updated = normalized.slice(0, rawStart) + insertedText + normalized.slice(rawEnd);
    const nextSlot = start + insertedText.replace(/\n/g, "").length;
    applyRawTextUpdate(updated, nextSlot);
    return;
    }

    insertPos = slotIndexToInsertPos(activeSlot, slots, normalized.length);
    const updated = normalized.slice(0, insertPos) + insertedText + normalized.slice(insertPos);
    const nextSlot = activeSlot + insertedText.replace(/\n/g, "").length;
    applyRawTextUpdate(updated, nextSlot);
}

function deleteSelectionOrChar(direction) {
    const cols = clampInt(colsInput.value, 1, 40, 20);
    const rows = clampInt(rowsInput.value, 1, 40, 15);
    const mode = modeSelect.value === "horizontal" ? "horizontal" : "vertical";
    const { normalized, slots } = buildSlotsWithMapping(textInput.value, cols, rows, mode);

    if (hasMultiSelection()) {
    const { start, end } = getSelectionRange();
    const { rawStart, rawEnd } = slotRangeToRawRange(start, end, slots, normalized.length);
    const updated = normalized.slice(0, rawStart) + normalized.slice(rawEnd);
    applyRawTextUpdate(updated, start);
    return;
    }

    if (direction === "backward") {
    // 現在のマス、または直前の文字を削除
    const targetSlot = activeSlot < slots.length ? activeSlot : slots.length - 1;
    if (targetSlot < 0 || normalized.length === 0) return;

    const slotObj = slots[targetSlot];
    let delIdx = slotObj ? slotObj.rawIndex : normalized.length - 1;
    if (slotObj && slotObj.isPad && delIdx > 0) {
        // 空マスをクリックした場合はその直前の文字を削除
        delIdx = delIdx - 1;
    } else if (!slotObj && normalized.length > 0) {
        delIdx = normalized.length - 1;
    }
    if (delIdx < 0 || delIdx >= normalized.length) return;

    const updated = normalized.slice(0, delIdx) + normalized.slice(delIdx + 1);
    const nextSlot = Math.max(0, targetSlot - (slotObj && !slotObj.isPad ? 1 : 0));
    applyRawTextUpdate(updated, nextSlot);
    } else if (direction === "forward") {
    if (activeSlot >= slots.length) return;
    const slotObj = slots[activeSlot];
    const delIdx = slotObj ? slotObj.rawIndex : -1;
    if (delIdx < 0 || delIdx >= normalized.length) return;

    const updated = normalized.slice(0, delIdx) + normalized.slice(delIdx + 1);
    applyRawTextUpdate(updated, activeSlot);
    }
}

function getSelectedTextForClipboard() {
    const cols = clampInt(colsInput.value, 1, 40, 20);
    const rows = clampInt(rowsInput.value, 1, 40, 15);
    const mode = modeSelect.value === "horizontal" ? "horizontal" : "vertical";
    const { slots } = buildSlotsWithMapping(textInput.value, cols, rows, mode);

    const { start, end } = hasMultiSelection()
    ? getSelectionRange()
    : { start: activeSlot, end: activeSlot };

    if (start >= slots.length) return "";
    const clampedEnd = Math.min(end, slots.length - 1);

    let out = "";
    for (let i = start; i <= clampedEnd; i++) {
    const s = slots[i];
    if (!s) continue;
    if (s.char) {
        out += s.char;
    } else if (s.isNewlineEnd) {
        out += "\n";
    }
    }
    return out;
}

function render() {
    const cols = clampInt(colsInput.value, 1, 40, 20);
    const rows = clampInt(rowsInput.value, 1, 40, 15);
    const cellSize = clampInt(cellSizeInput.value, 18, 64, 32);
    const mode = modeSelect.value === "horizontal" ? "horizontal" : "vertical";

    document.documentElement.style.setProperty("--cell-size", `${cellSize}px`);

    const perSheet = cols * rows;
    const { slots } = buildSlotsWithMapping(textInput.value, cols, rows, mode);
    lastSlots = slots;

    const sheetCount = Math.max(1, Math.ceil(slots.length / perSheet));
    const visibleCharCount = textInput.value.replace(/\n/g, "").length;
    statsText.textContent = `${visibleCharCount}文字 / ${sheetCount}枚目（${perSheet}マス/枚）`;

    const { start: selStart, end: selEnd } = getSelectionRange();
    const showRange = hasMultiSelection();

    const fragment = document.createDocumentFragment();

    for (let s = 0; s < sheetCount; s++) {
    const wrapper = document.createElement("div");
    wrapper.className = "sheet-wrapper";

    const meta = document.createElement("div");
    meta.className = "sheet-meta";
    meta.textContent = `${s + 1} / ${sheetCount} 枚目（${cols} × ${rows}）`;
    wrapper.appendChild(meta);

    const grid = document.createElement("div");
    grid.className = `grid ${mode}`;
    grid.style.gridTemplateColumns = `repeat(${cols}, var(--cell-size))`;
    grid.style.gridTemplateRows = `repeat(${rows}, var(--cell-size))`;

    const startIdx = s * perSheet;

    for (let i = 0; i < perSheet; i++) {
        const globalIdx = startIdx + i;
        const cell = document.createElement("div");
        cell.className = "cell";
        cell.dataset.slotIndex = String(globalIdx);
        cell.textContent = slots[globalIdx]?.char || "";

        if (gridFocused && globalIdx === activeSlot) {
        cell.classList.add("active");
        }
        if (gridFocused && showRange && globalIdx >= selStart && globalIdx <= selEnd) {
        cell.classList.add("selected");
        }

        if (mode === "vertical") {
        const colFromRight = Math.floor(i / rows);
        const gridCol = cols - colFromRight;
        const gridRow = (i % rows) + 1;
        cell.style.gridColumn = String(gridCol);
        cell.style.gridRow = String(gridRow);
        } else {
        const gridCol = (i % cols) + 1;
        const gridRow = Math.floor(i / cols) + 1;
        cell.style.gridColumn = String(gridCol);
        cell.style.gridRow = String(gridRow);
        }

        cell.addEventListener("mousedown", (e) => {
        if (e.button !== 0) return;
        e.preventDefault();
        isDragging = true;

        if (e.shiftKey) {
            selFocus = globalIdx;
            activeSlot = globalIdx;
        } else {
            activeSlot = globalIdx;
            selAnchor = globalIdx;
            selFocus = globalIdx;
        }
        gridFocused = true;
        render();
        focusCellInput();
        });

        cell.addEventListener("mouseenter", () => {
        if (!isDragging) return;
        selFocus = globalIdx;
        activeSlot = globalIdx;
        render();
        });

        grid.appendChild(cell);
    }

    wrapper.appendChild(grid);
    fragment.appendChild(wrapper);
    }

    sheetsContainer.innerHTML = "";
    sheetsContainer.appendChild(fragment);
}

window.addEventListener("mouseup", () => {
    isDragging = false;
});

// テキスト欄フォーカス時はマス目選択ハイライトを外す
textInput.addEventListener("focus", () => {
    gridFocused = false;
    render();
});

// マス目入力用インプットのイベント処理（通常入力 & IME）
cellImeInput.addEventListener("compositionstart", () => {
    isComposing = true;
});

cellImeInput.addEventListener("compositionend", (e) => {
    isComposing = false;
    const val = e.data || cellImeInput.value;
    cellImeInput.value = "";
    if (val) {
    insertTextAtSelection(val);
    }
});

cellImeInput.addEventListener("input", () => {
    if (isComposing) return;
    const val = cellImeInput.value;
    cellImeInput.value = "";
    if (val) {
    insertTextAtSelection(val);
    }
});

cellImeInput.addEventListener("keydown", (e) => {
    if (isComposing) return;

    const cols = clampInt(colsInput.value, 1, 40, 20);
    const rows = clampInt(rowsInput.value, 1, 40, 15);
    const mode = modeSelect.value === "horizontal" ? "horizontal" : "vertical";
    const maxSlot = Math.max(cols * rows, lastSlots.length);

    if (e.key === "Backspace") {
    e.preventDefault();
    deleteSelectionOrChar("backward");
    return;
    }
    if (e.key === "Delete") {
    e.preventDefault();
    deleteSelectionOrChar("forward");
    return;
    }
    if (e.key === "Enter") {
    e.preventDefault();
    insertTextAtSelection("\n");
    return;
    }

    // 矢印キーによるマス移動（Shift併用で範囲選択）
    let delta = 0;
    if (mode === "horizontal") {
    if (e.key === "ArrowRight") delta = 1;
    else if (e.key === "ArrowLeft") delta = -1;
    else if (e.key === "ArrowDown") delta = cols;
    else if (e.key === "ArrowUp") delta = -cols;
    } else {
    // 縦書き: 下が次、上が前、左が次の列、右が前の列
    if (e.key === "ArrowDown") delta = 1;
    else if (e.key === "ArrowUp") delta = -1;
    else if (e.key === "ArrowLeft") delta = rows;
    else if (e.key === "ArrowRight") delta = -rows;
    }

    if (delta !== 0) {
    e.preventDefault();
    const nextPos = Math.max(0, Math.min(maxSlot, activeSlot + delta));
    activeSlot = nextPos;
    if (e.shiftKey) {
        selFocus = nextPos;
    } else {
        selAnchor = nextPos;
        selFocus = nextPos;
    }
    render();
    focusCellInput();
    }
});

// マス目選択中のコピー・切り取り・貼り付け
document.addEventListener("copy", (e) => {
    if (!gridFocused || document.activeElement === textInput) return;
    const text = getSelectedTextForClipboard();
    if (text !== undefined) {
    e.preventDefault();
    e.clipboardData.setData("text/plain", text);
    }
});

document.addEventListener("cut", (e) => {
    if (!gridFocused || document.activeElement === textInput) return;
    const text = getSelectedTextForClipboard();
    if (text !== undefined) {
    e.preventDefault();
    e.clipboardData.setData("text/plain", text);
    deleteSelectionOrChar("backward");
    }
});

document.addEventListener("paste", (e) => {
    if (!gridFocused || document.activeElement === textInput) return;
    const pasted = e.clipboardData.getData("text/plain");
    if (pasted !== undefined) {
    e.preventDefault();
    insertTextAtSelection(pasted);
    }
});

[colsInput, rowsInput, cellSizeInput, modeSelect, textInput].forEach((el) => {
    el.addEventListener("input", render);
    el.addEventListener("change", render);
});

render();