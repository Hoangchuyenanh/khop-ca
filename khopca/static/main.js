"use strict";

const byId = (id) => document.getElementById(id);
const dataDialog = byId("data-dialog");
const confirmDialog = byId("confirm-dialog");
const uploadForm = byId("upload-form");
const queue = byId("queue-content");
const evidence = byId("evidence-content");
const main = byId("main");

const moneyFormat = new Intl.NumberFormat("vi-VN");
const dateFormat = new Intl.DateTimeFormat("vi-VN", {
  timeZone: "Asia/Ho_Chi_Minh",
  day: "2-digit",
  month: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
});

const statuses = {
  suggested: ["Có gợi ý", "sparkle"],
  review: ["Cần kiểm tra", "warning"],
  unmatched: ["Chưa có đơn", "empty"],
  debit: ["Tiền ra", "out"],
  confirmed: ["Đã ghép", "check"],
  deferred: ["Để chờ", "pause"],
  open: ["Còn mở", null],
};

// A "suggested" row is shown by how it was found. Both kinds still need confirmation.
const suggestionKinds = {
  exact_id: ["Khớp chính xác", "link", "by-id"],
  ranked_match: ["Gợi ý AI", "sparkle", "by-ai"],
};

const importNextSteps = {
  413: "Chọn tệp nhỏ hơn, tối đa 128 KB mỗi tệp, rồi bấm “Nhập dữ liệu”.",
  422: "Sửa tệp theo thông báo, chọn lại rồi bấm “Nhập dữ liệu”.",
};

const reasons = {
  exact_id: "Mã đơn trong lời nhắn khớp với mã trên bảng đơn.",
  ranked_match: "Lời nhắn gần với ghi chú của đơn đứng đầu. Nếu chỉ có giờ hẹn hoặc người đến lấy, hãy chọn Để chờ và hỏi lại khách.",
  generic_memo: "Lời nhắn chưa đủ để phân biệt các đơn cùng số tiền.",
  conflicting_ids: "Lời nhắn chứa nhiều mã đơn. Hãy kiểm tra lại chứng từ.",
  unknown_order_id: "Mã trong lời nhắn chưa xuất hiện trong bảng đơn.",
  id_amount_mismatch: "Số tiền của đơn ghi trong lời nhắn khác số tiền khoản thu.",
  ambiguous: "Các đơn cùng tiền có điểm xếp hạng gần nhau.",
  competing_transactions: "Nhiều khoản thu có thể thuộc cùng một đơn.",
  insufficient_evidence: "Chứng từ hiện có chưa đủ để đưa ra gợi ý.",
  model_unavailable: "AI đang gián đoạn. Hãy kiểm tra lời nhắn và ghi chú gốc.",
  non_credit: "Dòng ghi nợ được giữ trong danh sách ngoại lệ.",
  no_equal_amount: "Bảng đơn chưa có đơn mở cùng số tiền.",
};

const signalLabels = {
  same_amount: "Cùng số tiền",
  exact_id: "Trùng mã đơn",
};

const emptyState = {
  version: null,
  orders: [],
  transactions: [],
  matches: [],
  decisions: [],
  model_available: true,
  sample: null,
};

let state = emptyState;
let selectedId = null;
let selectedOrderId = null;
let filter = "all";
let busy = false;
let loadedDataset = null;

function element(tag, className, value) {
  const item = document.createElement(tag);
  if (className) item.className = className;
  if (value !== undefined) item.textContent = value;
  return item;
}

function icon(name) {
  const item = element("span", "icon icon-" + name);
  item.setAttribute("aria-hidden", "true");
  return item;
}

function button(label, className, action) {
  const item = element("button", "button " + className, label);
  item.type = "button";
  item.dataset.whileLoading = "";
  item.disabled = busy;
  item.addEventListener("click", action);
  return item;
}

function money(value) {
  return moneyFormat.format(value) + " ₫";
}

function dateLabel(value) {
  const iso = value.replace(" ", "T");
  const withZone = /(?:Z|[+-]\d{2}:?\d{2})$/i.test(iso) ? iso : iso + "+07:00";
  const date = new Date(withZone);
  return Number.isNaN(date.getTime()) ? value : dateFormat.format(date);
}

