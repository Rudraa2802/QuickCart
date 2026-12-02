const API_BASE = "http://localhost:8000";
const DEFAULT_USD_TO_INR = 84.0;

let allProducts = [];
let usdToInrRate = DEFAULT_USD_TO_INR;
let rateSource = "default";

const apiStatusEl = document.getElementById("api-status");
const rateBadgeEl = document.getElementById("rate-badge");
const productCountEl = document.getElementById("product-count");
const bannerEl = document.getElementById("status-banner");
const globalSpinnerEl = document.getElementById("global-spinner");
const productsGridEl = document.getElementById("products-grid");
const searchInput = document.getElementById("search-input");
const filterForm = document.getElementById("filter-form");
const resetFilterBtn = document.getElementById("reset-filter-btn");

// Modal elements
const createModalEl = document.getElementById("create-modal");
const openCreateModalBtn = document.getElementById("open-create-modal-btn");
const closeCreateModalBtn = document.getElementById("close-create-modal-btn");
const cancelCreateModalBtn = document.getElementById("cancel-create-modal-btn");
const createForm = document.getElementById("create-product-form");
const modalErrorEl = document.getElementById("modal-error");
const createSubmitBtn = document.getElementById("create-submit-btn");
const createSpinnerEl = document.getElementById("create-spinner");
const createSubmitLabelEl = document.getElementById("create-submit-label");

function showBanner(message, isError = false) {
  bannerEl.textContent = message;
  bannerEl.className = isError
    ? "rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm font-medium text-red-700"
    : "rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm font-medium text-emerald-700";
}

function clearBanner() {
  bannerEl.className = "hidden";
}

function setGlobalLoading(isLoading) {
  globalSpinnerEl.className = isLoading
    ? "inline-flex items-center gap-2 text-xs font-medium text-indigo-600"
    : "hidden";
}

function createInlineSpinner() {
  const svgNS = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(svgNS, "svg");
  svg.setAttribute("class", "h-4 w-4 animate-spin");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("fill", "none");

  const circle = document.createElementNS(svgNS, "circle");
  circle.setAttribute("class", "opacity-25");
  circle.setAttribute("cx", "12");
  circle.setAttribute("cy", "12");
  circle.setAttribute("r", "10");
  circle.setAttribute("stroke", "currentColor");
  circle.setAttribute("stroke-width", "4");

  const path = document.createElementNS(svgNS, "path");
  path.setAttribute("class", "opacity-75");
  path.setAttribute("fill", "currentColor");
  path.setAttribute("d", "M4 12a8 8 0 018-8v4a4 4 0 00-4 4H4z");

  svg.append(circle, path);
  return svg;
}

function openCreateModal() {
  modalErrorEl.classList.add("hidden");
  modalErrorEl.textContent = "";
  createModalEl.classList.remove("hidden");
  createModalEl.classList.add("flex");
  document.getElementById("new-title").focus();
}

function closeCreateModal() {
  createModalEl.classList.add("hidden");
  createModalEl.classList.remove("flex");
}

function extractApiError(data, fallbackStatus) {
  if (typeof data?.detail === "string") return data.detail;
  if (Array.isArray(data?.detail) && data.detail.length > 0) {
    const first = data.detail[0];
    const field = Array.isArray(first.loc) ? first.loc[first.loc.length - 1] : "input";
    return `${field}: ${first.msg}`;
  }
  return `HTTP ${fallbackStatus}`;
}

