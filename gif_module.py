# gif_module.py
import os
from PyQt6.QtWidgets import (
    QWidget, QLabel, QPushButton, QListWidget, QListWidgetItem, QLineEdit, QFileDialog, 
    QDoubleSpinBox, QVBoxLayout, QHBoxLayout, QCheckBox, QRadioButton, QTimeEdit, QButtonGroup
)
from PyQt6.QtCore import Qt, QTimer, QSize, QPoint, QTime
from PyQt6.QtGui import QMovie, QKeyEvent, QWheelEvent, QMouseEvent
import app_global_data
import timer_backend

class GifOverlayWindow(QLabel):
    def __init__(self, gif_path, parent_menu, scale=1.0, is_setup_mode=True):
        super().__init__()
        self.parent_menu = parent_menu
        self.gif_path = gif_path
        self.scale_factor = scale
        self.is_setup_mode = is_setup_mode
        self.is_following_mode = True 
        
        flags = Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
        if not is_setup_mode:
            flags |= Qt.WindowType.WindowTransparentForInput
            
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        
        self.setMouseTracking(True)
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
            self.force_focus()

    def force_focus(self):
        self.raise_()
        self.activateWindow()
        self.setFocus()

    def enterEvent(self, event):
        if self.is_setup_mode:
            self.force_focus()
        super().enterEvent(event)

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

    def mousePressEvent(self, event: QMouseEvent):
        """Один клик мышкой теперь тоже просто переключает режимы, как и Пробел"""
        if self.is_setup_mode and event.button() == Qt.MouseButton.LeftButton:
            self.toggle_mode()
            event.accept()

    def keyPressEvent(self, event: QKeyEvent):
        if self.is_setup_mode:
            # ПРОБЕЛ -> Переключение режима туда-сюда
            if event.key() == Qt.Key.Key_Space:
                self.toggle_mode()
                event.accept()
                
            # ENTER -> Железобетонное сохранение
            elif event.key() in [Qt.Key.Key_Return, Qt.Key.Key_Enter]:
                self.parent_menu.trigger_auto_save()
                event.accept()

    def toggle_mode(self):
        """Переключает состояние между сдвигом и масштабом"""
        if self.is_following_mode:
            # Был сдвиг -> Включаем масштаб
            self.is_following_mode = False
            self.parent_menu.btn_gif_setup.setText("🔍 МАСШТАБ (Колесико / ПРОБЕЛ — вернуть СДВИГ / ENTER — ГОТОВО)")
            self.parent_menu.btn_gif_setup.setStyleSheet("font-weight: bold; background-color: #00BCD4; color: white; height: 35px;")
        else:
            # Был масштаб -> Включаем сдвиг обратно
            self.is_following_mode = True
            cursor_pos = self.cursor().pos()
            self.move(cursor_pos.x() - int(self.width() / 2), cursor_pos.y() - int(self.height() / 2))
            self.parent_menu.btn_gif_setup.setText("➡ ПЕРЕМЕЩЕНИЕ (ПРОБЕЛ — фиксация и масштаб / ENTER — ГОТОВО)")
            self.parent_menu.btn_gif_setup.setStyleSheet("font-weight: bold; background-color: #9C27B0; color: white; height: 35px;")
        self.force_focus()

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
        for alarm in app_global_data.gif_active_alarms.values():
            if self in alarm[0]: alarm[0].remove(self)
        self.deleteLater()


