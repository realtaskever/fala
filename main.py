# main.py
import sys
import os
from PyQt6.QtWidgets import QApplication, QWidget, QTabWidget, QVBoxLayout
from PyQt6.QtGui import QIcon, QCloseEvent

import app_global_data
from image_module import ImageTab
from gif_module import GifTab

try:
    
    import ctypes
    myappid = 'mycompany.customlogo.ultimate.1.0'
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(myappid)
except:
    pass

class SettingsWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Custom Logo 11.0 — Architecture God")
        self.setFixedSize(460, 620)
        
        if os.path.exists("icon.ico"):
            self.setWindowIcon(QIcon("icon.ico"))
        
        self.tabs = QTabWidget()
        self.tabs.addTab(ImageTab(), "Картинки (Стикеры)")
        self.tabs.addTab(GifTab(), "Гиф-Будильник 🎬")
        
        main_layout = QVBoxLayout()
        main_layout.addWidget(self.tabs)
        self.setLayout(main_layout)

    def closeEvent(self, event: QCloseEvent):
        for timer in list(app_global_data.gif_active_alarms.values()): timer.stop()
        for overlays in app_global_data.image_groups.values():
            if overlays and overlays[0]: overlays[0].close()
        event.accept()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    settings = SettingsWindow()
    settings.show()
    sys.exit(app.exec())