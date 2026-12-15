// ЛР № 1. MongoDB, навчальний інтернет-магазин.
if (db.getCollectionNames().some((name) => ["items", "orders", "reviews"].includes(name))) {
  throw new Error("У цій базі вже є колекції лабораторної. Для нового запуску виберіть іншу базу.");
}

// Фіксовані ObjectId спрощують повторення запитів вручну.
const itemId = (number) => ObjectId(String(number).padStart(24, "0"));
const itemIds = (numbers) => numbers.map(itemId);

function formatCompact(value, width = 90, indent = "", prefix = "", suffix = "") {
  const compact = indent + prefix + JSON.stringify(value) + suffix;

  if (compact.length <= width || value === null || typeof value !== "object") {
    return [compact];
  }

  const isArray = Array.isArray(value);
  const entries = Object.entries(value);
  const inner = indent + "  ";
  const lines = [indent + prefix + (isArray ? "[" : "{")];
  let line = "";

  entries.forEach(([key, item], index) => {
    const label = isArray ? "" : JSON.stringify(key) + ": ";
    const comma = index < entries.length - 1 ? "," : "";
    const part = label + JSON.stringify(item) + comma;

    if (line && (inner + line + " " + part).length > width) {
      lines.push(inner + line);
      line = "";
    }

    if ((inner + part).length > width) {
      lines.push(...formatCompact(item, width, inner, label, comma));
    } else {
      line += (line ? " " : "") + part;
    }
  });

  if (line) lines.push(inner + line);
  lines.push(indent + (isArray ? "]" : "}") + suffix);
  return lines;
}

function show(step, result) {
  const value = JSON.parse(EJSON.stringify(result));
  print("\n" + step + "\n" + formatCompact(value).join("\n"));
}

function changed(result) {
  return { matched: result.matchedCount, modified: result.modifiedCount };
}

show("VERSION", { server: db.version(), database: db.getName() });

// ITEMS-01. Різні набори властивостей у документах товарів.
const items = [
  { _id: itemId(1), category: "Phone", model: "Galaxy A55", producer: "Samsung",
    price: 16500, storageGb: 128, simCount: 2 },
  { _id: itemId(2), category: "Phone", model: "Redmi Note 13", producer: "Xiaomi",
    price: 8900, storageGb: 128, simCount: 2 },
  { _id: itemId(3), category: "Phone", model: "iPhone 13", producer: "Apple",
    price: 22000, storageGb: 128, faceId: true },
  { _id: itemId(4), category: "TV", model: "UE43CU7100", producer: "Samsung",
    price: 14900, diagonalInches: 43, resolution: "4K" },
  { _id: itemId(5), category: "TV", model: "50P635", producer: "TCL",
    price: 13500, diagonalInches: 50, resolution: "4K" },
  { _id: itemId(6), category: "Smart Watch", model: "Watch SE", producer: "Apple",
    price: 10300, gps: true, caseMm: 40 },
  { _id: itemId(7), category: "Smart Watch", model: "Band 8", producer: "Xiaomi",
    price: 1900, waterResistance: "5 ATM" },
];
const insertedItems = db.items.insertMany(items);
show("ITEMS-01", insertedItems);

// ITEMS-02. Усі товари в Extended JSON, з типом ObjectId.
show("ITEMS-02", db.items.find().sort({ _id: 1 }).toArray());

// ITEMS-03. Кількість телефонів.
show("ITEMS-03", db.items.countDocuments({ category: "Phone" }));

// ITEMS-04. Кількість різних категорій.
const categories = db.items.distinct("category").sort();
show("ITEMS-04", { count: categories.length, categories });

// ITEMS-05. Виробники без повторів.
show("ITEMS-05", db.items.distinct("producer").sort());

// ITEMS-06A. Категорія і ціна в межах 8 000–18 000 грн включно.
const summary = { _id: 0, model: 1, producer: 1, price: 1 };
show("ITEMS-06A", db.items.find({
  $and: [{ category: "Phone" }, { price: { $gte: 8000, $lte: 18000 } }],
}, summary).sort({ _id: 1 }).toArray());

