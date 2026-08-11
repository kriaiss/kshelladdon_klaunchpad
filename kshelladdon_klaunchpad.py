import os
import subprocess
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLineEdit, QScrollArea, QFrame, QPushButton, QFileIconProvider
from PyQt6.QtCore import Qt, QTimer, QSize, QFileInfo, QFileSystemWatcher, QEvent

class LaunchpadTab(QWidget):
    def __init__(self):
        super().__init__()
        self.icon_provider = QFileIconProvider()
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(20, 20, 20, 20)
        
        self.input = QLineEdit()
        self.input.setPlaceholderText("launchpad ready to search...")
        self.input.textChanged.connect(self.filter_apps)
        self.input.installEventFilter(self)
        self.layout.addWidget(self.input)
        
        self.selected_index = 0
        self.keyboard_nav_active = False
        
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setStyleSheet("background: transparent;")
        
        self.grid_wrap = QWidget()
        self.grid_layout = QVBoxLayout(self.grid_wrap)
        self.grid_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.scroll.setWidget(self.grid_wrap)
        self.layout.addWidget(self.scroll)

        self.selection_indicator = QWidget(self.grid_wrap)
        self.selection_indicator.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.selection_indicator.hide()
        self.anim = None
        
        self.watcher = QFileSystemWatcher(self)
        watch_paths = ["/Applications", os.path.expanduser("~/Applications")]
        for p in watch_paths:
            if os.path.exists(p): 
                self.watcher.addPath(p)
                
        self.update_timer = QTimer(self)
        self.update_timer.setSingleShot(True)
        self.update_timer.timeout.connect(self.load_apps)
        self.watcher.directoryChanged.connect(lambda: self.update_timer.start(1000))
        
        self.apps = []
        self.load_apps()

    def reset_search(self):
        self.input.clear()
        self.filter_apps("")

    def update_display(self):
        self.update_selection(animate=False)

    def update_selection(self, animate=True):
        QTimer.singleShot(0, lambda: self._apply_selection(animate))

    def _apply_selection(self, animate):
        try:
            import AppKit
            is_dark = AppKit.NSUserDefaults.standardUserDefaults().stringForKey_("AppleInterfaceStyle") == "Dark"
        except:
            is_dark = True
            
        btn_bg = "rgba(255, 255, 255, 10)" if is_dark else "rgba(0, 0, 0, 10)"
        selected_bg = "rgba(255, 255, 255, 25)" if is_dark else "rgba(0, 0, 0, 25)"
        
        self.selection_indicator.setStyleSheet(f"background: {selected_bg}; border-radius: 8px;")

        count = self.grid_layout.count() - 1
        target_btn = None
        
        for i in range(count):
            item = self.grid_layout.itemAt(i)
            if item and item.widget():
                btn = item.widget()
                btn.setStyleSheet(f"""
                    QPushButton {{
                        background: transparent;
                        border-radius: 8px;
                        text-align: left;
                        padding: 5px;
                    }}
                    QPushButton:hover {{
                        background: {btn_bg};
                    }}
                """)
                if i == self.selected_index:
                    target_btn = btn

        if target_btn and self.keyboard_nav_active:
            # qt layout engine is slow af
            if target_btn.width() < 150:
                QTimer.singleShot(10, lambda: self._apply_selection(animate))
                return

            self.selection_indicator.show()
            self.selection_indicator.lower()
            
            if self.anim:
                self.anim.stop()
                
            if animate and self.selection_indicator.isVisible() and self.selection_indicator.geometry().width() > 0:
                from PyQt6.QtCore import QPropertyAnimation, QEasingCurve
                self.anim = QPropertyAnimation(self.selection_indicator, b"geometry")
                self.anim.setDuration(120)
                self.anim.setEasingCurve(QEasingCurve.Type.OutCubic)
                self.anim.setStartValue(self.selection_indicator.geometry())
                self.anim.setEndValue(target_btn.geometry())
                self.anim.start()
            else:
                self.selection_indicator.setGeometry(target_btn.geometry())
                
            self.scroll.ensureWidgetVisible(target_btn)
        else:
            self.selection_indicator.hide()

    def load_apps(self):
        self.apps = []
        search_paths = ["/Applications", "/System/Applications", os.path.expanduser("~/Applications")]
        for base_path in search_paths:
            if not os.path.exists(base_path): 
                continue
            try:
                for item in os.listdir(base_path):
                    if item.startswith("."): continue
                    full_path = os.path.join(base_path, item)
                    fi = QFileInfo(full_path)
                    
                    if item.endswith(".app"):
                        self.apps.append({"name": item.replace(".app", ""), "path": full_path})
                    elif fi.isShortcut() or fi.isSymLink():
                        name = item
                        if name.endswith(".alias"): name = name[:-6]
                        self.apps.append({"name": name, "path": full_path})
                    elif os.path.isdir(full_path):
                        try:
                            for sub_item in os.listdir(full_path):
                                if sub_item.startswith("."): continue
                                sub_path = os.path.join(full_path, sub_item)
                                sub_fi = QFileInfo(sub_path)
                                if sub_item.endswith(".app"):
                                    self.apps.append({"name": sub_item.replace(".app", ""), "path": sub_path})
                                elif sub_fi.isShortcut() or sub_fi.isSymLink():
                                    name = sub_item
                                    if name.endswith(".alias"): name = name[:-6]
                                    self.apps.append({"name": name, "path": sub_path})
                        except: 
                            continue
            except: 
                continue
                
        seen = set()
        self.apps = [x for x in self.apps if not (x['path'] in seen or seen.add(x['path']))]
        self.apps.sort(key=lambda x: x['name'].lower())
        self.refresh_list(self.apps)
        self.update_display()

    def refresh_list(self, app_list=None):
        if app_list is None: app_list = self.apps
        self.selected_index = 0
        self.keyboard_nav_active = False
        while self.grid_layout.count():
            item = self.grid_layout.takeAt(0)
            if item.widget(): 
                item.widget().deleteLater()
                
        for app in app_list[:100]:
            btn = QPushButton(f"  {app['name']}")
            btn.setIcon(self.icon_provider.icon(QFileInfo(app['path'])))
            btn.setIconSize(QSize(28, 28))
            btn.setObjectName("LaunchBtn")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda checked, p=app['path']: self.launch(p))
            self.grid_layout.addWidget(btn)
        self.grid_layout.addStretch()
        self.update_display()

    def filter_apps(self, text):
        query = text.lower().strip()
        self.refresh_list([a for a in self.apps if query in a['name'].lower()])

    def eventFilter(self, obj, event):
        if obj == self.input and event.type() == QEvent.Type.KeyPress:
            count = self.grid_layout.count() - 1
            if count > 0:
                if event.key() == Qt.Key.Key_Up:
                    self.keyboard_nav_active = True
                    self.selected_index = max(0, self.selected_index - 1)
                    self.update_selection(animate=True)
                    return True
                elif event.key() == Qt.Key.Key_Down:
                    self.keyboard_nav_active = True
                    self.selected_index = min(count - 1, self.selected_index + 1)
                    self.update_selection(animate=True)
                    return True
                elif event.key() == Qt.Key.Key_Return:
                    item = self.grid_layout.itemAt(self.selected_index)
                    if item and item.widget():
                        item.widget().click()
                        return True
        return super().eventFilter(obj, event)

    def launch(self, path):
        win = self.window()
        if win and hasattr(win, 'ktools'):
            win.ktools.skip_focus_restore = True
            
        subprocess.Popen(["open", path])
        
        if win:
            if hasattr(win, 'ktools'):
                win.ktools.toggle_plugin("kshell")
            elif hasattr(win, 'hide_anim'):
                win.hide_anim()
            else:
                win.hide()
    
    def cleanup(self):
        try:
            self.watcher.removePaths(self.watcher.directories())
            self.update_timer.stop()
        except:
            pass


class Plugin:
    def __init__(self, ktools):
        self.ktools = ktools
        self.name = "kshelladdon_launchpad"
        self.widget = None
        QTimer.singleShot(200, self.register)

    def get_actions(self):
        return []
        
    def update_theme(self):
        pass

    def unload(self):
        if self.widget:
            try:
                self.widget.cleanup()
            except Exception: 
                pass
                
            kshell_plugin = self.ktools.plugins.get("kshell")
            if kshell_plugin and hasattr(kshell_plugin, "shell") and kshell_plugin.shell:
                kshell_plugin.shell.unregister_tab("launchpad")
                
            try:
                self.widget.deleteLater()
            except Exception:
                pass
            self.widget = None

    def register(self):
        kshell_plugin = self.ktools.plugins.get("kshell")
        if kshell_plugin and hasattr(kshell_plugin, "shell") and kshell_plugin.shell:
            self.widget = LaunchpadTab()
            kshell_plugin.shell.register_tab("launchpad", "launchpad", self.widget)