import sys
import os
from PyQt6.QtWidgets import (
    QApplication, QWidget, QLabel, QPushButton, QListWidget, QListWidgetItem,
    QLineEdit, QFileDialog, QSpinBox, QDoubleSpinBox, QVBoxLayout, QHBoxLayout, QCheckBox, QTabWidget
)
from PyQt6.QtCore import Qt, QTimer, QPoint, QSize
from PyQt6.QtGui import QPixmap, QWheelEvent, QKeyEvent, QCloseEvent, QMovie, QIcon  # <-- Добавили QIcon

# Маскарад для панели задач Windows (чтобы не группировалось с Python)
try:
    import ctypes
    myappid = 'mycompany.customlogo.subversion.1.0'
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(myappid)
except:
    pass

# Глобальные структуры данных
image_groups = {}
gif_active_alarms = {} 
is_globally_locked = False
current_gif_setup_window = None  

# ==================== БЛОК КАРТИНОК (СТИКЕРЫ) ====================
class OverlayWindow(QLabel):
    def __init__(self, image_path, group_key, show_ms, interval_ms, always_on, scale=1.0, is_flipped=False):
        super().__init__()
        self.setWindowFlags(Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        
        self.image_path = image_path
        self.group_key = group_key
        self.show_ms = show_ms
        self.interval_ms = interval_ms
        self.always_on = always_on
        self.scale_factor = scale
        self.is_flipped = is_flipped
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
        self.cycle_timer.timeout.connect(self.fade_in)
        
        if not self.always_on:
            self.cycle_timer.start(interval_ms)
            self.fade_in()
        else:
            self.show()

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
        step = 0.03 if event.angleDelta().y() > 0 else -0.03
        self.scale_factor += step
        self.update_image(smooth=False)
        self.smooth_timer.start(200)

    def lock_clicks(self):
        self.setWindowFlags(Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowTransparentForInput | Qt.WindowType.Tool)
        if not self.is_hidden_by_group: self.show()

    def unlock_clicks(self):
        self.setWindowFlags(Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool)
        if not self.is_hidden_by_group: self.show()

    def fade_in(self):
        if self.is_hidden_by_group: return
        self.show()
        self.hide_timer.start(self.show_ms)


# ==================== ОКНО ДЛЯ GIF ====================
class GifOverlayWindow(QLabel):
    def __init__(self, gif_path, parent_menu, scale=1.0, is_setup_mode=True):
        super().__init__()
        self.parent_menu = parent_menu
        self.gif_path = gif_path
        self.scale_factor = scale
        self.is_setup_mode = is_setup_mode
        self.is_following_mode = True 
        
        self.space_click_count = 0 
        
        flags = Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
        if not is_setup_mode:
            flags |= Qt.WindowType.WindowTransparentForInput
            
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        
        self.movie = QMovie(gif_path)
        self.setMovie(self.movie)
        
        self.movie.jumpToFrame(0)
        self.orig_size = self.movie.currentPixmap().size()
        if self.orig_size.width() <= 0: self.orig_size = QSize(300, 300)
        
        self.update_gif_size()
        
        if not self.is_setup_mode:
            self.movie.finished.connect(self.gif_finished)
        else:
            self.follow_timer = QTimer(self)
            self.follow_timer.timeout.connect(self.follow_cursor)
            self.follow_timer.start(10)
            
        self.movie.start()
        self.show()
        
        if self.is_setup_mode:
            self.raise_()
            self.activateWindow()
            self.setFocus()

    def update_gif_size(self):
        new_w = int(self.orig_size.width() * self.scale_factor)
        new_h = int(self.orig_size.height() * self.scale_factor)
        if new_w < 10 or new_h < 10: return
        
        old_center = self.pos() + QPoint(int(self.width()/2), int(self.height()/2)) if self.width() > 0 else None
        self.movie.setScaledSize(QSize(new_w, new_h))
        self.resize(new_w, new_h)
        
        if old_center and self.is_setup_mode:
            self.move(old_center.x() - int(new_w/2), old_center.y() - int(new_h/2))

    def follow_cursor(self):
        if self.is_setup_mode and self.is_following_mode:
            cursor_pos = self.cursor().pos()
            self.move(cursor_pos.x() - int(self.width() / 2), cursor_pos.y() - int(self.height() / 2))

    def keyPressEvent(self, event: QKeyEvent):
        if self.is_setup_mode:
            if event.key() == Qt.Key.Key_Space:
                self.space_click_count += 1
                
                if self.space_click_count == 1:
                    self.is_following_mode = False
                    self.parent_menu.btn_gif_setup.setText("🔍 МАСШТАБ (Крути колесо / Нажми ENTER для сдвига)")
                    self.parent_menu.btn_gif_setup.setStyleSheet("font-weight: bold; background-color: #00BCD4; color: white; height: 35px;")
                    self.raise_()
                    self.activateWindow()
                    self.setFocus()
                elif self.space_click_count >= 2:
                    self.parent_menu.trigger_auto_save()
                    
                event.accept()
            
            elif event.key() == Qt.Key.Key_Return or event.key() == Qt.Key.Key_Enter:
                self.is_following_mode = True
                self.parent_menu.btn_gif_setup.setText("➡ СДВИГ №2 (Выстави место и нажми ПРОБЕЛ для фиксации)")
                self.parent_menu.btn_gif_setup.setStyleSheet("font-weight: bold; background-color: #E91E63; color: white; height: 35px;")
                self.raise_()
                self.activateWindow()
                self.setFocus()
                event.accept()

    def wheelEvent(self, event: QWheelEvent):
        if self.is_setup_mode and not self.is_following_mode:
            step = 0.05 if event.angleDelta().y() > 0 else -0.05
            self.scale_factor += step
            if self.scale_factor < 0.05: self.scale_factor = 0.05
            self.update_gif_size()
            event.accept()

    def gif_finished(self):
        self.movie.stop()
        self.close()
        for alarm in gif_active_alarms.values():
            if self in alarm[0]: alarm[0].remove(self)
        self.deleteLater()


# ==================== ГЛАВНОЕ ОКНО НАСТРОЕК ====================
class SettingsWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Custom Logo 8.1 — Absolute Zero-Click Focus")
        self.setFixedSize(460, 560)
        
        # УСТАНОВКА ИКОНКИ ДЛЯ ОКНА (убедись, что icon.ico лежит рядом с v2.py)
        if os.path.exists("icon.ico"):
            self.setWindowIcon(QIcon("icon.ico"))
        
        self.tabs = QTabWidget()
        self.tab_images = QWidget()
        self.tab_video = QWidget()
        self.tabs.addTab(self.tab_images, "Картинки (Стикеры)")
        self.tabs.addTab(self.tab_video, "Гиф-Будильник 🎬")
        
        # --- ИНТЕРФЕЙС КАРТИНОК ---
        self.lbl_path = QLabel("Путь к логотипу (PNG):")
        self.txt_path = QLineEdit()
        self.btn_browse = QPushButton("Обзор")
        self.chk_always = QCheckBox("Показывать постоянно")
        self.spin_show_time = QSpinBox(); self.spin_show_time.setRange(1, 3600); self.spin_show_time.setValue(5)
        self.spin_interval = QSpinBox(); self.spin_interval.setRange(2, 86400); self.spin_interval.setValue(15)
        self.btn_add = QPushButton("ЗАПУСТИТЬ ГРУППУ КАРТИНОК")
        self.btn_add.setStyleSheet("font-weight: bold; background-color: #2196F3; color: white; height: 30px;")
        self.list_widget = QListWidget()
        self.btn_toggle_visible = QPushButton("Скрыть / Показать")
        self.btn_delete = QPushButton("Удалить группу")
        self.btn_delete.setStyleSheet("background-color: #f44336; color: white;")
        self.btn_lock_toggle = QPushButton("ЗАБЛОКИРОВАТЬ ДЛЯ ИГРЫ/РАБОТЫ")
        self.btn_lock_toggle.setStyleSheet("font-weight: bold; background-color: #FF9800; color: white; height: 40px;")

        img_layout = QVBoxLayout()
        fl = QHBoxLayout(); fl.addWidget(self.txt_path); fl.addWidget(self.btn_browse); img_layout.addWidget(self.lbl_path); img_layout.addLayout(fl)
        img_layout.addWidget(self.chk_always)
        tl = QHBoxLayout(); tl.addWidget(QLabel("Показывать (сек):")); tl.addWidget(self.spin_show_time); tl.addWidget(QLabel("Интервал (сек):")); tl.addWidget(self.spin_interval); img_layout.addLayout(tl)
        img_layout.addWidget(self.btn_add); img_layout.addWidget(QLabel("Список активных групп картинок:")); img_layout.addWidget(self.list_widget)
        ll = QHBoxLayout(); ll.addWidget(self.btn_toggle_visible); ll.addWidget(self.btn_delete); img_layout.addLayout(ll)
        img_layout.addSpacing(5); img_layout.addWidget(self.btn_lock_toggle)
        self.tab_images.setLayout(img_layout)

        # --- ИНТЕРФЕЙС ГИФ-БУДИЛЬНИКА ---
        self.lbl_v_path = QLabel("Выберите анимацию (.gif):")
        self.txt_v_path = QLineEdit()
        self.btn_v_browse = QPushButton("Обзор")
        
        self.lbl_v_interval = QLabel("Интервал запуска (минут):")
        self.spin_v_interval = QDoubleSpinBox()
        self.spin_v_interval.setRange(0.01, 1440.0); self.spin_v_interval.setSingleStep(0.1); self.spin_v_interval.setValue(0.1)
        
        self.chk_v_loop = QCheckBox("Повторять бесконечно по таймеру")
        self.chk_v_loop.setChecked(True)
        
        self.btn_gif_setup = QPushButton("1. НАСТРОИТЬ ПОЗИЦИЮ НА ЭКРАНЕ")
        self.btn_gif_setup.setStyleSheet("font-weight: bold; background-color: #9C27B0; color: white; height: 35px;")
        
        self.gif_list_widget = QListWidget()
        self.btn_gif_delete = QPushButton("Удалить выбранную GIF из списка")
        self.btn_gif_delete.setStyleSheet("background-color: #f44336; color: white; height: 30px;")

        self.saved_gif_x = 100
        self.saved_gif_y = 100
        self.saved_gif_scale = 1.0

        vid_layout = QVBoxLayout()
        vl = QHBoxLayout(); vl.addWidget(self.txt_v_path); vl.addWidget(self.btn_v_browse); vid_layout.addWidget(self.lbl_v_path); vid_layout.addLayout(vl)
        v_time_layout = QHBoxLayout(); v_time_layout.addWidget(self.lbl_v_interval); v_time_layout.addWidget(self.spin_v_interval); v_time_layout.addWidget(self.chk_v_loop); vid_layout.addLayout(v_time_layout)
        
        vid_layout.addWidget(self.btn_gif_setup)
        vid_layout.addWidget(QLabel("Список работающих GIF-будильников:"))
        vid_layout.addWidget(self.gif_list_widget)
        vid_layout.addWidget(self.btn_gif_delete)
        self.tab_video.setLayout(vid_layout)

        main_layout = QVBoxLayout(); main_layout.addWidget(self.tabs); self.setLayout(main_layout)
        
        self.btn_browse.clicked.connect(self.browse_image)
        self.btn_add.clicked.connect(self.create_group)
        self.btn_toggle_visible.clicked.connect(self.toggle_group_visibility)
        self.btn_delete.clicked.connect(self.delete_group)
        self.btn_lock_toggle.clicked.connect(self.toggle_lock_state)
        self.chk_always.stateChanged.connect(self.toggle_mode)
        
        self.btn_v_browse.clicked.connect(self.browse_gif)
        self.btn_gif_setup.clicked.connect(self.setup_gif_position)
        self.btn_gif_delete.clicked.connect(self.delete_gif_alarm)

    def toggle_mode(self):
        is_always = self.chk_always.isChecked()
        self.spin_show_time.setDisabled(is_always); self.spin_interval.setDisabled(is_always)

    def browse_image(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Выберите логотип", "", "Изображения (*.png *.jpg *.jpeg)")
        if file_path: self.txt_path.setText(file_path)

    def create_group(self):
        image_path = self.txt_path.text()
        if not image_path or not os.path.exists(image_path): return
        group_key = os.path.basename(image_path)
        if group_key in image_groups: return
        show_ms = self.spin_show_time.value() * 1000
        interval_ms = self.spin_interval.value() * 1000
        always_on = self.chk_always.isChecked()
        first_overlay = OverlayWindow(image_path, group_key, show_ms, interval_ms, always_on)
        image_groups[group_key] = [first_overlay]
        self.refresh_list_view()

    def refresh_list_view(self):
        self.list_widget.clear()
        for group_key, overlays in list(image_groups.items()):
            if not overlays: continue
            is_hidden = overlays[0].is_hidden_by_group
            status = f" {group_key} (Активно)" if not is_hidden else f" {group_key} [СКРЫТА]"
            item = QListWidgetItem(status)
            if is_hidden: item.setForeground(Qt.GlobalColor.gray)
            self.list_widget.addItem(item)

    def toggle_group_visibility(self):
        row = self.list_widget.currentRow()
        if row < 0: return
        group_key = list(image_groups.keys())[row]
        for ov in image_groups[group_key]:
            ov.is_hidden_by_group = not ov.is_hidden_by_group
            ov.hide() if ov.is_hidden_by_group else ov.show()
        self.refresh_list_view()

    def delete_group(self):
        row = self.list_widget.currentRow()
        if row < 0: return
        group_key = list(image_groups.keys())[row]
        for ov in image_groups.pop(group_key): ov.close()
        self.refresh_list_view()

    def toggle_lock_state(self):
        global is_globally_locked
        is_globally_locked = not is_globally_locked
        if is_globally_locked:
            for overlays in image_groups.values():
                for ov in overlays: ov.lock_clicks()
            self.btn_lock_toggle.setText("РАЗБЛОКИРОВАТЬ ДЛЯ НАСТРОЙКИ")
            self.btn_lock_toggle.setStyleSheet("font-weight: bold; background-color: #4CAF50; color: white; height: 40px;")
        else:
            for overlays in image_groups.values():
                for ov in overlays: ov.unlock_clicks()
            self.btn_lock_toggle.setText("ЗАБЛОКИРОВАТЬ ДЛЯ ИГРЫ/РАБОТЫ")
            self.btn_lock_toggle.setStyleSheet("font-weight: bold; background-color: #FF9800; color: white; height: 40px;")

    # --- ФУНКЦИИ ГИФ-БУДИЛЬНИКА ---
    def browse_gif(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Выберите GIF анимацию", "", "Анимации (*.gif)")
        if file_path: self.txt_v_path.setText(file_path)

    def setup_gif_position(self):
        global current_gif_setup_window
        g_path = self.txt_v_path.text()
        if not g_path or not os.path.exists(g_path): return
        
        if current_gif_setup_window:
            current_gif_setup_window.close()
            
        current_gif_setup_window = GifOverlayWindow(g_path, self, scale=1.0, is_setup_mode=True)
        
        self.btn_gif_setup.setText("➡ ПЕРЕМЕЩЕНИЕ (Нажми ПРОБЕЛ, чтобы остановить)")
        self.btn_gif_setup.setStyleSheet("font-weight: bold; background-color: #9C27B0; color: white; height: 35px;")

    def trigger_auto_save(self):
        global current_gif_setup_window
        if not current_gif_setup_window: return
        
        self.saved_gif_x = current_gif_setup_window.x()
        self.saved_gif_y = current_gif_setup_window.y()
        self.saved_gif_scale = current_gif_setup_window.scale_factor
        v_path = current_gif_setup_window.gif_path
        
        current_gif_setup_window.close()
        current_gif_setup_window = None
        
        alarm_key = f"{os.path.basename(v_path)} ({self.spin_v_interval.value()} мин)"
        if alarm_key in gif_active_alarms: return 
        
        interval_ms = int(self.spin_v_interval.value() * 60 * 1000)
        windows_list = []
        
        def trigger_gif():
            working_gif = GifOverlayWindow(v_path, self, scale=self.saved_gif_scale, is_setup_mode=False)
            working_gif.move(self.saved_gif_x, self.saved_gif_y)
            windows_list.append(working_gif)

        v_timer = QTimer(self)
        
        if self.chk_v_loop.isChecked():
            v_timer.timeout.connect(trigger_gif)
            v_timer.start(interval_ms)
        else:
            v_timer.setSingleShot(True)
            v_timer.timeout.connect(trigger_gif)
            v_timer.timeout.connect(lambda: self.remove_alarm_by_key(alarm_key))
            v_timer.start(interval_ms)
            
        gif_active_alarms[alarm_key] = [windows_list, v_timer]
        self.refresh_gif_list_view()
        
        self.btn_gif_setup.setText("1. НАСТРОИТЬ ПОЗИЦИЮ НА ЭКРАНЕ")
        self.btn_gif_setup.setStyleSheet("font-weight: bold; background-color: #9C27B0; color: white; height: 35px;")

    def refresh_gif_list_view(self):
        self.gif_list_widget.clear()
        for alarm_key in gif_active_alarms.keys():
            self.gif_list_widget.addItem(QListWidgetItem(f"⏰ {alarm_key}"))

    def delete_gif_alarm(self):
        row = self.gif_list_widget.currentRow()
        if row < 0: return
        alarm_key = list(gif_active_alarms.keys())[row]
        self.remove_alarm_by_key(alarm_key)

    def remove_alarm_by_key(self, key):
        if key in gif_active_alarms:
            windows, timer = gif_active_alarms.pop(key)
            timer.stop()
            for win in windows:
                try: win.close()
                except: pass
            self.refresh_gif_list_view()

    def closeEvent(self, event: QCloseEvent):
        global current_gif_setup_window
        if current_gif_setup_window: current_gif_setup_window.close()
        for alarm_key in list(gif_active_alarms.keys()):
            self.remove_alarm_by_key(alarm_key)
        for overlays in image_groups.values():
            for ov in overlays: ov.close()
        image_groups.clear()
        event.accept()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    settings = SettingsWindow()
    settings.show()
    sys.exit(app.exec())