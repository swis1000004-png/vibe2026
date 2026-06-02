import sys
from typing import Optional

from PyQt5 import QtWidgets, QtCore
from PyQt5.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QFileDialog,
    QMessageBox,
)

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


class ProductsWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Products Manager (PyQt)")
        self.resize(800, 600)

        self.conn = get_connection()
        create_table(self.conn)

        self._init_ui()
        self.refresh_table()

    def _init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        vbox = QVBoxLayout(central)

        # Input row
        row = QHBoxLayout()
        row.addWidget(QLabel("Name:"))
        self.edit_name = QLineEdit()
        row.addWidget(self.edit_name)
        row.addWidget(QLabel("Price:"))
        self.edit_price = QLineEdit()
        self.edit_price.setMaximumWidth(120)
        row.addWidget(self.edit_price)

        btn_add = QPushButton("Add")
        btn_add.clicked.connect(self.on_add)
        row.addWidget(btn_add)

        btn_update = QPushButton("Update")
        btn_update.clicked.connect(self.on_update)
        row.addWidget(btn_update)

        btn_delete = QPushButton("Delete")
        btn_delete.clicked.connect(self.on_delete)
        row.addWidget(btn_delete)

        btn_export = QPushButton("Export to Excel")
        btn_export.clicked.connect(self.on_export)
        row.addWidget(btn_export)

        vbox.addLayout(row)

        # Table
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["ID", "Name", "Price"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setSelectionBehavior(self.table.SelectRows)
        self.table.setEditTriggers(self.table.NoEditTriggers)
        self.table.itemSelectionChanged.connect(self.on_select)
        # 더블클릭 시 상단 입력으로 복사
        self.table.cellDoubleClicked.connect(self.on_double_click)
        vbox.addWidget(self.table)

        # 스타일: 헤더 높이 조정
        self.table.horizontalHeader().setDefaultSectionSize(180)

    def refresh_table(self):
        products = list_products(self.conn)
        self.table.setRowCount(0)
        for p in products:
            row = self.table.rowCount()
            self.table.insertRow(row)
            self.table.setItem(row, 0, QTableWidgetItem(str(p["productID"])))
            self.table.setItem(row, 1, QTableWidgetItem(p["productName"]))
            self.table.setItem(row, 2, QTableWidgetItem(str(p["productPrice"])))

    def on_add(self):
        name = self.edit_name.text().strip()
        price_text = self.edit_price.text().strip()
        if not name or not price_text:
            QMessageBox.warning(self, "입력 오류", "이름과 가격을 모두 입력하세요.")
            return
        try:
            price = int(price_text)
        except ValueError:
            QMessageBox.warning(self, "입력 오류", "가격은 정수여야 합니다.")
            return
        insert_product(self.conn, name, price)
        self.edit_name.clear()
        self.edit_price.clear()
        self.refresh_table()

    def on_update(self):
        sel = self.table.selectedItems()
        if not sel:
            QMessageBox.information(self, "선택 필요", "수정할 항목을 선택하세요.")
            return
        product_id = int(sel[0].text())
        name = self.edit_name.text().strip() or None
        price_text = self.edit_price.text().strip() or None
        price = None
        if price_text is not None:
            try:
                price = int(price_text)
            except ValueError:
                QMessageBox.warning(self, "입력 오류", "가격은 정수여야 합니다.")
                return
        updated = update_product(self.conn, product_id, name=name, price=price)
        if not updated:
            QMessageBox.information(self, "정보", "업데이트할 내용이 없습니다.")
        self.refresh_table()

    def on_delete(self):
        sel = self.table.selectedItems()
        if not sel:
            QMessageBox.information(self, "선택 필요", "삭제할 항목을 선택하세요.")
            return
        product_id = int(sel[0].text())
        ok = QMessageBox.question(self, "삭제 확인", "선택한 항목을 삭제하시겠습니까?", QMessageBox.Yes | QMessageBox.No)
        if ok != QMessageBox.Yes:
            return
        delete_product(self.conn, product_id)
        self.edit_name.clear()
        self.edit_price.clear()
        self.refresh_table()

    def on_select(self):
        sel = self.table.selectedItems()
        if not sel:
            return
        product_id = int(sel[0].text())
        p = get_product_by_id(self.conn, product_id)
        if p:
            self.edit_name.setText(p["productName"])
            self.edit_price.setText(str(p["productPrice"]))

    def on_double_click(self, row: int, _col: int) -> None:
        # 더블클릭된 행의 데이터를 상단 입력란으로 복사하여 즉시 수정/삭제 가능하게 함
        try:
            item_id = self.table.item(row, 0)
            item_name = self.table.item(row, 1)
            item_price = self.table.item(row, 2)
            if item_id and item_name and item_price:
                # 선택 표시
                self.table.selectRow(row)
                self.edit_name.setText(item_name.text())
                self.edit_price.setText(item_price.text())
        except Exception:
            pass

    def on_export(self):
        path, _ = QFileDialog.getSaveFileName(self, "Save as", "products.xlsx", "Excel Files (*.xlsx)")
        if not path:
            return
        wb = Workbook()
        ws = wb.active
        ws.title = "Products"
        ws.append(["ID", "Name", "Price"])
        for row in range(self.table.rowCount()):
            try:
                _id = int(self.table.item(row, 0).text())
            except Exception:
                _id = self.table.item(row, 0).text()
            name = self.table.item(row, 1).text()
            try:
                price = int(self.table.item(row, 2).text())
            except Exception:
                price = self.table.item(row, 2).text()
            ws.append([_id, name, price])
        try:
            wb.save(path)
            QMessageBox.information(self, "내보내기 완료", f"엑셀 파일로 저장했습니다:\n{path}")
        except Exception as e:
            QMessageBox.critical(self, "저장 실패", f"파일을 저장하는 동안 오류가 발생했습니다:\n{e}")


def main():
    app = QApplication(sys.argv)
    # 화려한 스타일 시트
    stylesheet = """
    QMainWindow { background: qlineargradient(x1:0 y1:0, x2:1 y2:1, stop:0 #1e3c72, stop:1 #2a5298); }
    QWidget { color: #f0f0f0; font-family: 'Segoe UI', Arial; }
    QTableWidget { background: rgba(255,255,255,0.03); alternate-background-color: rgba(255,255,255,0.025); gridline-color: rgba(255,255,255,0.06); }
    QHeaderView::section { background: qlineargradient(x1:0 y1:0, x2:1 y2:0, stop:0 #3a6ea5, stop:1 #5ea1ff); color: white; padding: 6px; border: 0px; font-weight: bold; }
    QTableWidget::item:selected { background: qlineargradient(x1:0 y1:0, x2:1 y2:0, stop:0 #ffb347, stop:1 #ffcc33); color: #222; }
    QPushButton { background: qlineargradient(x1:0 y1:0, x2:0 y2:1, stop:0 #ff7e5f, stop:1 #feb47b); border: none; color: white; padding:8px 12px; border-radius:6px; }
    QPushButton:hover { background: qlineargradient(x1:0 y1:0, x2:0 y2:1, stop:0 #feb47b, stop:1 #ff7e5f); }
    QLineEdit { background: rgba(255,255,255,0.06); border: 1px solid rgba(255,255,255,0.1); padding:6px; border-radius:6px; color: #fff; }
    QLabel { font-weight: 600; }
    """
    app.setStyleSheet(stylesheet)

    win = ProductsWindow()
    win.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
