# Лабораторна робота № 4. Міграція бази даних

Варіант 11, категорія 3 «Опади». Програма імпортує погодні спостереження з CSV, виносить опади в окрему таблицю й копіює дані з PostgreSQL у MySQL. Для пошуку достатньо вказати країну та дату. За потреби можна уточнити населений пункт.

| Файл або папка | Призначення |
| --- | --- |
| `main.py` | Команди для міграцій, імпорту, пошуку та копіювання |
| `weather/` | ORM-моделі, запити до бази та логіка роботи з даними |
| `migrations/versions/` | Три ревізії Alembic `0001`, `0002` і `0003` |
| `data/sample.csv` | Шість навчальних рядків для короткого запуску |
| `Lab4_Migration.pdf` | Звіт до лабораторної роботи № 4 |

## Підготовка

Потрібні Python 3.12 і Docker із командою `docker compose`. Команди виконуються з папки `Lab4`. Для Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
docker compose up -d --wait
```

Compose запускає PostgreSQL на `127.0.0.1:5434` і MySQL на `127.0.0.1:3307`. В обох створюється база `weather_lab`. Для власного сервера можна передати `--url` перед командою, а під час копіювання передати `--target-url` після `copy-to-mysql`.

## Імпорт і рефакторинг PostgreSQL

Для короткої демонстрації достатньо шести рядків із `sample.csv`. Для відтворення таблиць із PDF спочатку завантаж повний CSV за інструкцією нижче та вибери його в команді імпорту. Обидва сценарії починаються з порожньої бази.

```powershell
.\.venv\Scripts\python.exe main.py upgrade 0001
.\.venv\Scripts\python.exe main.py import data/sample.csv
.\.venv\Scripts\python.exe main.py status
.\.venv\Scripts\python.exe main.py upgrade 0002
.\.venv\Scripts\python.exe main.py status
.\.venv\Scripts\python.exe main.py show Ukraine 2024-05-16 --location Kyiv
.\.venv\Scripts\python.exe main.py upgrade head
.\.venv\Scripts\python.exe main.py status
.\.venv\Scripts\python.exe main.py show Ukraine 2024-05-16 --location Kyiv
```

1. Ревізія `0001` створює початкову таблицю `weather` з обома полями опадів.
2. Ревізія `0002` створює `weather_precipitation`, копіює `precip_mm` і `precip_in` та обчислює `should_go_out`. На цьому етапі доступні `status` та `show`. Нові дані можна імпортувати після завершення міграції.
3. Ревізія `0003` перевіряє обидва значення опадів і правильність `should_go_out`. Якщо перевірка не пройде, старі колонки залишаться в таблиці.

Для зразка після міграції буде шість спостережень, шість рядків про опади та чотири відповіді «так». Контрольна сума вибраних полів у виводі `status` однакова на всіх трьох етапах.

При `precip_mm ≤ 0,5` результат «так», при більших опадах — «ні». Це навчальне правило, у якому враховано лише опади. `show` показує всі імпортовані погодні поля за місцевою датою спостереження в CSV. Країна й населений пункт порівнюються без урахування регістру.

## Копіювання в MySQL

```powershell
.\.venv\Scripts\python.exe main.py --db mysql upgrade head
.\.venv\Scripts\python.exe main.py copy-to-mysql
.\.venv\Scripts\python.exe main.py --db mysql status
.\.venv\Scripts\python.exe main.py --db mysql show Ukraine 2024-05-16 --location Kyiv
```

Команда `upgrade head` також створює фінальну схему з нуля. Команда копіювання очікує порожні таблиці MySQL. Вона переносить дані та їхні ідентифікатори в транзакції, перевіряє кількість спостережень і SHA-256 усіх перенесених погодних полів разом із `should_go_out`. Повторний імпорт того самого CSV розпізнається за SHA-256 файлу.

## Повний набір даних

Зразок містить вигадані значення для демонстрації. Повний файл завантажується окремо з [World Weather Repository на Kaggle](https://www.kaggle.com/datasets/nelgiriyewithana/global-weather-repository). Для відтворення результатів зі звіту можна використати [зафіксовану публічну копію CSV](https://github.com/TayyabAbbas802/Weather-Data-Analysis/blob/12b24c2910a0f215b97a1f79f983ed8d89e91d47/GlobalWeatherRepository.csv).

У PowerShell із папки `Lab4` завантаж зафіксовану копію та перевір її контрольну суму.

```powershell
$url = "https://raw.githubusercontent.com/TayyabAbbas802/Weather-Data-Analysis/12b24c2910a0f215b97a1f79f983ed8d89e91d47/GlobalWeatherRepository.csv"
Invoke-WebRequest -Uri $url -OutFile .\data\GlobalWeatherRepository.csv
(Get-FileHash -Path .\data\GlobalWeatherRepository.csv -Algorithm SHA256).Hash
```

SHA-256 файлу має дорівнювати `757422db570b3816d76ee7219a3c0ad9197aaf7f08912b4b9641cc619cf631e4` без урахування регістру. Після `upgrade 0001` замість імпорту зразка виконай команду нижче й продовж із першої команди `status`.

```powershell
.\.venv\Scripts\python.exe main.py import data/GlobalWeatherRepository.csv
```

У повному наборі 49 111 спостережень, із них 45 208 відповідають умові для «так». Контрольна сума в `status` обчислюється за вибраними полями записів, тому відрізняється від контрольної суми самого файлу.