function setBusy(pending) {
  busy = pending;
  main.setAttribute("aria-busy", String(pending));
  for (const control of document.querySelectorAll("[data-while-loading]")) {
    control.disabled = pending;
  }
  const progress = byId("data-progress");
  progress.hidden = !pending || !dataDialog.open;
  if (!progress.hidden) progress.focus();
}

function announce(message) {
  byId("announcement").textContent = message;
}

function showError(message = "", retry = false) {
  byId("error").hidden = !message;
  byId("retry").hidden = !retry;
  const alert = byId("error-message");
  alert.textContent = message;
  if (message) alert.focus();
}

function showUploadError(message = "", nextStep = "") {
  const alert = byId("upload-error");
  alert.hidden = !message;
  alert.textContent = message;
  if (nextStep) alert.append(" ", element("span", "dialog-next", nextStep));
  if (message) alert.focus();
}

function showSelection() {
  const hasOrders = uploadForm.elements.orders.files.length > 0;
  const hasTransactions = uploadForm.elements.transactions.files.length > 0;
  let message = "";
  if (hasOrders && hasTransactions) message = "Đã chọn đủ hai tệp. Bấm “Nhập dữ liệu” để tiếp tục.";
  else if (hasOrders) message = "Đã chọn tệp đơn hàng. Còn thiếu tệp bảng thu.";
  else if (hasTransactions) message = "Đã chọn tệp bảng thu. Còn thiếu tệp đơn hàng.";
  byId("upload-selection").textContent = message;
}

async function request(path, options = {}) {
  let response;
  try {
    response = await fetch(path, {...options, credentials: "same-origin", cache: "no-store"});
  } catch {
    throw new Error("Chưa kết nối được với Khớp Ca. Hãy thử lại.");
  }
  if (!response.ok) {
    const problem = await response.json().catch(() => null);
    const error = new Error(typeof problem?.detail === "string" && problem.detail
      ? problem.detail
      : "Khớp Ca chưa hoàn thành thao tác. Hãy thử lại.");
    error.status = response.status;
    throw error;
  }
  return response;
}

function postJson(path, body) {
  return request(path, {
    method: "POST",
    headers: {"Content-Type": "application/json", ...versionHeader()},
    body: JSON.stringify(body),
  });
}

function versionHeader() {
  return {"X-Khopca-Version": state.version ?? "new"};
}

async function run(task, onError = (error) => showError(error.message)) {
  if (busy) return;
  const previousFocus = document.activeElement;
  showError();
  setBusy(true);
  try {
    await task();
  } catch (error) {
    await onError(error);
  } finally {
    setBusy(false);
    if (document.activeElement === document.body && previousFocus?.isConnected) {
      previousFocus.focus({preventScroll: true});
    }
  }
}

function statusBadge(status, reasonCode) {
  const kind = status === "suggested" ? suggestionKinds[reasonCode] : undefined;
  const [label, symbol, variant] = kind ?? statuses[status];
  const badge = element("span", "badge " + status + (variant ? " " + variant : ""));
  if (symbol) badge.append(icon(symbol));
  badge.append(document.createTextNode(label));
  return badge;
}

function readWorkspace() {
  const orders = new Map(state.orders.map((order) => [order.order_id, order]));
  const matches = new Map(state.matches.map((match) => [match.transaction_id, match]));
  const decisions = new Map(state.decisions.map((decision) => [decision.transaction_id, decision]));
  const closedOrders = new Set();
  const rows = state.transactions.map((transaction) => {
    const id = transaction.transaction_id;
    const match = matches.get(id);
    const decision = decisions.get(id);
    let status = transaction.direction === "debit" ? "debit" : (match?.status ?? "unmatched");
    if (decision?.action === "confirm") {
      status = "confirmed";
      closedOrders.add(decision.order_id);
    } else if (decision?.action === "defer") {
      status = "deferred";
    }
    return {transaction, match, decision, status};
  });
  const openOrders = state.orders.filter((order) => !closedOrders.has(order.order_id));
  return {orders, closedOrders, rows, openOrders};
}

