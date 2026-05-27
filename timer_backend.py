# timer_backend.py
from PyQt6.QtCore import QTime, QTimer
import os
import app_global_data

# ==================== ТАЙМЕРЫ ДЛЯ КАРТИНОК ====================
def setup_image_timer(overlay, interval_ms):
    """Настройка интервального таймера для картинок"""
    overlay.cycle_timer.timeout.connect(overlay.fade_in)
    overlay.cycle_timer.start(interval_ms)
    overlay.fade_in()

def setup_image_clock(overlay, target_time):
    """Настройка будильника по часам для картинок"""
    now = QTime.currentTime()
    secs_to_target = now.secsTo(target_time)
    if secs_to_target <= 0:
        secs_to_target += 24 * 3600
    
    overlay.cycle_timer.setSingleShot(True)
    overlay.cycle_timer.timeout.connect(overlay.fade_in_clock_mode)
    overlay.cycle_timer.start(secs_to_target * 1000)


# ==================== ТАЙМЕРЫ ДЛЯ GIF-БУДИЛЬНИКОВ ====================
def start_gif_timer(v_path, interval_minutes, is_loop, spawn_func, remove_callback):
    import uuid
    from PyQt6.QtCore import QTimer
    import app_global_data
    
    alarm_id = f"GIF_Timer_{str(uuid.uuid4())[:8]} ({interval_minutes} мин)"
    interval_ms = int(interval_minutes * 60 * 1000)
    
    windows_list = []
    timer = QTimer()
    
    def on_timeout():
        # ЕСЛИ включен бесконечный повтор, перед спавном новой гифки
        # очищаем старые окна этого будильника, чтобы не перегружать процессор
        if is_loop and windows_list:
            for old_win in list(windows_list):
                try:
                    old_win.close()
                    old_win.deleteLater()
                except:
                    pass
            windows_list.clear()
            
        # Спавним гифку
        spawn_func(windows_list)
        
        # Если повтор ВЫКЛЮЧЕН, то таймер одноразовый — останавливаем его
        if not is_loop:
            timer.stop()
            
    timer.timeout.connect(on_timeout)
    timer.start(interval_ms)
    
    # Сразу запускаем первый раз
    on_timeout()
    
    app_global_data.gif_active_alarms[alarm_id] = (windows_list, timer)
    
def start_gif_clock(v_path, target_time, trigger_func, remove_func):
    """Рассчитывает точное время запуска по часам для GIF"""
    alarm_key = f"{os.path.basename(v_path)} (Время: {target_time.toString('HH:mm')})"
    if alarm_key in app_global_data.gif_active_alarms: 
        return None
        
    v_timer = QTimer()
    now = QTime.currentTime()
    secs_to_target = now.secsTo(target_time)
    if secs_to_target <= 0:
        secs_to_target += 24 * 60 * 60 
        
    windows_list = []
    
    def fire():
        trigger_func(windows_list)
        
    v_timer.setSingleShot(True)
    v_timer.timeout.connect(fire)
    v_timer.timeout.connect(lambda: remove_func(alarm_key))
    v_timer.start(secs_to_target * 1000)
    
    app_global_data.gif_active_alarms[alarm_key] = [windows_list, v_timer]
    return alarm_key