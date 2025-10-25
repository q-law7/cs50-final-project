import sqlite3

conn = sqlite3.connect("budget.db")
cur = conn.cursor()

cur.execute("SELECT name FROM sqlite_master WHERE type='table';")
tables = cur.fetchall()

print("📋 الجداول:")
for t in tables:
    print("-", t[0])

print("\n🔍 العمليات:")
cur.execute("SELECT id, ttype, amount, category, description FROM transactions;")
for row in cur.fetchall():
    print(row)

conn.close()