function needsReview(row) {
  return ["review", "unmatched", "debit", "deferred"].includes(row.status);
}

function renderStats({rows}) {
  const suggested = rows.filter((row) => row.status === "suggested");
  const confirmed = rows.filter((row) => row.status === "confirmed");
  const credits = rows.filter((row) => row.transaction.direction === "credit").length;
  byId("stat-total").textContent = rows.length;
  byId("stat-total-note").textContent = credits + " dòng ghi có";
  byId("stat-suggested").textContent = suggested.length;
  byId("stat-review").textContent = rows.filter(needsReview).length;
  byId("stat-confirmed").textContent = confirmed.length;
  byId("stat-confirmed-note").textContent = money(confirmed.reduce(
    (total, row) => total + row.transaction.amount_vnd, 0,
  ));
}

function queueRow({id, note, amount, date, status, reasonCode}) {
  const openOrder = status === "open";
  const row = element("button", "queue-row");
  const copy = element("span", "row-copy");
  copy.append(element("strong", "", note || "—"), element("small", "", id + " · " + dateLabel(date)));
  row.append(copy, element("span", "row-amount", money(amount)), statusBadge(status, reasonCode));
  row.type = "button";
  row.dataset[openOrder ? "order" : "tx"] = id;
  row.setAttribute("aria-current", String(id === (openOrder ? selectedOrderId : selectedId)));
  row.setAttribute("aria-controls", "evidence");
  row.addEventListener("click", () => {
    if (openOrder) selectedOrderId = id;
    else selectedId = id;
    renderWorkspace();
    focusEvidence();
  });
  const listItem = element("li");
  listItem.append(row);
  return listItem;
}

function focusEvidence() {
  const heading = byId("evidence-title");
  heading.focus({preventScroll: true});
  const bounds = heading.getBoundingClientRect();
  if (window.matchMedia("(max-width: 790px)").matches || bounds.top < 0 || bounds.bottom > window.innerHeight) {
    byId("evidence").scrollIntoView({block: "start"});
  }
}

function renderQueue({openOrders}, visibleRows) {
  const open = filter === "open";
  const count = open ? openOrders.length : visibleRows.length;
  byId("open-count").textContent = openOrders.length;
  byId("queue-summary").textContent = count + (open ? " đơn" : " dòng");
  for (const option of byId("filters").querySelectorAll("[data-filter]")) {
    option.setAttribute("aria-pressed", String(option.dataset.filter === filter));
  }
  queue.replaceChildren();
  if (!count) {
    const empty = {
      all: "Bảng thu chưa có dòng nào.",
      review: "Không còn dòng cần kiểm tra.",
      confirmed: "Chưa có cặp nào được xác nhận.",
      open: "Không còn đơn mở.",
    };
    queue.append(element("p", "queue-empty", empty[filter]));
    return;
  }

  const heading = element("div", "queue-head");
  for (const label of [open ? "Đơn hàng" : "Lời nhắn", "Số tiền", "Trạng thái"]) {
    heading.append(element("span", "", label));
  }
  const list = element("ul", "queue-list");

  if (open) {
    for (const order of openOrders) {
      list.append(queueRow({
        id: order.order_id,
        note: order.note,
        amount: order.amount_vnd,
        date: order.created_at,
        status: "open",
      }));
    }
  } else {
    for (const row of visibleRows) {
      const transaction = row.transaction;
      list.append(queueRow({
        id: transaction.transaction_id,
        note: transaction.memo,
        amount: transaction.direction === "debit" ? -transaction.amount_vnd : transaction.amount_vnd,
        date: transaction.booked_at,
        status: row.status,
        reasonCode: row.match?.reason_code,
      }));
    }
  }
  queue.append(heading, list);
}