// ITEMS-06B. Одна з двох моделей.
show("ITEMS-06B", db.items.find({
  $or: [{ model: "iPhone 13" }, { model: "Watch SE" }],
}, summary).sort({ _id: 1 }).toArray());

// ITEMS-06C. Виробники з переліку.
show("ITEMS-06C", db.items.find({
  producer: { $in: ["Samsung", "TCL"] },
}, summary).sort({ _id: 1 }).toArray());

// ITEMS-07. Нова ціна Redmi й гарантія для всіх телефонів.
const priceEdit = db.items.updateOne({ model: "Redmi Note 13" }, { $set: { price: 8500 } });
const warrantyEdit = db.items.updateMany({ category: "Phone" }, { $set: { warrantyMonths: 12 } });
show("ITEMS-07", {
  price: changed(priceEdit), warranty: changed(warrantyEdit),
  phones: db.items.find({ category: "Phone" }, {
    _id: 0, model: 1, price: 1, warrantyMonths: 1,
  }).sort({ _id: 1 }).toArray(),
});

// ITEMS-08. Пошук за наявністю поля, доданого на попередньому кроці.
const withWarranty = { warrantyMonths: { $exists: true } };
show("ITEMS-08", db.items.find(withWarranty, summary).sort({ _id: 1 }).toArray());

// ITEMS-09. Підвищення ціни знайдених товарів на 500 грн.
const increase = db.items.updateMany(withWarranty, { $inc: { price: 500 } });
show("ITEMS-09", {
  update: changed(increase),
  items: db.items.find(withWarranty, summary).sort({ _id: 1 }).toArray(),
});

// ORDERS-01. Замовлення з посиланнями на товари та вкладеними покупцями.
const olena = { name: "Олена", surname: "Мельник", address: "Київ, вул. Навчальна, 10" };
const artem = { name: "Артем", surname: "Шевченко", address: "Львів, вул. Макетна, 12" };
const iryna = { name: "Ірина", surname: "Бондар", address: "Дніпро, вул. Прикладна, 7" };
const catalog = db.items.find({}, { price: 1 }).toArray();
const prices = new Map(catalog.map((item) => [item._id.toHexString(), item.price]));
const itemPrice = (id) => prices.get(id.toHexString());

const orders = [
  { order_number: 1001, date: ISODate("2026-10-01"), customer: olena,
    payment: { card_number: "0000000000000001" }, items_id: itemIds([1, 7]) },
  { order_number: 1002, date: ISODate("2026-10-04"), customer: olena,
    payment: { card_number: "0000000000000001" }, items_id: itemIds([4, 6]) },
  { order_number: 1003, date: ISODate("2026-10-08"), customer: artem,
    payment: { card_number: "0000000000000002" }, items_id: itemIds([1, 2]) },
  { order_number: 1004, date: ISODate("2026-10-12"), customer: iryna,
    payment: { card_number: "0000000000000003" }, items_id: itemIds([5, 7]) },
];
for (const order of orders) {
  order.total_sum = order.items_id.reduce((sum, id) => sum + itemPrice(id), 0);
}
db.orders.createIndex({ order_number: 1 }, { unique: true });
const insertedOrders = db.orders.insertMany(orders);
show("ORDERS-01", { acknowledged: insertedOrders.acknowledged, count: orders.length });

// ORDERS-02. Усі замовлення без технічного ідентифікатора документа.
show("ORDERS-02", db.orders.find({}, { _id: 0 }).sort({ order_number: 1 }).toArray());

// ORDERS-03. Початкова вартість перевищує 20 000 грн.
const orderSummary = { _id: 0, order_number: 1, total_sum: 1 };
show("ORDERS-03", db.orders.find({
  total_sum: { $gt: 20000 },
}, orderSummary).sort({ order_number: 1 }).toArray());

// ORDERS-04. Замовлення Олени Мельник.
const olenaFilter = { "customer.name": olena.name, "customer.surname": olena.surname };
show("ORDERS-04", db.orders.find(olenaFilter, orderSummary).sort({ order_number: 1 }).toArray());

// ORDERS-05. Замовлення з Galaxy A55 за ObjectId.
const galaxy = itemId(1);
show("ORDERS-05", db.orders.find({ items_id: galaxy }, orderSummary).sort({ order_number: 1 }).toArray());

