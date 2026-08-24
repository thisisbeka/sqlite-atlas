# SQLite Atlas

Таблицы и представления · **3**  
Всего объектов без системных · **4**

## Таблица <code>booking</code>

| Поле | Тип | PK | NOT NULL | По умолчанию | Вид |
| --- | --- | ---: | :---: | --- | --- |
| <code>id</code> | <code>INTEGER</code> | 1 | — | — | обычное |
| <code>room&#95;id</code> | <code>INTEGER</code> | — | да | — | обычное |
| <code>starts&#95;at</code> | <code>TEXT</code> | — | да | — | обычное |
| <code>duration&#95;min</code> | <code>INTEGER</code> | — | — | <code>30</code> | обычное |
| <code>organizer</code> | <code>TEXT</code> | — | — | — | обычное |

- FK 0.0 · <code>room&#95;id</code> → <code>room</code>.<code>id</code> · ON DELETE <code>CASCADE</code> · ON UPDATE <code>NO ACTION</code>
- Индекс <code>by&#95;room</code>

## Таблица <code>room</code>

| Поле | Тип | PK | NOT NULL | По умолчанию | Вид |
| --- | --- | ---: | :---: | --- | --- |
| <code>id</code> | <code>INTEGER</code> | 1 | — | — | обычное |
| <code>name</code> | <code>TEXT</code> | — | да | — | обычное |

- Индекс <code>sqlite&#95;autoindex&#95;room&#95;1</code> · UNIQUE

## Представление <code>upcoming</code>

| Поле | Тип | PK | NOT NULL | По умолчанию | Вид |
| --- | --- | ---: | :---: | --- | --- |
| <code>name</code> | <code>TEXT</code> | — | — | — | обычное |
| <code>starts&#95;at</code> | <code>TEXT</code> | — | — | — | обычное |


## Определения SQL

    CREATE INDEX by_room ON booking(room_id, starts_at)

    CREATE TABLE booking (
      id INTEGER PRIMARY KEY,
      room_id INTEGER NOT NULL REFERENCES room(id) ON DELETE CASCADE,
      starts_at TEXT NOT NULL,
      duration_min INTEGER DEFAULT 30 CHECK(duration_min > 0)
    , organizer TEXT)

    CREATE TABLE room (
      id INTEGER PRIMARY KEY,
      name TEXT NOT NULL UNIQUE
    )

    CREATE VIEW upcoming AS SELECT name, starts_at FROM booking
      JOIN room ON room.id = booking.room_id
      WHERE starts_at >= datetime('now')