function proof({type, id, note, amount, date, direction}) {
  const panel = element("article", "proof");
  const heading = element("div", "proof-top");
  heading.append(element("span", "proof-type", type), element("strong", "proof-id", id));
  const memo = note ? element("q", "", note) : element("p", "proof-meta", "Không có ghi chú");
  const sign = direction === "credit" ? "+" : direction === "debit" ? "−" : "";
  const dateWithDirection = direction
    ? (direction === "credit" ? "Ghi có" : "Ghi nợ") + " · " + dateLabel(date)
    : dateLabel(date);
  panel.append(
    heading, memo, element("strong", "proof-amount", sign + money(amount)),
    element("span", "proof-meta", dateWithDirection),
  );
  return panel;
}

function orderProof(order) {
  return proof({
    type: "Đơn hàng",
    id: order.order_id,
    note: order.note,
    amount: order.amount_vnd,
    date: order.created_at,
  });
}

function scoreLabel(value) {
  return Math.round(value * 100) + "/100";
}

function candidateProof(order, candidate, row, index, context) {
  const panel = orderProof(order);
  const featured = row.status === "suggested" && index === 0;
  if (featured) panel.classList.add("candidate-featured");
  if (row.status === "confirmed") panel.classList.add("candidate-confirmed");
  const showRank = Number.isFinite(candidate?.score) && candidate.score > 0;
  if (showRank) {
    panel.append(element("span", "rank-info", "Điểm xếp hạng " + scoreLabel(candidate.score)));
  }
  const signals = (candidate?.signals ?? []).map((signal) => signalLabels[signal]).filter(Boolean);
  if (Number.isFinite(candidate?.lexical_score)) signals.push("So chữ " + scoreLabel(candidate.lexical_score));
  if (Number.isFinite(candidate?.semantic_score)) signals.push("Ngữ nghĩa E5 " + scoreLabel(candidate.semantic_score));
  if (signals.length) panel.append(element("span", "proof-signals", signals.join(" · ")));

  const matchable = ["suggested", "review"].includes(row.status);
  const sameAmountCredit = row.transaction.direction === "credit"
    && row.transaction.amount_vnd === order.amount_vnd;
  if (matchable && sameAmountCredit && !context.closedOrders.has(order.order_id)) {
    const style = featured ? "primary" : "secondary";
    panel.append(button("Ghép với " + order.order_id, "small candidate-select " + style,
      () => saveDecision(row, "confirm", order.order_id)));
  }
  return {panel, showRank};
}

function manualOrderPicker(context, row, candidates, selectOrder) {
  if (!["review", "suggested"].includes(row.status) || row.transaction.direction !== "credit") return null;
  const equalAmount = context.openOrders.filter((order) => order.amount_vnd === row.transaction.amount_vnd);
  const presentedIds = new Set(candidates.map((candidate) => candidate.order_id));
  const extraOrders = equalAmount.filter((order) => !presentedIds.has(order.order_id));
  if (!extraOrders.length) return null;

  const label = element("label", "manual-picker");
  const select = element("select");
  const initial = element("option", "", "Chọn đơn để đối chiếu");
  initial.value = "";
  select.append(initial);
  for (const order of extraOrders) {
    const option = element("option", "", order.order_id);
    option.value = order.order_id;
    select.append(option);
  }
  select.addEventListener("change", () => selectOrder(select.value));
  label.append(element("span", "", "Xem thêm đơn cùng số tiền"), select);
  return label;
}

function evidenceActions() {
  const actions = element("div", "evidence-actions");
  actions.append(button("Về danh sách", "quiet small", () => {
    queue.querySelector('[aria-current="true"]')?.focus();
  }));
  return actions;
}

function renderOpenOrder(order) {
  byId("evidence-subtitle").textContent = order?.order_id ?? "";
  if (!order) {
    evidence.replaceChildren(element("p", "detail-empty", "Không còn đơn mở."));
    return;
  }
  const body = element("div", "evidence-body");
  body.append(orderProof(order), evidenceActions());
  evidence.replaceChildren(body);
}

