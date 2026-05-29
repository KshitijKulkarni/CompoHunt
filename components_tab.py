# components_tab.py
import re
import uuid
from PyQt6.QtCore import Qt, QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices, QCursor, QColor
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, 
    QComboBox, QTableWidget, QTableWidgetItem, QHeaderView, QPushButton, QMenu
)

class ComponentTab(QWidget):
    populate_requested = pyqtSignal(str)
    update_pcb_requested = pyqtSignal()
    clear_all_requested = pyqtSignal()
    datasheet_view_requested = pyqtSignal(str)

    def __init__(self, data, prefix, pdf_viewer_callback):
        super().__init__()
        self.data = data
        self.prefix = prefix
        self.datasheet_view_requested.connect(pdf_viewer_callback)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)
        
        # -------------------------------------------------------------
        # TOP CONTROLS TITLEBAR
        # -------------------------------------------------------------
        top_bar = QHBoxLayout()
        top_bar.setSpacing(6)
        
        self.btn_populate = QPushButton("Populate")
        self.btn_populate.setFixedWidth(75)
        self.btn_populate.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_populate.setStyleSheet("""
            QPushButton { background-color: #27ae60; color: white; font-weight: bold; border: 1px solid #219653; border-radius: 3px; padding: 2px 8px; }
            QPushButton:hover { background-color: #2ecc71; }
            QPushButton:disabled { background-color: #7f8c8d; }
        """)
        self.btn_populate.clicked.connect(lambda: self.populate_requested.emit(self.prefix))
        top_bar.addWidget(self.btn_populate)
        
        self.btn_update_pcb = QPushButton("Update From PCB")
        self.btn_update_pcb.setFixedWidth(115)
        self.btn_update_pcb.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_update_pcb.setStyleSheet("""
            QPushButton { background-color: #2980b9; color: white; font-weight: bold; border: 1px solid #2471a3; border-radius: 3px; padding: 2px 8px; }
            QPushButton:hover { background-color: #3498db; }
            QPushButton:disabled { background-color: #7f8c8d; }
        """)
        self.btn_update_pcb.clicked.connect(lambda: self.update_pcb_requested.emit())
        top_bar.addWidget(self.btn_update_pcb)

        self.btn_clear_all = QPushButton("Clear All")
        self.btn_clear_all.setFixedWidth(75)
        self.btn_clear_all.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_clear_all.setStyleSheet("""
            QPushButton { background-color: #c0392b; color: white; font-weight: bold; border: 1px solid #962d22; border-radius: 3px; padding: 2px 8px; }
            QPushButton:hover { background-color: #e74c3c; }
            QPushButton:disabled { background-color: #7f8c8d; }
        """)
        top_bar.addWidget(self.btn_clear_all)

        self.btn_add_row = QPushButton("+ Add")
        self.btn_add_row.setFixedWidth(50)
        self.btn_add_row.setStyleSheet("QPushButton { font-weight: bold; height: 18px; background-color: #34495e; color: white; }")
        self.btn_add_row.clicked.connect(self.add_row)
        top_bar.addWidget(self.btn_add_row)
        
        self.btn_delete_row = QPushButton("- Delete")
        self.btn_delete_row.setFixedWidth(60)
        self.btn_delete_row.setStyleSheet("QPushButton { font-weight: bold; height: 18px; background-color: #34495e; color: white; }")
        self.btn_delete_row.clicked.connect(self.delete_selected_rows)
        top_bar.addWidget(self.btn_delete_row)
        
        sep = QLabel("|")
        top_bar.addWidget(sep)
        
        # Batch Modifiers Dropdowns Layout Systems
        top_bar.addWidget(QLabel("Pkg:"))
        self.package_batch_box = QComboBox()
        self.package_batch_box.addItems(["0603", "0805", "0402", "1206", "SOT-23", "SOD-123"])
        self.package_batch_box.setFixedWidth(75)
        top_bar.addWidget(self.package_batch_box)
        
        top_bar.addWidget(QLabel("Pwr/V:"))
        self.power_batch_box = QComboBox()
        self.power_batch_box.setFixedWidth(70)
        if self.prefix == 'C':
            self.power_batch_box.addItems(["Any", "6.3V", "10V", "16V", "25V", "50V", "100V"])
        else:
            self.power_batch_box.addItems(["Any", "1/16W", "1/10W", "1/8W", "1/4W", "1/2W", "1W"])
        top_bar.addWidget(self.power_batch_box)
        
        top_bar.addWidget(QLabel("Tol:"))
        self.tol_batch_box = QComboBox()
        self.tol_batch_box.setFixedWidth(70)
        if self.prefix == 'R':
            self.tol_batch_box.addItems(["Any", "±0.1%", "±0.5%", "±1%", "±5%"])
        else:
            self.tol_batch_box.addItems(["Any", "±5%", "±10%", "±20%"])
        top_bar.addWidget(self.tol_batch_box)
        
        if self.prefix == 'C':
            top_bar.addWidget(QLabel("Type:"))
            self.type_batch_box = QComboBox()
            self.type_batch_box.addItems(["Ceramic", "Aluminium Electrolytic"])
            self.type_batch_box.setFixedWidth(130)
            top_bar.addWidget(self.type_batch_box)
        
        self.btn_apply = QPushButton("Apply")
        self.btn_apply.setFixedWidth(55)
        self.btn_apply.clicked.connect(self.apply_batch_modifications)
        top_bar.addWidget(self.btn_apply)
        
        top_bar.addStretch()
        layout.addLayout(top_bar)
        
        # -------------------------------------------------------------
        # TABLE VIEW INSTANTIATION
        # -------------------------------------------------------------
        self.table = QTableWidget()
        if self.prefix == 'C':
            self.table.setColumnCount(11)
            self.table.setHorizontalHeaderLabels(["Ref", "Value", "Voltage", "Tol", "Capacitor Type", "Desired Package", "Best Matching Package", "MPN", "Provider", "Link (Double-Click)", "Datasheet"])
            self.link_col_idx, self.datasheet_col_idx = 9, 10
        else:
            self.table.setColumnCount(10)
            self.table.setHorizontalHeaderLabels(["Ref", "Value", "Power", "Tol", "Desired Package", "Best Matching Package", "MPN", "Provider", "Link (Double-Click)", "Datasheet"])
            self.link_col_idx, self.datasheet_col_idx = 8, 9
            
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.ExtendedSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.DoubleClicked | QTableWidget.EditTrigger.AnyKeyPressed)
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self.generate_context_menu)
        self.table.setMouseTracking(True)
        self.table.entered.connect(self.on_mouse_entered_cell)
        
        header = self.table.horizontalHeader()
        for i in range(self.table.columnCount()):
            header.setSectionResizeMode(i, QHeaderView.ResizeMode.Stretch if i == self.link_col_idx else QHeaderView.ResizeMode.Interactive)
                
        self.populate_data(self.data)
        self.table.cellDoubleClicked.connect(self.on_cell_double_clicked)
        layout.addWidget(self.table)
        
    def populate_data(self, updated_data):
        """CRITICAL FIX: Employs comprehensive try...finally block parameters to guarantee unblocking signals."""
        self.table.blockSignals(True)
        try:
            self.data = updated_data
            self.table.setRowCount(len(self.data))
            link_color = QColor("#4dc3ff")
            
            for row_idx, row_data in enumerate(self.data):
                for col_idx, value in enumerate(row_data[:-1]):
                    if col_idx == self.datasheet_col_idx:
                        self.table.setCellWidget(row_idx, col_idx, None)
                        item = QTableWidgetItem("")
                        self.table.setItem(row_idx, col_idx, item)
                        if value and str(value).strip():
                            btn_view = QPushButton("View")
                            btn_view.setFixedWidth(50)
                            btn_view.setStyleSheet("QPushButton { font-size: 10px; font-weight: bold; height: 16px; background-color: #34495e; color: white; border: 1px solid #5d6d7e; }")
                            btn_view.clicked.connect(lambda checked, url=str(value): self.datasheet_view_requested.emit(url))
                            self.table.setCellWidget(row_idx, col_idx, btn_view)
                        continue

                    item = QTableWidgetItem(str(value))
                    if col_idx != self.link_col_idx:
                        item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    else:
                        if value:
                            item.setForeground(link_color)
                            font = item.font()
                            font.setUnderline(True)
                            item.setFont(font)
                    self.table.setItem(row_idx, col_idx, item)
            self.table.resizeColumnsToContents()
        finally:
            self.table.blockSignals(False)

    def on_mouse_entered_cell(self, index):
        if index.column() == self.link_col_idx and self.table.item(index.row(), index.column()) and self.table.item(index.row(), index.column()).text():
            self.table.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        else:
            self.table.setCursor(QCursor(Qt.CursorShape.ArrowCursor))

    def on_cell_double_clicked(self, row, column):
        if column == self.link_col_idx:
            item = self.table.item(row, column)
            if item and item.text():
                url = QUrl(item.text())
                if url.isValid(): QDesktopServices.openUrl(url)

    def apply_batch_modifications(self):
        selected_items = self.table.selectedItems()
        if not selected_items: return
        rows_to_update = list(set(item.row() for item in selected_items))
        
        for row in rows_to_update:
            if self.prefix == 'C':
                # Voltage=2, Tol=3, Type=4, DesiredPkg=5
                self.table.setItem(row, 2, QTableWidgetItem(self.power_batch_box.currentText()))
                self.table.setItem(row, 3, QTableWidgetItem(self.tol_batch_box.currentText()))
                self.table.setItem(row, 4, QTableWidgetItem(self.type_batch_box.currentText()))
                self.table.setItem(row, 5, QTableWidgetItem(self.package_batch_box.currentText()))
            else:
                # Power=2, Tol=3, DesiredPkg=4
                self.table.setItem(row, 2, QTableWidgetItem(self.power_batch_box.currentText()))
                self.table.setItem(row, 3, QTableWidgetItem(self.tol_batch_box.currentText()))
                self.table.setItem(row, 4, QTableWidgetItem(self.package_batch_box.currentText()))

    def add_row(self):
        row_idx = self.table.rowCount()
        self.table.insertRow(row_idx)
        existing_nums = []
        for r in range(row_idx):
            ref_item = self.table.item(r, 0)
            if ref_item:
                match = re.match(r"^"+self.prefix+r"(\d+)", ref_item.text())
                if match: existing_nums.append(int(match.group(1)))
        next_num = max(existing_nums) + 1 if existing_nums else 1
        
        self.table.blockSignals(True)
        # Create clear starting text values
        self.table.setItem(row_idx, 0, QTableWidgetItem(f"{self.prefix}{next_num}"))
        self.table.setItem(row_idx, 1, QTableWidgetItem("100nF" if self.prefix == 'C' else "10k"))
        self.table.setItem(row_idx, 2, QTableWidgetItem("Any"))
        self.table.setItem(row_idx, 3, QTableWidgetItem("Any"))
        if self.prefix == 'C':
            self.table.setItem(row_idx, 4, QTableWidgetItem("Ceramic"))
            self.table.setItem(row_idx, 5, QTableWidgetItem("0603"))
        else:
            self.table.setItem(row_idx, 4, QTableWidgetItem("0603"))
            
        # Ensure all columns have basic text items to prevent alignment or lookup crashes
        for c in range(self.table.columnCount()):
            if not self.table.item(row_idx, c):
                self.table.setItem(row_idx, c, QTableWidgetItem(""))
            self.table.item(row_idx, c).setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            
        self.table.blockSignals(False)
        self.table.selectRow(row_idx)

    def delete_selected_rows(self):
        selected_ranges = self.table.selectedRanges()
        if not selected_ranges: return
        rows_to_delete = set()
        for r_range in selected_ranges:
            for r in range(r_range.topRow(), r_range.bottomRow() + 1): rows_to_delete.add(r)
        for r in sorted(list(rows_to_delete), reverse=True):
            self.table.removeRow(r)

    def move_row_up(self):
        row = self.table.currentRow()
        if row > 0: self.swap_rows(row, row - 1); self.table.setCurrentCell(row - 1, self.table.currentColumn())

    def move_row_down(self):
        row = self.table.currentRow()
        if row < self.table.rowCount() - 1: self.swap_rows(row, row + 1); self.table.setCurrentCell(row + 1, self.table.currentColumn())

    def swap_rows(self, row1, row2):
        self.table.blockSignals(True)
        for col in range(self.table.columnCount()):
            item1 = self.table.takeItem(row1, col)
            item2 = self.table.takeItem(row2, col)
            self.table.setItem(row1, col, item2)
            self.table.setItem(row2, col, item1)
            
            w1 = self.table.cellWidget(row1, col)
            w2 = self.table.cellWidget(row2, col)
            if w1 or w2:
                self.table.removeCellWidget(row1, col)
                self.table.removeCellWidget(row2, col)
                if w1: self.table.setCellWidget(row2, col, w1)
                if w2: self.table.setCellWidget(row1, col, w2)
        self.table.blockSignals(False)

    def generate_context_menu(self, pos):
        menu = QMenu()
        a_add = menu.addAction("Add Row")
        a_del = menu.addAction("Delete Selected Row(s)")
        menu.addSeparator()
        a_up = menu.addAction("Move Row Up")
        a_dn = menu.addAction("Move Row Down")
        action = menu.exec(self.table.viewport().mapToGlobal(pos))
        if action == a_add: self.add_row()
        elif action == a_del: self.delete_selected_rows()
        elif action == a_up: self.move_row_up()
        elif action == a_dn: self.move_row_down()