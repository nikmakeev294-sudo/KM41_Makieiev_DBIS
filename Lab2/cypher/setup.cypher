// Ідентифікатор у межах кожного типу вузлів має бути унікальним.
CREATE CONSTRAINT item_id IF NOT EXISTS FOR (i:Item) REQUIRE i.id IS UNIQUE;
CREATE CONSTRAINT customer_id IF NOT EXISTS FOR (c:Customer) REQUIRE c.id IS UNIQUE;
CREATE CONSTRAINT order_id IF NOT EXISTS FOR (o:Order) REQUIRE o.id IS UNIQUE;

UNWIND [
  {id: 'I01', name: 'Клавіатура', price: 1200},
  {id: 'I02', name: 'Миша', price: 650},
  {id: 'I03', name: 'Навушники', price: 1850},
  {id: 'I04', name: 'Монітор', price: 6400},
  {id: 'I05', name: 'Килимок для миші', price: 300},
  {id: 'I06', name: 'Вебкамера', price: 2200},
  {id: 'I07', name: 'USB-хаб', price: 800}
] AS row
MERGE (i:Item {id: row.id})
SET i.name = row.name, i.price = row.price;

UNWIND [
  {id: 'C01', name: 'Олена'},
  {id: 'C02', name: 'Артем'},
  {id: 'C03', name: 'Ірина'},
  {id: 'C04', name: 'Назар'}
] AS row
MERGE (c:Customer {id: row.id})
SET c.name = row.name;

UNWIND [
  {id: 'O01', customer: 'C01', date: '2026-10-03'},
  {id: 'O02', customer: 'C01', date: '2026-10-09'},
  {id: 'O03', customer: 'C02', date: '2026-10-10'},
  {id: 'O04', customer: 'C02', date: '2026-10-14'},
  {id: 'O05', customer: 'C03', date: '2026-10-17'},
  {id: 'O06', customer: 'C03', date: '2026-10-19'}
] AS row
MATCH (c:Customer {id: row.customer})
MERGE (o:Order {id: row.id})
SET o.date = date(row.date)
MERGE (c)-[:BOUGHT]->(o);

UNWIND [
  {order: 'O01', item: 'I01', qty: 1}, {order: 'O01', item: 'I02', qty: 2},
  {order: 'O01', item: 'I05', qty: 1}, {order: 'O02', item: 'I02', qty: 1},
  {order: 'O02', item: 'I03', qty: 1}, {order: 'O03', item: 'I01', qty: 1},
  {order: 'O03', item: 'I04', qty: 1}, {order: 'O04', item: 'I02', qty: 1},
  {order: 'O04', item: 'I06', qty: 1}, {order: 'O05', item: 'I03', qty: 2},
  {order: 'O05', item: 'I05', qty: 1}, {order: 'O06', item: 'I01', qty: 1},
  {order: 'O06', item: 'I02', qty: 1}
] AS row
MATCH (o:Order {id: row.order}), (i:Item {id: row.item})
MERGE (o)-[line:CONTAINS]->(i)
SET line.quantity = row.qty;

UNWIND [
  {customer: 'C01', items: ['I01', 'I02', 'I04', 'I06', 'I07']},
  {customer: 'C02', items: ['I01', 'I03', 'I04', 'I05']},
  {customer: 'C03', items: ['I01', 'I02', 'I03', 'I06']},
  {customer: 'C04', items: ['I04', 'I07']}
] AS row
MATCH (c:Customer {id: row.customer})
UNWIND row.items AS item_id
MATCH (i:Item {id: item_id})
MERGE (c)-[:VIEWED]->(i);