function renderEvidence(context, row) {
  evidence.replaceChildren();
  byId("evidence-subtitle").textContent = row?.transaction.transaction_id ?? "";

  if (!row) {
    evidence.append(element("p", "detail-empty", "Chứng từ của dòng được chọn sẽ hiển thị ở đây."));
    return;
  }

  const {transaction, match, decision, status} = row;
  const body = element("div", "evidence-body");
  const stateLine = element("div", "evidence-state");
  const reason = {
    confirmed: "Đã ghép với dữ liệu đã nhập.",
    deferred: "Khoản này được giữ lại để kiểm tra sau.",
  }[status] ?? reasons[match?.reason_code] ?? "Kiểm tra lời nhắn và ghi chú gốc trước khi ghép.";
  stateLine.append(statusBadge(status, match?.reason_code), element("p", "", reason));
  if (status === "review") {
    stateLine.append(element("p", "state-next",
      "Cần duyệt tay: đối chiếu lời nhắn với ghi chú đơn, rồi ghép đúng đơn hoặc chọn Để chờ."));
  }

  const compare = element("div", "comparison");
  const source = proof({
    type: transaction.direction === "debit" ? "Tiền ra" : "Khoản thu",
    id: transaction.transaction_id,
    note: transaction.memo,
    amount: transaction.amount_vnd,
    date: transaction.booked_at,
    direction: transaction.direction,
  });
  source.classList.add("proof-payment", transaction.direction === "debit" ? "debit" : "credit");

  const offered = match?.candidates ?? [];
  const candidates = decision?.action === "confirm"
    ? [offered.find((candidate) => candidate.order_id === decision.order_id) ?? {order_id: decision.order_id}]
    : offered.slice(0, 2);
  const possibleOrders = element("div", "candidates");
  const rankHelp = element("p", "rank-help",
    "Điểm thể hiện thứ tự xếp hạng. Mỗi cặp ghép cần bạn tự kiểm tra và xác nhận.");
  const showOrders = (manualId = "") => {
    const displayed = manualId ? [...candidates.slice(0, 1), {order_id: manualId}] : candidates;
    possibleOrders.replaceChildren();
    rankHelp.hidden = true;
    for (const [index, candidate] of displayed.entries()) {
      const order = context.orders.get(candidate.order_id);
      if (!order) continue;
      const display = candidateProof(order, candidate, row, index, context);
      if (display.showRank) rankHelp.hidden = false;
      possibleOrders.append(display.panel);
    }
    if (!possibleOrders.children.length) {
      possibleOrders.append(element("p", "empty-candidates", "Chưa có đơn để đối chiếu."));
    }
  };
  showOrders();
  compare.append(source);
  if (transaction.direction === "credit") compare.append(possibleOrders);
  body.append(stateLine);
  const picker = manualOrderPicker(context, row, candidates, (orderId) => {
    showOrders(orderId);
    if (orderId) announce("Đang hiển thị chứng từ đơn " + orderId + ".");
  });
  if (picker) body.append(picker);
  body.append(compare, rankHelp);

  const actions = evidenceActions();
  actions.prepend(decision
    ? button("Hoàn tác", "secondary small", () => saveDecision(row, "undo"))
    : button("Để chờ", "secondary small", () => saveDecision(row, "defer")));
  body.append(actions);
  evidence.append(body);
}

function renderWorkspace() {
  const active = Boolean(state.version);
  byId("welcome").hidden = active;
  byId("workspace").hidden = !active;
  byId("header-status").classList.toggle("active", active);
  byId("header-status-label").textContent = active ? "Ca đang mở" : "Chưa mở ca";
  if (!active) return;

  byId("workspace-title").textContent = state.sample ? "Ca mẫu · Ca trưa" : "Ca đối soát";
  const description = {
    standard: "Dữ liệu mô phỏng · Lời nhắn có manh mối",
    ambiguous: "Dữ liệu mô phỏng · Lời nhắn chung chung",
  };
  byId("workspace-caption").textContent = description[state.sample] ?? (
    state.orders.length + " đơn hàng · Dữ liệu từ hai tệp CSV"
  );
  byId("model-warning").hidden = state.model_available;
  byId("loaded-notice").hidden = datasetId(state.version) !== loadedDataset;
  const context = readWorkspace();
  const visibleRows = {
    all: context.rows,
    review: context.rows.filter(needsReview),
    confirmed: context.rows.filter((row) => row.status === "confirmed"),
    open: [],
  }[filter];

  if (filter === "open") {
    const order = context.openOrders.find((item) => item.order_id === selectedOrderId) ?? context.openOrders[0];
    selectedOrderId = order?.order_id ?? null;
    renderOpenOrder(order);
  } else {
    const selected = visibleRows.find((row) => row.transaction.transaction_id === selectedId) ?? visibleRows[0];
    if (selected) selectedId = selected.transaction.transaction_id;
    renderEvidence(context, selected);
  }
  renderStats(context);
  renderQueue(context, visibleRows);
}

