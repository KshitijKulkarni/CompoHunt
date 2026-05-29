# gui.py
import os
import sys
import shutil
import tempfile
import urllib.request
import json
import uuid
from PyQt6.QtCore import Qt, QUrl, QThread, pyqtSignal
from PyQt6.QtGui import QPalette, QColor
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QTabWidget, 
    QVBoxLayout, QHBoxLayout, QSplitter, QPushButton, QLabel, QProgressDialog
)
from PyQt6.QtWebEngineWidgets import QWebEngineView

from bom_parser import load_bom_data
from components_tab import ComponentTab
from populate_bom import populate_bom_from_api

try:
    from ipc import UpdateBoardComponents
except ImportError:
    def UpdateBoardComponents(): pass

class ApiWorkerThread(QThread):
    task_finished = pyqtSignal()
    progress_updated = pyqtSignal(int, str)

    def __init__(self, input_path, output_path):
        super().__init__()
        self.input_path, self.output_path = input_path, output_path

    def run(self):
        populate_bom_from_api(self.input_path, self.output_path, progress_signal=self.progress_updated)
        self.task_finished.emit()


class PcbUpdateWorkerThread(QThread):
    update_finished = pyqtSignal()
    def run(self):
        UpdateBoardComponents()
        self.update_finished.emit()


class CompoHuntApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("CompoHunt")
        self.setGeometry(50, 50, 1300, 650)
        
        self.input_bom_file = "components.json"
        self.matched_bom_file = "matched_components.json"
        self.temp_dir = tempfile.mkdtemp(prefix="compohunt_")
        
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(2, 2, 2, 2)
        main_layout.setSpacing(0)
        
        self.left_panel = QWidget()
        left_layout = QVBoxLayout(self.left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)
        
        self.notebook = QTabWidget()
        
        active_source = self.matched_bom_file if os.path.exists(self.matched_bom_file) else self.input_bom_file
        resistors, capacitors, diodes = load_bom_data(active_source)
        
        self.r_tab = ComponentTab(resistors, 'R', self.load_datasheet)
        self.c_tab = ComponentTab(capacitors, 'C', self.load_datasheet)
        self.d_tab = ComponentTab(diodes, 'D', self.load_datasheet)
        
        for tab in [self.r_tab, self.c_tab, self.d_tab]:
            tab.populate_requested.connect(self.trigger_api_population)
            tab.update_pcb_requested.connect(self.trigger_pcb_sync)
            tab.clear_all_requested.connect(self.trigger_workspace_clear)
        
        self.notebook.addTab(self.r_tab, "R")
        self.notebook.addTab(self.c_tab, "C")
        self.notebook.addTab(self.d_tab, "D")
        left_layout.addWidget(self.notebook)
        
        self.toggle_btn = QPushButton("▶")
        self.toggle_btn.setFixedWidth(12)
        self.toggle_btn.setFixedHeight(50)
        self.toggle_btn.clicked.connect(self.toggle_panel)
        
        self.pdf_container = QWidget()
        pdf_container_layout = QVBoxLayout(self.pdf_container)
        pdf_container_layout.setContentsMargins(0, 0, 0, 0)
        pdf_container_layout.setSpacing(0)
        
        pdf_top_bar = QWidget()
        pdf_top_bar.setFixedHeight(24) 
        pdf_top_bar.setStyleSheet("background-color: #252525; border-bottom: 1px solid #3a3a3a;")
        pdf_top_bar_layout = QHBoxLayout(pdf_top_bar)
        pdf_top_bar_layout.setContentsMargins(6, 0, 6, 0)
        
        doc_label = QLabel("Datasheet Viewer")
        doc_label.setStyleSheet("font-size: 10px; font-weight: bold; color: #888888;")
        pdf_top_bar_layout.addWidget(doc_label)
        pdf_top_bar_layout.addStretch()
        
        btn_close_pdf = QPushButton("\u2716") 
        btn_close_pdf.setFixedWidth(20)
        btn_close_pdf.setFixedHeight(16)
        btn_close_pdf.setStyleSheet("QPushButton { font-size: 9px; background-color: transparent; color: #aaaaaa; border: none; } QPushButton:hover { background-color: #c0392b; color: white; }")
        btn_close_pdf.clicked.connect(self.close_pdf_viewer_pane)
        pdf_top_bar_layout.addWidget(btn_close_pdf)
        
        pdf_container_layout.addWidget(pdf_top_bar)
        self.browser = QWebEngineView()
        pdf_container_layout.addWidget(self.browser)
        
        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.addWidget(self.left_panel)
        self.splitter.addWidget(self.pdf_container)
        self.splitter.setHandleWidth(3)
        
        main_layout.addWidget(self.splitter)
        main_layout.insertWidget(1, self.toggle_btn)
        
        self.panel_is_visible = False
        self.saved_left_width = 1300
        self.pdf_container.hide()
        self.splitter.setSizes([1300, 0])
        self.apply_theme_palette()

    def toggle_panel(self):
        if self.panel_is_visible:
            self.saved_left_width = self.splitter.sizes()[0] if self.splitter.sizes()[0] > 0 else 650
            self.pdf_container.hide(); self.toggle_btn.setText("▶"); self.panel_is_visible = False
        else:
            self.pdf_container.show()
            left_size = self.saved_left_width if self.saved_left_width < self.width() else 650
            self.splitter.setSizes([left_size, self.width() - left_size])
            self.toggle_btn.setText("◀"); self.panel_is_visible = True

    def close_pdf_viewer_pane(self):
        if self.panel_is_visible: self.toggle_panel()

    def load_datasheet(self, url):
        if not self.panel_is_visible: self.toggle_panel()
        self.browser.setHtml("<div style='font-family:sans-serif; text-align:center; padding-top:20%; color:#4dc3ff; background-color:#1e1e1e; height:100%;'><h4>Streaming Document...</h4></div>")
        QApplication.processEvents()

        if url.startswith("http://") or url.startswith("https://"):
            try:
                filename = url.split("/")[-1]
                if not filename.lower().endswith(".pdf"): filename = "datasheet.pdf"
                local_path = os.path.join(self.temp_dir, filename)
                if not os.path.exists(local_path):
                    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                    with urllib.request.urlopen(req) as res, open(local_path, 'wb') as f:
                        shutil.copyfileobj(res, f)
                self.browser.setUrl(QUrl.fromLocalFile(local_path))
            except Exception as e:
                self.browser.setHtml(f"<div style='color:#e74c3c; padding:20px;'><h4>Download Failed Context</h4><p>{e}</p></div>")
        else:
            self.browser.setUrl(QUrl.fromLocalFile(os.path.abspath(url)))

    def serialize_table_to_dict_list(self, tab):
        """DYNAMIC RESOLUTION HOOK: Pulls table string cells directly by Header tracking loops."""
        components = []
        columns = [tab.table.horizontalHeaderItem(c).text() for c in range(tab.table.columnCount())]
        
        for r in range(tab.table.rowCount()):
            row_map = {}
            for c_idx, col_name in enumerate(columns):
                cell_item = tab.table.item(r, c_idx)
                row_map[col_name] = cell_item.text().strip() if cell_item else ""
            
            # Fetch or generate ID strings
            row_id = tab.data[r][-1] if r < len(tab.data) else str(uuid.uuid4())
            
            components.append({
                "id": row_id,
                "reference": row_map.get("Ref", ""),
                "value": row_map.get("Value", ""),
                "Power": row_map.get("Power", row_map.get("Voltage", "Any")),
                "Tol": row_map.get("Tol", "Any"),
                "Desired Package": row_map.get("Desired Package", "0603"),
                "Package": row_map.get("Best Matching Package", ""),
                "MPN": row_map.get("MPN", ""),
                "Capacitor Type": row_map.get("Capacitor Type", "Ceramic")
            })
        return components

    def write_ui_modifications_to_disk(self):
        """Unified table scraper that avoids array indexing drops."""
        all_components = (self.serialize_table_to_dict_list(self.r_tab) + 
                          self.serialize_table_to_dict_list(self.c_tab) + 
                          self.serialize_table_to_dict_list(self.d_tab))
        with open(self.input_bom_file, 'w', encoding='utf-8') as f:
            json.dump(all_components, f, indent=4)

    def trigger_api_population(self, prefix_source):
        self.write_ui_modifications_to_disk()

        self.progress_dialog = QProgressDialog("Initializing parameters scan pass...", None, 0, 100, self)
        self.progress_dialog.setWindowTitle("Syncing Parts Data")
        self.progress_dialog.setWindowModality(Qt.WindowModality.WindowModal)
        self.progress_dialog.setMinimumWidth(550)
        self.progress_dialog.setMinimumHeight(120)
        self.progress_dialog.setValue(0)
        self.progress_dialog.setStyleSheet("QProgressDialog { background-color:#2d2d2d; color:white; } QLabel { color:white; font-size:11px; } QProgressBar::chunk { background-color:#27ae60; }")
        self.progress_dialog.show()

        self.r_tab.btn_populate.setEnabled(False)
        self.c_tab.btn_populate.setEnabled(False)
        self.d_tab.btn_populate.setEnabled(False)

        self.worker = ApiWorkerThread(self.input_bom_file, self.matched_bom_file)
        self.worker.progress_updated.connect(lambda pct, msg: [self.progress_dialog.setValue(pct), self.progress_dialog.setLabelText(msg)])
        self.worker.task_finished.connect(self.refresh_ui_tables_post_fetch)
        self.worker.start()

    def trigger_pcb_sync(self):
        self.write_ui_modifications_to_disk()
        if os.path.exists(self.matched_bom_file):
            try: os.remove(self.matched_bom_file)
            except OSError: pass

        self.pcb_dialog = QProgressDialog("Connecting to active EDA layout framework...", None, 0, 100, self)
        self.pcb_dialog.setWindowTitle("PCB Sync Active")
        self.pcb_dialog.setWindowModality(Qt.WindowModality.WindowModal)
        self.pcb_dialog.setRange(0, 0)
        self.pcb_dialog.show()
        
        self.pcb_worker = PcbUpdateWorkerThread()
        self.pcb_worker.update_finished.connect(self.refresh_ui_after_pcb_sync)
        self.pcb_worker.start()

    def refresh_ui_after_pcb_sync(self):
        if hasattr(self, 'pcb_dialog'): self.pcb_dialog.close()
        resistors, capacitors, diodes = load_bom_data(self.input_bom_file)
        self.r_tab.populate_data(resistors)
        self.c_tab.populate_data(capacitors)
        self.d_tab.populate_data(diodes)

    def trigger_workspace_clear(self):
        if os.path.exists(self.matched_bom_file):
            try: os.remove(self.matched_bom_file)
            except OSError: pass
        if os.path.exists(self.input_bom_file):
            with open(self.input_bom_file, 'r', encoding='utf-8') as f: data = json.load(f)
            for item in data:
                item["Power"] = "Any"
                item["Tol"] = "Any"
                item["Desired Package"] = "0603"
                if "Capacitor Type" in item: item["Capacitor Type"] = "Ceramic"
                for key in ["Package", "MPN", "Link to webpage", "Link to datasheet", "Description"]:
                    if key in item: item[key] = ""
            with open(self.input_bom_file, 'w', encoding='utf-8') as f: json.dump(data, f, indent=4)
        resistors, capacitors, diodes = load_bom_data(self.input_bom_file)
        self.r_tab.populate_data(resistors)
        self.c_tab.populate_data(capacitors)
        self.d_tab.populate_data(diodes)

    def refresh_ui_tables_post_fetch(self):
        if hasattr(self, 'progress_dialog'): self.progress_dialog.close()
        resistors, capacitors, diodes = load_bom_data(self.matched_bom_file)
        self.r_tab.populate_data(resistors)
        self.c_tab.populate_data(capacitors)
        self.d_tab.populate_data(diodes)
        self.r_tab.btn_populate.setEnabled(True)
        self.c_tab.btn_populate.setEnabled(True)
        self.d_tab.btn_populate.setEnabled(True)

    closeEvent = lambda self, event: [shutil.rmtree(self.temp_dir, ignore_errors=True), event.accept()]

    def apply_theme_palette(self):
        QApplication.setStyle("Fusion")
        pal = QPalette()
        pal.setColor(QPalette.ColorRole.Window, QColor("#2d2d2d"))
        pal.setColor(QPalette.ColorRole.WindowText, Qt.GlobalColor.white)
        pal.setColor(QPalette.ColorRole.Base, QColor("#1e1e1e"))
        pal.setColor(QPalette.ColorRole.AlternateBase, QColor("#2d2d2d"))
        pal.setColor(QPalette.ColorRole.Text, Qt.GlobalColor.white)
        pal.setColor(QPalette.ColorRole.Button, QColor("#3a3a3a"))
        pal.setColor(QPalette.ColorRole.ButtonText, Qt.GlobalColor.white)
        pal.setColor(QPalette.ColorRole.Highlight, QColor("#004b76"))
        pal.setColor(QPalette.ColorRole.HighlightedText, Qt.GlobalColor.white)
        self.setPalette(pal)

if __name__ == "__main__":
    sys.argv.append("--disable-web-security")
    app = QApplication(sys.argv)
    window = CompoHuntApp()
    window.show()
    sys.exit(app.exec())