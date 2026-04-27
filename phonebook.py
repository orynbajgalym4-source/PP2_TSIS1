import psycopg2
import json
import csv
from config import load_config

def connect():
    config = load_config()
    try:
        with psycopg2.connect(**config) as conn:
            return conn
    except (psycopg2.DatabaseError, Exception) as error:
        print(f"Error: {error}")
        return None

def setup_database():
    conn = connect()
    if conn:
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS groups (
                        group_id SERIAL PRIMARY KEY,
                        group_name VARCHAR(50) NOT NULL
                    );
                """)
                cur.execute("""
                    INSERT INTO groups (group_name)
                    SELECT unnest(ARRAY['Family','Work','Friend','Other'])
                    WHERE NOT EXISTS (SELECT 1 FROM groups);
                """)
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS contacts (
                        contact_id SERIAL PRIMARY KEY,
                        name VARCHAR(100) NOT NULL,
                        email VARCHAR(100),
                        birthday DATE,
                        group_id INT REFERENCES groups(group_id)
                    );
                """)
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS phones (
                        phone_id SERIAL PRIMARY KEY,
                        contact_id INT REFERENCES contacts(contact_id) ON DELETE CASCADE,
                        phone_number VARCHAR(20) NOT NULL,
                        type VARCHAR(10) CHECK (type IN ('home','work','mobile')) NOT NULL
                    );
                """)
                conn.commit()
                print("БД готова: таблицы groups, contacts, phones созданы.")
        except Exception as e:
            print(f"Ошибка инициализации: {e}")
        finally:
            conn.close()

# ── СТАРЫЕ ФУНКЦИИ (практика 8) ────────────────────────────────────────────

def search_contacts():
    pattern = input("Enter name or phone pattern to search: ")
    conn = connect()
    if conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM get_contacts_by_pattern(%s);", (pattern,))
            for row in cur.fetchall():
                print(f"Name: {row[0]}, Phone: {row[1]}, Type: {row[2]}, Email: {row[3]}")
        conn.close()

def upsert_contact():
    name  = input("Enter name: ")
    email = input("Enter email (or blank): ")
    bday  = input("Enter birthday YYYY-MM-DD (or blank): ")
    phone = input("Enter phone number: ")
    ptype = input("Enter phone type (home/work/mobile): ")

    conn = connect()
    if conn:
        with conn.cursor() as cur:
            cur.execute("SELECT group_id, group_name FROM groups;")
            for g in cur.fetchall():
                print(f"  {g[0]}. {g[1]}")
        conn.close()

    group_id = input("Enter group_id: ")
    conn = connect()
    if conn:
        with conn.cursor() as cur:
            cur.execute("CALL upsert_contact(%s,%s,%s,%s,%s,%s);",
                        (name, email or None, bday or None, int(group_id), phone, ptype))
            conn.commit()
            print("Contact processed.")
        conn.close()

def bulk_insert():
    data = []
    print("Enter contacts (name,phone,type). Type 'done' to finish:")
    while True:
        entry = input("> ")
        if entry.lower() == 'done':
            break
        parts = entry.split(',')
        if len(parts) == 3:
            data.append(tuple(parts))
    conn = connect()
    if conn:
        with conn.cursor() as cur:
            cur.execute("CALL bulk_insert_contacts(%s,%s,%s);",
                        ([d[0].strip() for d in data],
                         [d[1].strip() for d in data],
                         [d[2].strip() for d in data]))
            conn.commit()
            print("Bulk insert completed.")
        conn.close()

def get_paginated():
    limit  = int(input("Limit: "))
    offset = int(input("Offset: "))
    conn = connect()
    if conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM get_contacts_paginated(%s,%s);", (limit, offset))
            for row in cur.fetchall():
                print(row)
        conn.close()

def delete_contact():
    identifier = input("Enter name or phone to delete: ")
    conn = connect()
    if conn:
        with conn.cursor() as cur:
            cur.execute("CALL delete_contact_by_identity(%s);", (identifier,))
            conn.commit()
            print("Delete executed.")
        conn.close()

# ── НОВЫЕ ФУНКЦИИ (TSIS 1) ──────────────────────────────────────────────────

def advanced_search():
    """Фильтрация по группе + email + сортировка + пагинация next/prev/quit"""
    conn = connect()
    if conn:
        with conn.cursor() as cur:
            cur.execute("SELECT group_id, group_name FROM groups;")
            print("Groups:", {g[0]: g[1] for g in cur.fetchall()})
        conn.close()

    group_id = input("Group ID (blank = all): ").strip() or None
    email    = input("Email pattern (blank = all): ").strip() or None
    sort_by  = input("Sort by name/birthday/contact_id [name]: ").strip() or 'name'
    if sort_by not in ('name', 'birthday', 'contact_id'):
        sort_by = 'name'

    limit, offset = 5, 0
    conn = connect()
    if not conn:
        return

    while True:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM search_contacts(%s,%s,%s,%s,%s);",
                        (group_id, email, sort_by, limit, offset))
            rows = cur.fetchall()

        if not rows:
            print("  (no results)")
        else:
            for row in rows:
                print(f"  {row[0]} | email:{row[1]} | phone:{row[2]} | group:{row[3]}")

        cmd = input("[next/prev/quit]: ").strip().lower()
        if   cmd == 'next' and rows: offset += limit
        elif cmd == 'prev' and offset > 0: offset -= limit
        elif cmd == 'quit': break

    conn.close()

def export_json():
    """Экспорт всех контактов с телефонами и группами в JSON"""
    conn = connect()
    if not conn:
        return
    with conn.cursor() as cur:
        cur.execute("""
            SELECT c.name, c.email, c.birthday::text, g.group_name,
                   json_agg(json_build_object('number', ph.phone_number, 'type', ph.type))
            FROM contacts c
            LEFT JOIN groups g  ON g.group_id   = c.group_id
            LEFT JOIN phones ph ON ph.contact_id = c.contact_id
            GROUP BY c.name, c.email, c.birthday, g.group_name
        """)
        rows = cur.fetchall()
    conn.close()

    data = [{'name': r[0], 'email': r[1], 'birthday': r[2],
             'group': r[3], 'phones': r[4]} for r in rows]
    filename = input("Filename [contacts.json]: ").strip() or 'contacts.json'
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"Exported {len(data)} contacts -> {filename}")

def import_json():
    """Импорт из JSON с выбором skip/overwrite при конфликте"""
    filename = input("Filename [contacts.json]: ").strip() or 'contacts.json'
    try:
        with open(filename, encoding='utf-8') as f:
            data = json.load(f)
    except FileNotFoundError:
        print("File not found.")
        return

    conn = connect()
    if not conn:
        return

    for c in data:
        with conn.cursor() as cur:
            cur.execute("SELECT contact_id FROM contacts WHERE name=%s", (c['name'],))
            exists = cur.fetchone()

        if exists:
            choice = input(f"'{c['name']}' exists. [skip/overwrite]: ").strip().lower()
            if choice != 'overwrite':
                continue
            with conn.cursor() as cur:
                cur.execute("DELETE FROM contacts WHERE name=%s", (c['name'],))
                conn.commit()

        with conn.cursor() as cur:
            cur.execute("SELECT group_id FROM groups WHERE group_name=%s", (c.get('group'),))
            g = cur.fetchone()
            group_id = g[0] if g else None

            cur.execute(
                "INSERT INTO contacts(name,email,birthday,group_id) VALUES (%s,%s,%s,%s) RETURNING contact_id",
                (c['name'], c.get('email'), c.get('birthday'), group_id))
            cid = cur.fetchone()[0]

            for ph in (c.get('phones') or []):
                if ph.get('number'):
                    cur.execute("INSERT INTO phones(contact_id,phone_number,type) VALUES (%s,%s,%s)",
                                (cid, ph['number'], ph.get('type', 'mobile')))
            conn.commit()
        print(f"  Imported: {c['name']}")

    conn.close()

def import_csv():
    """Импорт из CSV — поддерживает поля: name,email,birthday,group_id,phone,type"""
    filename = input("CSV filename: ").strip()
    try:
        with open(filename, encoding='utf-8') as f:
            rows = list(csv.DictReader(f))
    except FileNotFoundError:
        print("File not found.")
        return

    conn = connect()
    if not conn:
        return
    for r in rows:
        with conn.cursor() as cur:
            cur.execute("CALL upsert_contact(%s,%s,%s,%s,%s,%s);",
                        (r['name'],
                         r.get('email') or None,
                         r.get('birthday') or None,
                         int(r['group_id']) if r.get('group_id') else 1,
                         r['phone'],
                         r.get('type', 'mobile')))
            conn.commit()
        print(f"  Imported: {r['name']}")
    conn.close()

def add_phone():
    """Добавить ещё один номер к существующему контакту"""
    name  = input("Contact name: ")
    phone = input("Phone number: ")
    ptype = input("Type (home/work/mobile): ")
    conn = connect()
    if conn:
        with conn.cursor() as cur:
            cur.execute("CALL add_phone(%s,%s,%s);", (name, phone, ptype))
            conn.commit()
            print("Phone added.")
        conn.close()

def move_to_group():
    """Переместить контакт в группу (группа создаётся если не существует)"""
    name  = input("Contact name: ")
    group = input("Group name: ")
    conn = connect()
    if conn:
        with conn.cursor() as cur:
            cur.execute("CALL move_to_group(%s,%s);", (name, group))
            conn.commit()
            print(f"Moved '{name}' to group '{group}'.")
        conn.close()

# ── MAIN ────────────────────────────────────────────────────────────────────

def main():
    setup_database()
    while True:
        print("\n--- PhoneBook TSIS 1 ---")
        print("1.  Search (Pattern)")
        print("2.  Advanced Search (filter/sort/pages)")
        print("3.  Add/Update Contact (Upsert)")
        print("4.  Add Phone to Contact")
        print("5.  Move to Group")
        print("6.  Bulk Insert")
        print("7.  View Paginated")
        print("8.  Delete Contact")
        print("9.  Export JSON")
        print("10. Import JSON")
        print("11. Import CSV")
        print("12. Exit")
        choice = input("Choice: ").strip()

        if   choice == '1':  search_contacts()
        elif choice == '2':  advanced_search()
        elif choice == '3':  upsert_contact()
        elif choice == '4':  add_phone()
        elif choice == '5':  move_to_group()
        elif choice == '6':  bulk_insert()
        elif choice == '7':  get_paginated()
        elif choice == '8':  delete_contact()
        elif choice == '9':  export_json()
        elif choice == '10': import_json()
        elif choice == '11': import_csv()
        elif choice == '12': break

if __name__ == "__main__":
    main()