function applyState(next, {reset = false, focus = false} = {}) {
  state = next?.version ? next : emptyState;
  if (reset) {
    selectedId = null;
    selectedOrderId = null;
    filter = "all";
  }
  renderWorkspace();
  if (focus && state.version) byId("workspace-title").focus();
}

async function reload() {
  const response = await request("/matches");
  applyState(await response.json());
}

async function showStateError(error) {
  if ([404, 409, 410].includes(error.status)) await reload().catch(() => {});
  showError(error.message);
}

function openDataDialog(mode) {
  const changesData = mode === "change";
  byId("data-title").textContent = changesData ? "Đổi dữ liệu" : "Nhập hai CSV";
  byId("data-caption").textContent = changesData
    ? "Mở lại ca mẫu với một lời nhắn khác hoặc nhập hai tệp CSV."
    : "Chọn bảng đơn hàng và bảng thu thuộc cùng một ca.";
  byId("scenario-choices").hidden = !changesData;
  byId("upload-title").hidden = !changesData;
  showUploadError();
  uploadForm.reset();
  showSelection();
  dataDialog.showModal();
}

function askConfirmation({title, description, action, danger = false}) {
  byId("confirm-title").textContent = title;
  byId("confirm-description").textContent = description;
  const confirm = byId("confirm-action");
  confirm.textContent = action;
  confirm.classList.toggle("danger", danger);
  confirmDialog.returnValue = "cancel";
  return new Promise((resolve) => {
    confirmDialog.addEventListener("close", () => {
      resolve(confirmDialog.returnValue === "confirm");
    }, {once: true});
    confirmDialog.showModal();
  });
}

async function allowReplacement() {
  return !state.version || await askConfirmation({
    title: "Thay dữ liệu ca hiện tại?",
    description: "Việc này sẽ thay hai bảng dữ liệu và xóa các quyết định đã lưu trong ca hiện tại.",
    action: "Thay dữ liệu",
  });
}

// Decisions only change the suffix of a version, so the prefix identifies one import.
function datasetId(version) {
  return version.split(".")[0];
}

function loadedSummary(next) {
  const counts = next.orders.length + " đơn hàng, " + next.transactions.length + " dòng bảng thu";
  return next.transactions.length
    ? "Đã nạp " + counts + ". Tiếp theo: chọn từng dòng, đối chiếu rồi ghép hoặc để chờ. Xong thì bấm “Xuất CSV”."
    : "Đã nạp " + counts + ". Để đối soát, bấm “Đổi dữ liệu” và nhập bảng thu có giao dịch.";
}

function loadNewState(response) {
  return response.json().then((next) => {
    dataDialog.close();
    uploadForm.reset();
    loadedDataset = datasetId(next.version);
    byId("loaded-message").textContent = loadedSummary(next);
    applyState(next, {reset: true, focus: true});
    announce("Đã mở ca đối soát.");
  });
}

async function loadSample(sample) {
  if (busy || !await allowReplacement()) return;
  // The data dialog has its own progress line. This one covers the welcome screen.
  const progress = byId("sample-progress");
  progress.hidden = dataDialog.open;
  if (!progress.hidden) announce("Đang mở ca mẫu…");
  await run(async () => {
    const response = await postJson("/sessions", {sample});
    await loadNewState(response);
  }, showImportError);
  progress.hidden = true;
}

