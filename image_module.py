# image_module.py
import os
from PyQt6.QtWidgets import (
    QWidget, QLabel, QPushButton, QListWidget, QListWidgetItem,
    QLineEdit, QFileDialog, QSpinBox, QVBoxLayout, QHBoxLayout, 
    QCheckBox, QRadioButton, QTimeEdit
)
from PyQt6.QtCore import Qt, QTimer, QPoint, QTime
from PyQt6.QtGui import QPixmap, QWheelEvent
import app_global_data
import timer_backend

class OverlayWindow(QLabel):
    def __init__(self, image_path, group_key, show_ms, interval_ms, always_on, is_clock_mode=False, target_time=None):
        super().__init__()
        self.setWindowFlags(Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        
        self.image_path = image_path
        self.group_key = group_key
        self.show_ms = show_ms
        self.always_on = always_on
        self.scale_factor = 1.0
        self.is_hidden_by_group = False
        
        self.drag_start_pos = QPoint()
        self.pix = QPixmap(image_path)
        
        self.smooth_timer = QTimer()
        self.smooth_timer.setSingleShot(True)
        self.smooth_timer.timeout.connect(self.apply_smooth_rescale)
        self.update_image(smooth=True)
        
        self.hide_timer = QTimer()
        self.hide_timer.timeout.connect(self.hide)
        self.hide_timer.setSingleShot(True)
        
        self.cycle_timer = QTimer()
        
        if self.always_on:
            self.show()
        elif is_clock_mode:
            timer_backend.setup_image_clock(self, target_time)
            self.show()
            QTimer.singleShot(10000, self.hide_after_setup)
        else:
            timer_backend.setup_image_timer(self, interval_ms)

    def hide_after_setup(self):
        if self.cycle_timer.isActive(): self.hide()

    def update_image(self, smooth=False):
        if self.pix.isNull(): return
        new_width = int(self.pix.width() * self.scale_factor)
        new_height = int(self.pix.height() * self.scale_factor)
        if new_width < 5 or new_height < 5: return
        
        mode = Qt.TransformationMode.SmoothTransformation if smooth else Qt.TransformationMode.FastTransformation
        scaled = self.pix.scaled(new_width, new_height, Qt.AspectRatioMode.KeepAspectRatio, mode)
        self.setPixmap(scaled)
        self.resize(scaled.width(), scaled.height())

    def apply_smooth_rescale(self): self.update_image(smooth=True)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton: self.drag_start_pos = event.pos()

    def mouseMoveEvent(self, event):
        if event.buttons() == Qt.MouseButton.LeftButton: self.move(self.pos() + event.pos() - self.drag_start_pos)

    def wheelEvent(self, event: QWheelEvent):
        step = 0.04 if event.angleDelta().y() > 0 else -0.04
        self.scale_factor += step
        if self.scale_factor < 0.05: self.scale_factor = 0.05
        self.update_image(smooth=False)
        self.smooth_timer.start(150)

    def lock_clicks(self):
        self.setWindowFlags(Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowTransparentForInput | Qt.WindowType.Tool)
        if not self.is_hidden_by_group: self.show()

    def unlock_clicks(self):
        self.setWindowFlags(Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool)
        if not self.is_hidden_by_group: self.show()

    def fade_in(self):
        if self.is_hidden_by_group: return
        self.show()
        if not self.always_on: self.hide_timer.start(self.show_ms)

class ImageTab(QWidget):
    def __init__(self):
        super().__init__()
        self.lbl_path = QLabel("Путь к логотипу (PNG):")
        self.txt_path = QLineEdit()
        self.btn_browse = QPushButton("Обзор")
        self.chk_always = QCheckBox("Показывать постоянно")
        
        self.rad_img_timer = QRadioButton("По интервалу:")
        self.rad_img_clock = QRadioButton("По часам:")
        self.rad_img_timer.setChecked(True)
        
        self.spin_show_time = QSpinBox(); self.spin_show_time.setRange(1, 3600); self.spin_show_time.setValue(5)
        self.spin_interval = QSpinBox(); self.spin_interval.setRange(2, 86400); self.spin_interval.setValue(15)
        
        self.time_img_clock = QTimeEdit()
        self.time_img_clock.setTime(QTime.currentTime().addSecs(60))
        self.time_img_clock.setDisabled(True)

        self.btn_add = QPushButton("ЗАПУСТИТЬ ГРУППУ КАРТИНОК")
        self.btn_add.setStyleSheet("font-weight: bold; background-color: #2196F3; color: white; height: 35px;")
        self.list_widget = QListWidget()
        self.btn_toggle_visible = QPushButton("Скрыть / Показать")
        self.btn_delete = QPushButton("Удалить группу")
        self.btn_delete.setStyleSheet("background-color: #f44336; color: white;")
        self.btn_lock_toggle = QPushButton("ЗАБЛОКИРОВАТЬ ДЛЯ ИГРЫ/РАБОТЫ")
        self.btn_lock_toggle.setStyleSheet("font-weight: bold; background-color: #FF9800; color: white; height: 40px;")

        img_layout = QVBoxLayout()
        fl = QHBoxLayout(); fl.addWidget(self.txt_path); fl.addWidget(self.btn_browse); img_layout.addWidget(self.lbl_path); img_layout.addLayout(fl)
        img_layout.addWidget(self.chk_always)
        
        img_time_box = QVBoxLayout()
        lay_show = QHBoxLayout(); lay_show.addWidget(QLabel("Показывать (сек):")); lay_show.addWidget(self.spin_show_time); img_time_box.addLayout(lay_show)
        lay_t = QHBoxLayout(); lay_t.addWidget(self.rad_img_timer); lay_t.addWidget(self.spin_interval); lay_t.addWidget(QLabel("сек.")); img_time_box.addLayout(lay_t)
        lay_c = QHBoxLayout(); lay_c.addWidget(self.rad_img_clock); lay_c.addWidget(self.time_img_clock); img_time_box.addLayout(lay_c)
        img_layout.addLayout(img_time_box)
        
        img_layout.addWidget(self.btn_add); img_layout.addWidget(QLabel("Список активных картинок:")); img_layout.addWidget(self.list_widget)
        ll = QHBoxLayout(); ll.addWidget(self.btn_toggle_visible); ll.addWidget(self.btn_delete); img_layout.addLayout(ll)
        img_layout.addSpacing(5); img_layout.addWidget(self.btn_lock_toggle)
        self.setLayout(img_layout)

        self.btn_browse.clicked.connect(self.browse_image)
        self.btn_add.clicked.connect(self.create_group)
        self.btn_toggle_visible.clicked.connect(self.toggle_group_visibility)
        self.btn_delete.clicked.connect(self.delete_group)
        self.btn_lock_toggle.clicked.connect(self.toggle_lock_state)
        self.chk_always.stateChanged.connect(self.toggle_mode)
        self.rad_img_timer.toggled.connect(self.switch_img_time_mode)
        self.rad_img_clock.toggled.connect(self.switch_img_time_mode)

    def switch_img_time_mode(self):
        is_timer = self.rad_img_timer.isChecked()
        self.spin_interval.setEnabled(is_timer)
        self.time_img_clock.setDisabled(is_timer)

    def toggle_mode(self):
        is_always = self.chk_always.isChecked()
        self.spin_show_time.setDisabled(is_always); self.spin_interval.setDisabled(is_always or self.rad_img_clock.isChecked())
        self.rad_img_timer.setDisabled(is_always); self.rad_img_clock.setDisabled(is_always)
        self.time_img_clock.setDisabled(is_always or self.rad_img_timer.isChecked())

    def browse_image(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Выберите логотип", "", "Изображения (*.png *.jpg *.jpeg)")
        if file_path: self.txt_path.setText(file_path)

    def create_group(self):
        image_path = self.txt_path.text()
        if not image_path or not os.path.exists(image_path): return
        
        always_on = self.chk_always.isChecked()
        is_clock_mode = self.rad_img_clock.isChecked() and not always_on
        target_clock = self.time_img_clock.time()
        
        if always_on: group_key = f"{os.path.basename(image_path)} (Всегда)"
        elif is_clock_mode: group_key = f"{os.path.basename(image_path)} (Часы: {target_clock.toString('HH:mm')})"
        else: group_key = f"{os.path.basename(image_path)} (Интервал: {self.spin_interval.value()}с)"
            
        if group_key in app_global_data.image_groups: return
        
        show_ms = self.spin_show_time.value() * 1000
        interval_ms = self.spin_interval.value() * 1000
        
        overlay = OverlayWindow(image_path, group_key, show_ms, interval_ms, always_on, is_clock_mode, target_clock)
        app_global_data.image_groups[group_key] = [overlay]
        self.refresh_list_view()

    def refresh_list_view(self):
        self.list_widget.clear()
        for group_key, overlays in list(app_global_data.image_groups.items()):
            if not overlays or not overlays[0]: continue
            is_hidden = overlays[0].is_hidden_by_group
            status = f" 🖼 {group_key}" if not is_hidden else f" 🖼 {group_key} [СКРЫТА]"
            item = QListWidgetItem(status)
            if is_hidden: item.setForeground(Qt.GlobalColor.gray)
            self.list_widget.addItem(item)

    def toggle_group_visibility(self):
        row = self.list_widget.currentRow()
        if row < 0 or row >= len(app_global_data.image_groups): return
        group_key = list(app_global_data.image_groups.keys())[row]
        if app_global_data.image_groups[group_key] and app_global_data.image_groups[group_key][0]:
            ov = app_global_data.image_groups[group_key][0]
            ov.is_hidden_by_group = not ov.is_hidden_by_group
            ov.hide() if ov.is_hidden_by_group else ov.show()
        self.refresh_list_view()

    def delete_group(self):
        row = self.list_widget.currentRow()
        if row < 0 or row >= len(app_global_data.image_groups): return
        group_key = list(app_global_data.image_groups.keys())[row]
        for ov in app_global_data.image_groups.pop(group_key):
            if ov: ov.close()
        self.refresh_list_view()

    def toggle_lock_state(self):
        app_global_data.is_globally_locked = not app_global_data.is_globally_locked
        for overlays in app_global_data.image_groups.values():
            if overlays and overlays[0]:
                if app_global_data.is_globally_locked: overlays[0].lock_clicks()
                else: overlays[0].unlock_clicks()
        self.btn_lock_toggle.setText("РАЗБЛОКИРОВАТЬ" if app_global_data.is_globally_locked else "ЗАБЛОКИРОВАТЬ ДЛЯ ИГРЫ/РАБОТЫ")