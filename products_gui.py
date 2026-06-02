import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from openpyxl import Workbook

from sqlite_products import (
    get_connection,
    create_table,
    insert_product,
    update_product,
    delete_product,
    list_products,
    get_product_by_id,
)


class ProductsApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        root.title("Products Manager")
        root.geometry("800x600")

        self.conn = get_connection()
        create_table(self.conn)

        self._build_ui()
        self.refresh_list()

    def _build_ui(self) -> None:
        frm_top = ttk.Frame(self.root, padding=10)
        frm_top.pack(side=tk.TOP, fill=tk.X)

        ttk.Label(frm_top, text="Product Name:").grid(row=0, column=0, sticky=tk.W)
        self.entry_name = ttk.Entry(frm_top, width=30)
        self.entry_name.grid(row=0, column=1, padx=6)

        ttk.Label(frm_top, text="Price:").grid(row=0, column=2, sticky=tk.W)
        self.entry_price = ttk.Entry(frm_top, width=12)
        self.entry_price.grid(row=0, column=3, padx=6)

        btn_add = ttk.Button(frm_top, text="Add", command=self.on_add)
        btn_add.grid(row=0, column=4, padx=6)

        btn_update = ttk.Button(frm_top, text="Update", command=self.on_update)
        btn_update.grid(row=0, column=5, padx=6)

        btn_delete = ttk.Button(frm_top, text="Delete", command=self.on_delete)
        btn_delete.grid(row=0, column=6, padx=6)

        btn_export = ttk.Button(frm_top, text="Export to Excel", command=self.on_export)
        btn_export.grid(row=0, column=7, padx=6)

        # Treeview for products list
        frm_list = ttk.Frame(self.root, padding=(10, 6))
        frm_list.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        columns = ("productID", "productName", "productPrice")
        self.tree = ttk.Treeview(frm_list, columns=columns, show="headings")
        self.tree.heading("productID", text="ID")
        self.tree.heading("productName", text="Name")
        self.tree.heading("productPrice", text="Price")
        self.tree.column("productID", width=60, anchor=tk.CENTER)
        self.tree.column("productName", width=420)
        self.tree.column("productPrice", width=120, anchor=tk.E)

        vsb = ttk.Scrollbar(frm_list, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        vsb.pack(side=tk.LEFT, fill=tk.Y)

        self.tree.bind("<<TreeviewSelect>>", self.on_select)

    def refresh_list(self) -> None:
        for row in self.tree.get_children():
            self.tree.delete(row)
        for p in list_products(self.conn):
            self.tree.insert("", tk.END, iid=p["productID"], values=(p["productID"], p["productName"], p["productPrice"]))

    def on_add(self) -> None:
        name = self.entry_name.get().strip()
        price_text = self.entry_price.get().strip()
        if not name or not price_text:
            messagebox.showwarning("입력 오류", "이름과 가격을 모두 입력하세요.")
            return
        try:
            price = int(price_text)
        except ValueError:
            messagebox.showwarning("입력 오류", "가격은 정수여야 합니다.")
            return
        insert_product(self.conn, name, price)
        self.entry_name.delete(0, tk.END)
        self.entry_price.delete(0, tk.END)
        self.refresh_list()

    def on_update(self) -> None:
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("선택 필요", "수정할 항목을 선택하세요.")
            return
        product_id = int(sel[0])
        name = self.entry_name.get().strip() or None
        price_text = self.entry_price.get().strip() or None
        price = None
        if price_text is not None:
            try:
                price = int(price_text)
            except ValueError:
                messagebox.showwarning("입력 오류", "가격은 정수여야 합니다.")
                return
        updated = update_product(self.conn, product_id, name=name, price=price)
        if not updated:
            messagebox.showinfo("정보", "업데이트할 내용이 없습니다.")
        self.refresh_list()

    def on_delete(self) -> None:
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("선택 필요", "삭제할 항목을 선택하세요.")
            return
        product_id = int(sel[0])
        if not messagebox.askyesno("삭제 확인", "선택한 항목을 삭제하시겠습니까?"):
            return
        delete_product(self.conn, product_id)
        self.entry_name.delete(0, tk.END)
        self.entry_price.delete(0, tk.END)
        self.refresh_list()

    def on_select(self, _ev=None) -> None:
        sel = self.tree.selection()
        if not sel:
            return
        product_id = int(sel[0])
        p = get_product_by_id(self.conn, product_id)
        if p:
            self.entry_name.delete(0, tk.END)
            self.entry_name.insert(0, p["productName"])
            self.entry_price.delete(0, tk.END)
            self.entry_price.insert(0, str(p["productPrice"]))

    def on_export(self) -> None:
        # Export currently displayed rows in the treeview to an Excel file
        path = filedialog.asksaveasfilename(
            defaultextension=".xlsx",
            filetypes=[("Excel files", "*.xlsx")],
            title="Save as",
        )
        if not path:
            return
        wb = Workbook()
        ws = wb.active
        ws.title = "Products"
        ws.append(["ID", "Name", "Price"])  # header
        for iid in self.tree.get_children():
            vals = self.tree.item(iid, "values")
            # Ensure numbers saved as int
            try:
                row = [int(vals[0]), vals[1], int(vals[2])]
            except Exception:
                row = list(vals)
            ws.append(row)
        try:
            wb.save(path)
            messagebox.showinfo("내보내기 완료", f"엑셀 파일로 저장했습니다: {path}")
        except Exception as e:
            messagebox.showerror("저장 실패", f"파일을 저장하는 동안 오류가 발생했습니다:\n{e}")


def main():
    root = tk.Tk()
    app = ProductsApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