// ORDERS-06. Додаємо Watch SE до замовлень із Galaxy A55, якщо його там ще немає.
const watch = itemId(6);
const addWatch = db.orders.updateMany(
  { $and: [{ items_id: galaxy }, { items_id: { $ne: watch } }] },
  { $addToSet: { items_id: watch }, $inc: { total_sum: itemPrice(watch) } },
);
show("ORDERS-06", {
  update: changed(addWatch),
  orders: db.orders.find({ items_id: galaxy }, orderSummary).sort({ order_number: 1 }).toArray(),
});

// ORDERS-07. Розмір масиву посилань у замовленні 1001.
show("ORDERS-07", db.orders.aggregate([
  { $match: { order_number: 1001 } },
  { $project: { _id: 0, order_number: 1, item_count: { $size: "$items_id" } } },
]).toArray());

// ORDERS-08. Лише покупець і навчальний номер картки для сум понад 25 000 грн.
show("ORDERS-08", db.orders.find({ total_sum: { $gt: 25000 } }, {
  _id: 0, customer: 1, "payment.card_number": 1,
}).sort({ order_number: 1 }).toArray());

// ORDERS-09. Вилучаємо Band 8 за дати з 1 по 9 жовтня включно.
const band = itemId(7);
const removeBand = db.orders.updateMany(
  { date: { $gte: ISODate("2026-10-01"), $lt: ISODate("2026-10-10") }, items_id: band },
  { $pull: { items_id: band }, $inc: { total_sum: -itemPrice(band) } },
);
show("ORDERS-09", {
  update: changed(removeBand),
  orders: db.orders.find({ order_number: { $in: [1001, 1004] } }, {
    ...orderSummary, items_id: 1,
  }).sort({ order_number: 1 }).toArray(),
});

// ORDERS-10. Перейменування поля прізвища в усіх документах і зміна прізвища Олени.
const renamed = db.orders.updateMany({}, { $rename: { "customer.surname": "customer.last_name" } });
const surnameEdit = db.orders.updateMany(
  { "customer.name": olena.name, "customer.last_name": olena.surname },
  { $set: { "customer.last_name": "Коваль" } },
);
show("ORDERS-10", {
  field: changed(renamed), surname: changed(surnameEdit),
  customers: db.orders.find({}, { _id: 0, order_number: 1, customer: 1 }).sort({ order_number: 1 }).toArray(),
});

// ORDERS-11. Для замовлень Олени показуємо покупця, моделі та ціни.
show("ORDERS-11", db.orders.aggregate([
  { $match: { "customer.name": olena.name, "customer.last_name": "Коваль" } },
  { $sort: { order_number: 1 } },
  { $lookup: {
    from: "items", localField: "items_id", foreignField: "_id",
    pipeline: [{ $sort: { _id: 1 } }, { $project: { _id: 0, model: 1, price: 1 } }],
    as: "items",
  } },
  { $project: { _id: 0, customer: 1, items: 1 } },
]).toArray());

// REVIEWS-01. Обмежена колекція. Шостий і сьомий відгуки витісняють перші два.
db.createCollection("reviews", { capped: true, size: 4096, max: 5 });
const reviews = [
  [1, 5, "Замовлення зібрали швидко"], [2, 4, "Оплата пройшла без проблем"],
  [3, 5, "Товар добре запакували"], [4, 4, "Зручний пошук товарів"],
  [5, 5, "Доставили вчасно"], [6, 4, "Підтвердили замовлення телефоном"],
  [7, 5, "Опис відповідає товару"],
].map(([number, rating, text]) => ({ _id: number, rating, text }));
const snapshot = () => db.reviews.find().sort({ $natural: 1 }).toArray();
db.reviews.insertMany(reviews.slice(0, 5));
const before = snapshot();
db.reviews.insertOne(reviews[5]);
const afterSix = snapshot();
db.reviews.insertOne(reviews[6]);
const afterSeven = snapshot();
show("REVIEWS-01", {
  capped: db.reviews.isCapped(), before, afterSix, afterSeven,
  count: db.reviews.countDocuments(),
});