class GifTab(QWidget):
    def __init__(self):
        super().__init__()
        self.lbl_v_path = QLabel("Выберите анимацию (.gif):")
        self.txt_v_path = QLineEdit()
        self.btn_v_browse = QPushButton("Обзор")
        
        self.mode_group = QButtonGroup(self)
        self.rad_timer = QRadioButton("По таймеру (минут):")
        self.rad_clock = QRadioButton("По часам (точное время):")
        self.rad_timer.setChecked(True)
        self.mode_group.addButton(self.rad_timer)
        self.mode_group.addButton(self.rad_clock)
        
        self.spin_v_interval = QDoubleSpinBox()
        self.spin_v_interval.setRange(0.01, 1440.0); self.spin_v_interval.setSingleStep(0.1); self.spin_v_interval.setValue(0.1)
        
        self.time_v_clock = QTimeEdit()
        self.time_v_clock.setTime(QTime.currentTime().addSecs(60))
        self.time_v_clock.setDisabled(True)
        
        self.chk_v_loop = QCheckBox("Повторять бесконечно")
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
        
        mode_layout = QVBoxLayout()
        r_timer_lay = QHBoxLayout(); r_timer_lay.addWidget(self.rad_timer); r_timer_lay.addWidget(self.spin_v_interval); mode_layout.addLayout(r_timer_lay)
        r_clock_lay = QHBoxLayout(); r_clock_lay.addWidget(self.rad_clock); r_clock_lay.addWidget(self.time_v_clock); mode_layout.addLayout(r_clock_lay)
        vid_layout.addLayout(mode_layout)
        
        vid_layout.addWidget(self.chk_v_loop)
        vid_layout.addWidget(self.btn_gif_setup)
        vid_layout.addWidget(QLabel("Список работающих GIF-будильников:"))
        vid_layout.addWidget(self.gif_list_widget)
        vid_layout.addWidget(self.btn_gif_delete)
        self.setLayout(vid_layout)

        self.btn_v_browse.clicked.connect(self.browse_gif)
        self.btn_gif_setup.clicked.connect(self.setup_gif_position)
        self.btn_gif_delete.clicked.connect(self.delete_gif_alarm)
        self.rad_timer.toggled.connect(self.switch_time_mode)
        self.rad_clock.toggled.connect(self.switch_time_mode)

    def switch_time_mode(self):
        is_timer = self.rad_timer.isChecked()
        self.spin_v_interval.setEnabled(is_timer)
        self.time_v_clock.setDisabled(is_timer)
        self.chk_v_loop.setDisabled(not is_timer)

    def browse_gif(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Выберите GIF анимацию", "", "Анимации (*.gif)")
        if file_path: self.txt_v_path.setText(file_path)

    def setup_gif_position(self):
        g_path = self.txt_v_path.text()
        if not g_path or not os.path.exists(g_path): return
        
        # Если окно уже открыто — клик по фиолетовой кнопке приложения работает точно так же, как Пробел (меняет режим)
        if app_global_data.current_gif_setup_window:
            app_global_data.current_gif_setup_window.toggle_mode()
            return
            
        app_global_data.current_gif_setup_window = GifOverlayWindow(g_path, self, scale=1.0, is_setup_mode=True)
        self.btn_gif_setup.setText("➡ ПЕРЕМЕЩЕНИЕ (ПРОБЕЛ — фиксация и масштаб / ENTER — ГОТОВО)")
        self.btn_gif_setup.setStyleSheet("font-weight: bold; background-color: #9C27B0; color: white; height: 35px;")

    def trigger_auto_save(self):
        if not app_global_data.current_gif_setup_window: return
        
        self.saved_gif_x = app_global_data.current_gif_setup_window.x()
        self.saved_gif_y = app_global_data.current_gif_setup_window.y()
        self.saved_gif_scale = app_global_data.current_gif_setup_window.scale_factor
        v_path = app_global_data.current_gif_setup_window.gif_path
        
        app_global_data.current_gif_setup_window.close()
        app_global_data.current_gif_setup_window = None
        
        def spawn_working_gif(windows_list):
            working_gif = GifOverlayWindow(v_path, self, scale=self.saved_gif_scale, is_setup_mode=False)
            working_gif.move(self.saved_gif_x, self.saved_gif_y)
            windows_list.append(working_gif)

        if self.rad_timer.isChecked():
            timer_backend.start_gif_timer(
                v_path, self.spin_v_interval.value(), self.chk_v_loop.isChecked(), 
                spawn_working_gif, self.remove_alarm_by_key
            )
        else:
            timer_backend.start_gif_clock(
                v_path, self.time_v_clock.time(), 
                spawn_working_gif, self.remove_alarm_by_key
            )

        self.refresh_gif_list_view()
        self.btn_gif_setup.setText("1. НАСТРОИТЬ ПОЗИЦИЮ НА ЭКРАНЕ")
        self.btn_gif_setup.setStyleSheet("font-weight: bold; background-color: #9C27B0; color: white; height: 35px;")

    def refresh_gif_list_view(self):
        self.gif_list_widget.clear()
        for alarm_key in app_global_data.gif_active_alarms.keys():
            self.gif_list_widget.addItem(QListWidgetItem(f"⏰ {alarm_key}"))

    def delete_gif_alarm(self):
        row = self.gif_list_widget.currentRow()
        if row < 0: return
        alarm_key = list(app_global_data.gif_active_alarms.keys())[row]
        self.remove_alarm_by_key(alarm_key)

    def remove_alarm_by_key(self, key):
        if key in app_global_data.gif_active_alarms:
            windows, timer = app_global_data.gif_active_alarms.pop(key)
            timer.stop()
            for win in windows:
                try: win.close()
                except: pass
            self.refresh_gif_list_view()