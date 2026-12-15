// 1. Товари у вибраному замовленні
MATCH (o:Order {id: $order_id})-[line:CONTAINS]->(i:Item)
RETURN i.id AS item_id, i.name AS item, line.quantity AS quantity, i.price AS price
ORDER BY item_id;

// 2. Вартість вибраного замовлення у гривнях
MATCH (o:Order {id: $order_id})
OPTIONAL MATCH (o)-[line:CONTAINS]->(i:Item)
RETURN o.id AS order_id, sum(coalesce(i.price * line.quantity, 0)) AS total_uah;

// 3. Замовлення вибраного покупця
MATCH (:Customer {id: $customer_id})-[:BOUGHT]->(o:Order)
RETURN o.id AS order_id, o.date AS order_date
ORDER BY order_date, order_id;

// 4. Різні товари, які придбав вибраний покупець
MATCH (:Customer {id: $customer_id})-[:BOUGHT]->(:Order)-[:CONTAINS]->(i:Item)
RETURN DISTINCT i.id AS item_id, i.name AS item
ORDER BY item_id;

// 5. Кількість придбаних одиниць і кількість різних товарів
MATCH (c:Customer {id: $customer_id})
CALL (c) {
  MATCH (c)-[:BOUGHT]->(:Order)-[line:CONTAINS]->(i:Item)
  RETURN sum(line.quantity) AS units, count(DISTINCT i) AS different_items
}
RETURN c.id AS customer_id, units, different_items;

// 6. Загальна сума покупок вибраного клієнта у гривнях
MATCH (c:Customer {id: $customer_id})
OPTIONAL MATCH (c)-[:BOUGHT]->(:Order)-[line:CONTAINS]->(i:Item)
RETURN c.id AS customer_id, sum(coalesce(i.price * line.quantity, 0)) AS total_uah;

// 7. Як часто купували кожен товар
MATCH (i:Item)
CALL (i) {
  MATCH (o:Order)-[line:CONTAINS]->(i)
  RETURN count(DISTINCT o) AS order_count, sum(line.quantity) AS units
}
RETURN i.id AS item_id, i.name AS item, order_count, units
ORDER BY order_count DESC, item_id;

// 8. Товари, які переглянув вибраний покупець
MATCH (:Customer {id: $customer_id})-[:VIEWED]->(i:Item)
RETURN DISTINCT i.id AS item_id, i.name AS item
ORDER BY item_id;

// 9. Товари, придбані разом з вибраним товаром
MATCH (selected:Item {id: $item_id})<-[:CONTAINS]-(o:Order)-[:CONTAINS]->(i:Item)
WHERE i <> selected
RETURN i.id AS item_id, i.name AS item, count(DISTINCT o) AS shared_orders
ORDER BY shared_orders DESC, item_id;

// 10. Покупці вибраного товару
MATCH (c:Customer)-[:BOUGHT]->(:Order)-[:CONTAINS]->(:Item {id: $item_id})
RETURN DISTINCT c.id AS customer_id, c.name AS customer
ORDER BY customer_id;

// 11. Товари, які покупець переглянув і жодного разу не придбав
MATCH (c:Customer {id: $customer_id})-[:VIEWED]->(i:Item)
WHERE NOT EXISTS {
  MATCH (c)-[:BOUGHT]->(:Order)-[:CONTAINS]->(i)
}
RETURN DISTINCT i.id AS item_id, i.name AS item
ORDER BY item_id;