function formatUsd(amount) {
  return `$${Number(amount).toLocaleString("en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

function formatInr(usdAmount) {
  const inr = Number(usdAmount) * usdToInrRate;
  return `₹${inr.toLocaleString("en-IN", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

async function checkHealth() {
  try {
    const res = await fetch(`${API_BASE}/health`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    apiStatusEl.textContent = "API Connected";
    apiStatusEl.className =
      "inline-flex items-center rounded-full bg-emerald-100 px-3 py-1 text-xs font-medium text-emerald-800";
  } catch (_err) {
    apiStatusEl.textContent = "API Disconnected";
    apiStatusEl.className =
      "inline-flex items-center rounded-full bg-red-100 px-3 py-1 text-xs font-medium text-red-800";
    showBanner(
      `Could not reach ${API_BASE}. Start FastAPI with "uvicorn src.main:app --reload" and ensure CORS allows ${window.location.origin}.`,
      true
    );
  }
}

async function fetchExchangeRate() {
  try {
    const res = await fetch("https://api.frankfurter.app/latest?from=USD&to=INR");
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    if (data?.rates?.INR) {
      usdToInrRate = Number(data.rates.INR);
      rateSource = "live";
    }
  } catch (_err) {
    usdToInrRate = DEFAULT_USD_TO_INR;
    rateSource = "default";
  }
  rateBadgeEl.textContent = `1 USD = ₹${usdToInrRate.toFixed(2)} (${rateSource})`;
}

function createProductCard(product) {
  const card = document.createElement("article");
  card.className =
    "flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-5 shadow-sm transition hover:shadow-md";

  const top = document.createElement("div");

  const headerRow = document.createElement("div");
  headerRow.className = "flex items-center justify-between gap-2";

  const categoryBadge = document.createElement("span");
  categoryBadge.className =
    "inline-block rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs font-medium text-indigo-700";
  categoryBadge.textContent = product.category;

  const stockBadge = document.createElement("span");
  stockBadge.className =
    product.stock > 0
      ? "inline-block rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-700"
      : "inline-block rounded-full bg-red-50 px-2.5 py-0.5 text-xs font-medium text-red-700";
  stockBadge.textContent =
    product.stock > 0 ? `Stock: ${product.stock}` : "Out of stock";

  headerRow.append(categoryBadge, stockBadge);

  const title = document.createElement("h3");
  title.className = "mt-3 text-base font-semibold text-slate-900";
  title.textContent = product.title;

  const priceBlock = document.createElement("div");
  priceBlock.className = "mt-3 space-y-0.5";

  const inrPrice = document.createElement("p");
  inrPrice.className = "text-xl font-bold text-slate-900";
  inrPrice.textContent = formatInr(product.price);

  const usdPrice = document.createElement("p");
  usdPrice.className = "text-xs font-medium text-slate-500";
  usdPrice.textContent = `${formatUsd(product.price)} USD`;

  priceBlock.append(inrPrice, usdPrice);
  top.append(headerRow, title, priceBlock);

  const buyBtn = document.createElement("button");
  buyBtn.type = "button";
  buyBtn.textContent = "Buy Now";
  buyBtn.className =
    product.stock > 0
      ? "mt-4 inline-flex w-full items-center justify-center gap-2 rounded-lg bg-slate-900 px-3 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-60"
      : "mt-4 inline-flex w-full items-center justify-center gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm font-medium text-red-700 hover:bg-red-100 disabled:opacity-60";
  buyBtn.addEventListener("click", () => placeOrder(product, buyBtn));

  card.append(top, buyBtn);
  return card;
}

function renderProducts() {
  const query = searchInput.value.trim().toLowerCase();
  const filtered = query
    ? allProducts.filter(
        (item) =>
          item.title.toLowerCase().includes(query) ||
          item.category.toLowerCase().includes(query)
      )
    : allProducts;

  productCountEl.textContent = `Showing ${filtered.length} of ${allProducts.length} products`;
  productsGridEl.replaceChildren();

  if (filtered.length === 0) {
    const emptyWrap = document.createElement("div");
    emptyWrap.className =
      "col-span-full rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-500";

    const msg = document.createElement("p");
    msg.textContent =
      allProducts.length === 0
        ? "No products in database yet. Click \"+ Create Product\" or load sample products."
        : `No products match "${searchInput.value.trim()}".`;
    emptyWrap.appendChild(msg);

    if (allProducts.length === 0) {
      const seedBtn = document.createElement("button");
      seedBtn.type = "button";
      seedBtn.textContent = "Load Sample Products";
      seedBtn.className =
        "mt-3 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-medium text-white hover:bg-indigo-700";
      seedBtn.addEventListener("click", seedSampleProducts);
      emptyWrap.appendChild(seedBtn);
    }

    productsGridEl.appendChild(emptyWrap);
    return;
  }

  for (const product of filtered) {
    productsGridEl.appendChild(createProductCard(product));
  }
}

async function fetchProducts() {
  const params = new URLSearchParams();
  const minPrice = document.getElementById("filter-min-price").value.trim();
  const category = document.getElementById("filter-category").value.trim();
  if (minPrice !== "") params.set("min_price", minPrice);
  if (category !== "") params.set("category", category);

  const query = params.toString();
  const url = query ? `${API_BASE}/products?${query}` : `${API_BASE}/products`;

  setGlobalLoading(true);
  try {
    const res = await fetch(url);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    allProducts = await res.json();
    renderProducts();
  } catch (err) {
    showBanner(`Failed to fetch products: ${err.message}`, true);
  } finally {
    setGlobalLoading(false);
  }
}

async function seedSampleProducts() {
  clearBanner();
  const samples = [
    { title: "Mechanical Keyboard", price: 79.99, stock: 12, category: "Electronics" },
    { title: "Wireless Mouse", price: 34.5, stock: 25, category: "Electronics" },
    { title: "USB-C Hub", price: 45.0, stock: 8, category: "Accessories" },
    { title: "Laptop Stand", price: 29.0, stock: 0, category: "Accessories" },
  ];
  setGlobalLoading(true);
  try {
    for (const item of samples) {
      const res = await fetch(`${API_BASE}/products`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(item),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
    }
    showBanner("Loaded 4 sample QuickCart products (including 1 out-of-stock item to test Buy Now).");
    await fetchProducts();
  } catch (err) {
    showBanner(`Could not load sample products: ${err.message}`, true);
  } finally {
    setGlobalLoading(false);
  }
}

async function placeOrder(product, buttonEl) {
  clearBanner();
  buttonEl.disabled = true;
  buttonEl.replaceChildren(createInlineSpinner(), document.createTextNode("Processing..."));

  try {
    const res = await fetch(`${API_BASE}/orders`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ product_id: product.id, quantity: 1 }),
    });
    const data = await res.json();
    if (!res.ok) {
      throw new Error(extractApiError(data, res.status));
    }

    // Update stock locally and re-render cards immediately.
    product.stock = data.remaining_stock;
    renderProducts();
    showBanner(
      `Purchased "${product.title}" (Order #${data.id})! Remaining stock: ${data.remaining_stock}.`,
      false
    );
  } catch (err) {
    showBanner(`Out of stock / order failed for "${product.title}": ${err.message}`, true);
    buttonEl.disabled = false;
    buttonEl.textContent = "Buy Now";
  }
}

openCreateModalBtn.addEventListener("click", openCreateModal);
closeCreateModalBtn.addEventListener("click", closeCreateModal);
cancelCreateModalBtn.addEventListener("click", closeCreateModal);

createModalEl.addEventListener("click", (event) => {
  if (event.target === createModalEl) {
    closeCreateModal();
  }
});

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && !createModalEl.classList.contains("hidden")) {
    closeCreateModal();
  }
});

createForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearBanner();
  modalErrorEl.classList.add("hidden");
  modalErrorEl.textContent = "";

  const payload = {
    title: document.getElementById("new-title").value,
    price: Number(document.getElementById("new-price").value),
    stock: Number(document.getElementById("new-stock").value),
    category: document.getElementById("new-category").value,
  };

  createSubmitBtn.disabled = true;
  createSpinnerEl.classList.remove("hidden");
  createSubmitLabelEl.textContent = "Saving...";

  try {
    const res = await fetch(`${API_BASE}/products`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) {
      throw new Error(extractApiError(data, res.status));
    }

    allProducts.push(data);
    renderProducts();
    createForm.reset();
    document.getElementById("new-category").value = "Electronics";
    closeCreateModal();
    showBanner(`Created "${data.title}" (${formatUsd(data.price)} / ${formatInr(data.price)}).`, false);
  } catch (err) {
    modalErrorEl.textContent = `Could not create product: ${err.message}`;
    modalErrorEl.classList.remove("hidden");
  } finally {
    createSubmitBtn.disabled = false;
    createSpinnerEl.classList.add("hidden");
    createSubmitLabelEl.textContent = "Create Product";
  }
});

searchInput.addEventListener("input", renderProducts);

filterForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearBanner();
  await fetchProducts();
});

resetFilterBtn.addEventListener("click", async () => {
  document.getElementById("filter-min-price").value = "";
  document.getElementById("filter-category").value = "";
  searchInput.value = "";
  clearBanner();
  await fetchProducts();
});

async function init() {
  await Promise.all([checkHealth(), fetchExchangeRate()]);
  await fetchProducts();
}

init();
