import sqlite3
from typing import Optional, List, Dict, Any


DB_PATH = "products.db"


def get_connection(db_path: str = DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    return conn


def create_table(conn: sqlite3.Connection) -> None:
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS Products (
            productID INTEGER PRIMARY KEY AUTOINCREMENT,
            productName TEXT NOT NULL,
            productPrice INTEGER NOT NULL
        )
        """
    )
    conn.commit()


def insert_product(conn: sqlite3.Connection, name: str, price: int) -> int:
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO Products (productName, productPrice) VALUES (?, ?)",
        (name, price),
    )
    conn.commit()
    return cur.lastrowid


def update_product(
    conn: sqlite3.Connection, product_id: int, name: Optional[str] = None, price: Optional[int] = None
) -> bool:
    if name is None and price is None:
        return False
    parts = []
    params: List[Any] = []
    if name is not None:
        parts.append("productName = ?")
        params.append(name)
    if price is not None:
        parts.append("productPrice = ?")
        params.append(price)
    params.append(product_id)
    sql = f"UPDATE Products SET {', '.join(parts)} WHERE productID = ?"
    cur = conn.cursor()
    cur.execute(sql, params)
    conn.commit()
    return cur.rowcount > 0


def delete_product(conn: sqlite3.Connection, product_id: int) -> bool:
    cur = conn.cursor()
    cur.execute("DELETE FROM Products WHERE productID = ?", (product_id,))
    conn.commit()
    return cur.rowcount > 0


def _row_to_dict(row: sqlite3.Row) -> Dict[str, Any]:
    return {k: row[idx] for idx, k in enumerate(row.keys())}


def get_product_by_id(conn: sqlite3.Connection, product_id: int) -> Optional[Dict[str, Any]]:
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT * FROM Products WHERE productID = ?", (product_id,))
    row = cur.fetchone()
    if row is None:
        return None
    return _row_to_dict(row)


def search_products_by_name(conn: sqlite3.Connection, term: str) -> List[Dict[str, Any]]:
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    like_term = f"%{term}%"
    cur.execute("SELECT * FROM Products WHERE productName LIKE ? ORDER BY productID", (like_term,))
    rows = cur.fetchall()
    return [_row_to_dict(r) for r in rows]


def list_products(conn: sqlite3.Connection) -> List[Dict[str, Any]]:
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT * FROM Products ORDER BY productID")
    rows = cur.fetchall()
    return [_row_to_dict(r) for r in rows]


if __name__ == "__main__":
    # 간단한 데모 실행
    conn = get_connection()
    create_table(conn)

    print("-- 초기 데이터 삽입 --")
    id1 = insert_product(conn, "Keyboard", 35000)
    id2 = insert_product(conn, "Mouse", 15000)
    id3 = insert_product(conn, "Monitor", 220000)
    for p in list_products(conn):
        print(p)

    print("-- 제품 수정 (Mouse 가격 변경) --")
    update_product(conn, id2, price=16000)
    print(get_product_by_id(conn, id2))

    print("-- 이름으로 검색 ('o' 포함) --")
    for p in search_products_by_name(conn, "o"):
        print(p)

    print("-- 삭제 (Keyboard) --")
    delete_product(conn, id1)
    for p in list_products(conn):
        print(p)

    conn.close()
