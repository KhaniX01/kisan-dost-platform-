import hashlib, os, sqlite3
from contextlib import contextmanager

DB = "kisan.db"

@contextmanager
def connect():
    con = sqlite3.connect(DB, timeout=10)
    con.row_factory = sqlite3.Row
    try:
        with con:
            yield con
    finally:
        con.close()

def query(sql, args=()):
    with connect() as con:
        return [dict(r) for r in con.execute(sql, args).fetchall()]

def run(sql, args=()):
    with connect() as con:
        return con.execute(sql, args).lastrowid

def init():
    with connect() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT, phone TEXT UNIQUE,
          pin TEXT, role TEXT, village TEXT, lang TEXT, approved INTEGER, agent_id INTEGER);
        CREATE TABLE IF NOT EXISTS listings(id INTEGER PRIMARY KEY, farmer_id INTEGER, crop TEXT,
          qty REAL, price REAL, village TEXT, status TEXT DEFAULT 'open');
        CREATE TABLE IF NOT EXISTS offers(id INTEGER PRIMARY KEY, listing_id INTEGER, buyer_id INTEGER,
          price REAL, qty REAL, terms TEXT, status TEXT DEFAULT 'pending');
        CREATE TABLE IF NOT EXISTS prices(id INTEGER PRIMARY KEY, crop TEXT, market TEXT,
          price REAL, source TEXT, updated TEXT);
        """)
        if not con.execute("SELECT 1 FROM prices").fetchone():
            # Demo numbers only, not real market rates
            con.executemany("INSERT INTO prices(crop,market,price,source,updated) VALUES(?,?,?,?,date('now'))",
                [(c, m, p, "SAMPLE DATA") for c, m, p in [
                    ("Wheat", "Sukkur", 3500), ("Wheat", "Rohri", 3450),
                    ("Rice", "Sukkur", 4200), ("Cotton", "Sukkur", 8500)]])

def hash_pin(pin, salt=None):
    salt = salt or os.urandom(16)
    return salt.hex() + ":" + hashlib.pbkdf2_hmac("sha256", pin.encode(), salt, 100_000).hex()

def register(name, phone, pin, role, village, lang, agent_id=None):
    approved = 1 if role == "Farmer" else 0
    return run("INSERT INTO users(name,phone,pin,role,village,lang,approved,agent_id) VALUES(?,?,?,?,?,?,?,?)",
               (name, phone, hash_pin(pin), role, village, lang, approved, agent_id))

def login(phone, pin):
    rows = query("SELECT * FROM users WHERE phone=?", (phone,))
    if rows and hash_pin(pin, bytes.fromhex(rows[0]["pin"].split(":")[0])) == rows[0]["pin"]:
        return rows[0]

def accept_offer(offer_id, listing_id):
    with connect() as con:
        changed = con.execute("UPDATE listings SET status='sold' WHERE id=? AND status='open'", (listing_id,))
        if changed.rowcount:
            con.execute("UPDATE offers SET status=CASE WHEN id=? THEN 'accepted' ELSE 'rejected' END "
                        "WHERE listing_id=?", (offer_id, listing_id))
