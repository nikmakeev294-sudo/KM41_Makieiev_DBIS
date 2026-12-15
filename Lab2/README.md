# Лабораторна робота № 2. Базові функції Neo4j

У роботі змодельовано інтернет-магазин. Покупець оформлює замовлення й переглядає товари. До одного замовлення може входити кілька товарів. Властивість `quantity` у зв’язку `CONTAINS` показує кількість одиниць.

## Що є в папці

| Файл | Призначення |
| --- | --- |
| `compose.yaml` | Запуск Neo4j Community 5.26.0 |
| `cypher/setup.cypher` | Обмеження унікальності, навчальні вузли та зв’язки |
| `cypher/queries.cypher` | 11 запитів у порядку завдання |
| `Lab2_Neo4j.pdf` | Повний протокол із запитами та результатами |

## Запуск у Windows PowerShell

Відкрий PowerShell у папці `Lab2`. Для команд нижче потрібен запущений Docker Desktop.

```powershell
docker compose up -d --wait
docker compose exec -T neo4j cypher-shell -u neo4j -p shoplab2 -d neo4j -f /scripts/setup.cypher
docker compose exec -T neo4j cypher-shell -u neo4j -p shoplab2 -d neo4j --format plain -P "{order_id: 'O01', customer_id: 'C01', item_id: 'I01'}" -f /scripts/queries.cypher
```

Скрипт налаштування використовує `MERGE`, тому повторний послідовний запуск з тими самими даними не створює дублікати. Для іншого прикладу заміни ідентифікатори в параметрах. `O01` — перше замовлення Олени, `C01` — Олена, `I01` — клавіатура. Ціни задано в гривнях, дати зберігаються як `DATE`.

У запиті № 5 `units` — кількість придбаних одиниць, а `different_items` — кількість різних товарів. У запиті № 7 `order_count` рахує замовлення з товаром, а `units` — загальну кількість його одиниць. Результат сортується за кількістю замовлень.

## Перегляд графа

Відкрий [Neo4j Browser](http://localhost:7474), увійди як `neo4j` з паролем `shoplab2` і виконай цей запит.

```cypher
MATCH (c:Customer {id: 'C01'})-[b:BOUGHT]->(o:Order)-[line:CONTAINS]->(i:Item)
RETURN c, b, o, line, i;
```

Перегляди Олени можна показати окремим запитом.

```cypher
MATCH (c:Customer {id: 'C01'})-[v:VIEWED]->(i:Item)
RETURN c, v, i;
```