async function showImportError(error, nextStep = "") {
  if (error.status === 409) await reload().catch(() => {});
  if (dataDialog.open) showUploadError(error.message, nextStep);
  else showError(error.message);
}

async function importFiles(event) {
  event.preventDefault();
  if (busy || !await allowReplacement()) return;
  showUploadError();
  const files = new FormData(uploadForm);
  byId("upload-selection").textContent = "";
  await run(async () => {
    const response = await request("/imports", {method: "POST", headers: versionHeader(), body: files});
    await loadNewState(response);
  }, (error) => showImportError(error, importNextSteps[error.status]));
}

async function saveDecision(row, action, orderId) {
  const decision = {
    transaction_id: row.transaction.transaction_id,
    action,
    version: state.version,
  };
  if (orderId) decision.order_id = orderId;
  if (action === "undo" && row.decision) {
    decision.expected_action = row.decision.action;
    decision.order_id = row.decision.order_id;
  }

  await run(async () => {
    const response = await postJson("/decisions", decision);
    const next = await response.json();
    const stillViewing = filter !== "open" && selectedId === decision.transaction_id;
    applyState(next);
    if (stillViewing) {
      if (byId("evidence-subtitle").textContent) focusEvidence();
      else byId("filters").querySelector('[aria-pressed="true"]').focus();
    }
    const result = {
      confirm: "Đã ghép khoản thu với đơn " + orderId + ".",
      defer: "Đã để chờ khoản thu.",
      undo: "Đã hoàn tác quyết định.",
    };
    announce(result[action]);
  }, showStateError);
}

async function exportCsv() {
  await run(async () => {
    const response = await request("/export", {headers: versionHeader()});
    const blob = await response.blob();
    const href = URL.createObjectURL(blob);
    const link = element("a");
    const filename = response.headers.get("Content-Disposition")?.match(/filename="?([\w.-]+\.csv)"?/i);
    link.href = href;
    link.download = filename?.[1] ?? "khop-ca.csv";
    document.body.append(link);
    link.click();
    link.remove();
    window.setTimeout(() => URL.revokeObjectURL(href), 1000);
    announce("Đã tải CSV bàn giao.");
  }, showStateError);
}

async function deleteData() {
  if (busy || !await askConfirmation({
    title: "Xóa ca đối soát?",
    description: "Hai bảng dữ liệu và các quyết định trong ca này sẽ bị xóa.",
    action: "Xóa ca",
    danger: true,
  })) return;

  await run(async () => {
    await request("/sessions", {method: "DELETE", headers: versionHeader()});
    applyState(emptyState, {reset: true});
    byId("welcome-title").tabIndex = -1;
    byId("welcome-title").focus();
    announce("Đã xóa ca đối soát.");
  }, showStateError);
}

byId("start-sample").addEventListener("click", () => loadSample("standard"));
byId("start-import").addEventListener("click", () => openDataDialog("import"));
byId("change-data").addEventListener("click", () => openDataDialog("change"));
byId("export").addEventListener("click", exportCsv);
byId("delete-data").addEventListener("click", deleteData);
byId("retry").addEventListener("click", () => run(reload, (error) => showError(error.message, true)));
byId("dismiss-error").addEventListener("click", () => showError());
// The link jumps to the guide, so a collapsed guide also has to be opened.
document.querySelector(".hero-guide-link").addEventListener("click", () => {
  byId("quick-guide").open = true;
});
uploadForm.addEventListener("submit", importFiles);
uploadForm.addEventListener("change", showSelection);
dataDialog.addEventListener("cancel", (event) => {
  if (busy) event.preventDefault();
});
for (const control of document.querySelectorAll("[data-close-dialog]")) {
  control.addEventListener("click", () => dataDialog.close());
}
for (const option of document.querySelectorAll("[data-sample]")) {
  option.addEventListener("click", () => loadSample(option.dataset.sample));
}
for (const option of byId("filters").querySelectorAll("[data-filter]")) {
  option.addEventListener("click", () => {
    filter = option.dataset.filter;
    renderWorkspace();
  });
}

run(reload, (error) => showError(error.message, true));
