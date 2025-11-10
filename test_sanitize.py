import re


def sanitize_sql(sql: str) -> str:
    if not sql:
        return sql
    s = sql.strip()
    s = re.sub(r"^```(sql)?\n|\n```$", "", s, flags=re.IGNORECASE)
    m = re.search(r"\b(SELECT|WITH|UPDATE|DELETE|INSERT)\b", s, flags=re.IGNORECASE)
    if m:
        s = s[m.start():].strip()
    s = re.sub(r"ORDER\s+BY\s+(ASC|DESC)\b", "", s, flags=re.IGNORECASE)
    s = re.sub(r"\s+", " ", s).strip()
    return s

samples = [
    "SELECT * FROM customers ORDER BY DESC",
    "```sql\nSELECT name FROM customers ORDER BY DESC\n```",
    "SQL Query:\nSELECT id FROM orders ORDER BY DESC;",
    "SELECT * FROM products ORDER BY price DESC",
]

for s in samples:
    print("--- original:\n", s)
    print("sanitized:\n", sanitize_sql(s))
    print()
