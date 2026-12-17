import os
import json
import subprocess
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QScrollArea,
    QFrame, QPushButton, QToolButton, QFileIconProvider
)
from PyQt6.QtCore import (
    Qt, QTimer, QSize, QRect, QFileInfo, QFileSystemWatcher, QEvent,
    QPropertyAnimation, QParallelAnimationGroup, QEasingCurve
)

class LaunchpadTab(QWidget):
    def __init__(self):
        super().__init__()
        self.icon_provider = QFileIconProvider()
        self.plugin_dir = os.path.dirname(os.path.abspath(__file__))
        self.config_path = os.path.join(self.plugin_dir, "klaunchpad.json")
        self.config = {}
        self._load_config()
        self.view_mode = self.config.get("view_mode", "list")

        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(20, 20, 20, 20)
        self.layout.setSpacing(12)

        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(8)

        self.input = QLineEdit()
        self.input.setPlaceholderText("launchpad ready to search...")
        self.input.textChanged.connect(self.filter_apps)
        self.input.installEventFilter(self)
        header_layout.addWidget(self.input, 1)

        self.toggle_btn = QPushButton()
        self.toggle_btn.setObjectName("LaunchpadToggleBtn")
        self.toggle_btn.setFixedSize(38, 38)
        self.toggle_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.toggle_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.toggle_btn.clicked.connect(self.toggle_view_mode)
        self._update_toggle_btn_ui()
        header_layout.addWidget(self.toggle_btn, 0)

        self.layout.addLayout(header_layout)

        self.selected_index = 0
        self.keyboard_nav_active = False
        self.buttons = []
        self.icon_cache = {}
        self.pending_icon_queue = []
        self.icon_timer = QTimer(self)
        self.icon_timer.timeout.connect(self._process_icon_batch)
        self.transition_group = None
        self._last_dark_mode = None
        self._last_view_mode_styled = None
        self._last_sel_style_key = None

        self.scroll = QScrollArea()
        self.scroll.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.scroll.setWidgetResizable(False)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setStyleSheet("background: transparent;")
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

        self.grid_wrap = QWidget()
        self.grid_wrap.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.scroll.setWidget(self.grid_wrap)
        self.layout.addWidget(self.scroll)

        self.selection_indicator = QWidget(self.grid_wrap)
        self.selection_indicator.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.selection_indicator.hide()
        self.anim = QPropertyAnimation(self.selection_indicator, b"geometry", self)
        self.anim.setDuration(120)
        self.anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._last_dark_mode = None
        self._last_view_mode_styled = None
        self._last_sel_style_key = None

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

    def _load_config(self):
        default_config = {"view_mode": "list"}
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    self.config = json.load(f)
                if "view_mode" not in self.config:
                    self.config["view_mode"] = "list"
            except Exception:
                self.config = default_config
        else:
            self.config = default_config
            self._save_config()

    def _save_config(self):
        try:
            with open(self.config_path, "w", encoding="utf-8") as f:
                json.dump(self.config, f, ensure_ascii=False, indent=4)
        except Exception as e:
            print(f"launchpad: save config error: {e}")

    def _update_toggle_btn_ui(self):
        if self.view_mode == "grid":
            self.toggle_btn.setText("☰")
            self.toggle_btn.setToolTip("switch to list view")
        else:
            self.toggle_btn.setText("⊞")
            self.toggle_btn.setToolTip("switch to grid view")

    def toggle_view_mode(self):
        new_mode = "grid" if self.view_mode == "list" else "list"
        self.set_view_mode(new_mode, animate=True)
        self.input.setFocus()

    def set_view_mode(self, mode, animate=True):
        if self.view_mode == mode and not animate:
            return
        self.view_mode = mode
        self.config["view_mode"] = mode
        self._save_config()
        self._update_toggle_btn_ui()

        if not self.buttons:
            return

        target_geos = self._calculate_geometries(len(self.buttons), mode)
        target_height = self._calculate_wrap_height(len(self.buttons), mode)
        self.grid_wrap.setFixedHeight(max(self.scroll.viewport().height(), target_height))

        if animate:
            if self.transition_group:
                if self.transition_group.state() == QParallelAnimationGroup.State.Running:
                    self.transition_group.stop()
                self.transition_group.deleteLater()
                self.transition_group = None

            self.transition_group = QParallelAnimationGroup(self)

            for i, btn in enumerate(self.buttons):
                target_rect = target_geos[i]
                if i < 20:
                    anim = QPropertyAnimation(btn, b"geometry", self)
                    anim.setDuration(220)
                    anim.setStartValue(btn.geometry())
                    anim.setEndValue(target_rect)
                    anim.setEasingCurve(QEasingCurve.Type.OutCubic)
                    self.transition_group.addAnimation(anim)
                else:
                    btn.setGeometry(target_rect)

            if self.keyboard_nav_active and 0 <= self.selected_index < len(target_geos):
                target_sel = target_geos[self.selected_index]
                sel_anim = QPropertyAnimation(self.selection_indicator, b"geometry", self)
                sel_anim.setDuration(220)
                sel_anim.setStartValue(self.selection_indicator.geometry())
                sel_anim.setEndValue(target_sel)
                sel_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
                self.transition_group.addAnimation(sel_anim)

            for btn in self.buttons:
                if mode == "grid":
                    btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
                    btn.setIconSize(QSize(42, 42))
                else:
                    btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
                    btn.setIconSize(QSize(28, 28))

            self.update_display()

            def _on_anim_finished():
                for i, btn in enumerate(self.buttons):
                    btn.setGeometry(target_geos[i])
                if self.keyboard_nav_active and 0 <= self.selected_index < len(self.buttons):
                    self.scroll.ensureWidgetVisible(self.buttons[self.selected_index])

            self.transition_group.finished.connect(_on_anim_finished)
            self.transition_group.start()
        else:
            for i, btn in enumerate(self.buttons):
                btn.setGeometry(target_geos[i])
                if mode == "grid":
                    btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
                    btn.setIconSize(QSize(42, 42))
                else:
                    btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
                    btn.setIconSize(QSize(28, 28))
            self.update_display()

    def _calculate_geometries(self, count, mode):
        geos = []
        available_w = max(680, self.scroll.viewport().width() if self.scroll.viewport().width() > 100 else 740)
        self.grid_wrap.setFixedWidth(available_w)

        if mode == "grid":
            cols = 5
            gap_x = 12
            gap_y = 12
            margin_x = 8
            content_w = available_w - 2 * margin_x
            item_w = (content_w - (cols - 1) * gap_x) // cols
            item_h = 98
            for i in range(count):
                row = i // cols
                col = i % cols
                x = margin_x + col * (item_w + gap_x)
                y = 8 + row * (item_h + gap_y)
                geos.append(QRect(x, y, item_w, item_h))
        else:
            item_x = 4
            item_w = available_w - 8
            item_h = 42
            gap_y = 4
            for i in range(count):
                y = 4 + i * (item_h + gap_y)
                geos.append(QRect(item_x, y, item_w, item_h))
        return geos

    def _calculate_wrap_height(self, count, mode):
        if mode == "grid":
            cols = 5
            gap_y = 12
            item_h = 98
            num_rows = (count + cols - 1) // cols
            return 8 + num_rows * (item_h + gap_y) + 16
        else:
            item_h = 42
            gap_y = 4
            return 4 + count * (item_h + gap_y) + 16

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.buttons and (not self.transition_group or self.transition_group.state() != QParallelAnimationGroup.State.Running):
            geos = self._calculate_geometries(len(self.buttons), self.view_mode)
            wrap_h = self._calculate_wrap_height(len(self.buttons), self.view_mode)
            self.grid_wrap.setFixedHeight(max(self.scroll.viewport().height(), wrap_h))
            for b, g in zip(self.buttons, geos):
                b.setGeometry(g)
            self.update_selection(animate=False)

    def showEvent(self, event):
        super().showEvent(event)
        QTimer.singleShot(0, self.input.setFocus)

    def mousePressEvent(self, event):
        self.input.setFocus()
        super().mousePressEvent(event)

    def reset_search(self):
        self.input.clear()
        self.filter_apps("")

    def _get_is_dark(self):
        try:
            import AppKit
            defaults = AppKit.NSUserDefaults.standardUserDefaults()
            return defaults.stringForKey_("AppleInterfaceStyle") == "Dark" if defaults else True
        except Exception:
            return True

    def update_display(self):
        is_dark = self._get_is_dark()
        if self._last_dark_mode != is_dark or self._last_view_mode_styled != self.view_mode:
            self._last_dark_mode = is_dark
            self._last_view_mode_styled = self.view_mode
            text_color = "#ffffff" if is_dark else "#000000"
            btn_hover = "rgba(255, 255, 255, 14)" if is_dark else "rgba(0, 0, 0, 10)"
            toggle_bg = "rgba(128, 128, 128, 40)"
            toggle_hover = "rgba(128, 128, 128, 70)"

            self.toggle_btn.setStyleSheet(f"""
                QPushButton#LaunchpadToggleBtn {{
                    background: {toggle_bg};
                    border-radius: 12px;
                    color: {text_color};
                    font-size: 16px;
                    font-weight: bold;
                    border: none;
                }}
                QPushButton#LaunchpadToggleBtn:hover {{
                    background: {toggle_hover};
                }}
            """)

            if self.view_mode == "grid":
                btn_style = f"""
                    QToolButton#LaunchBtn {{
                        background: transparent;
                        border-radius: 14px;
                        color: {text_color};
                        font-family: 'Menlo';
                        font-size: 11px;
                        border: none;
                        padding: 8px 4px 6px 4px;
                    }}
                    QToolButton#LaunchBtn:hover {{
                        background: {btn_hover};
                    }}
                """
            else:
                btn_style = f"""
                    QToolButton#LaunchBtn {{
                        background: transparent;
                        border-radius: 10px;
                        color: {text_color};
                        font-family: 'Menlo';
                        font-size: 13px;
                        border: none;
                        padding: 6px 12px;
                        text-align: left;
                    }}
                    QToolButton#LaunchBtn:hover {{
                        background: {btn_hover};
                    }}
                """

            self.grid_wrap.setStyleSheet(btn_style)
            self._last_sel_style_key = None

        self.update_selection(animate=False)

    def update_selection(self, animate=True):
        self._apply_selection(animate)

    def _apply_selection(self, animate):
        if self.transition_group and self.transition_group.state() == QParallelAnimationGroup.State.Running:
            return

        is_dark = self._last_dark_mode if self._last_dark_mode is not None else self._get_is_dark()
        sel_key = (is_dark, self.view_mode)
        if self._last_sel_style_key != sel_key:
            self._last_sel_style_key = sel_key
            selected_bg = "rgba(255, 255, 255, 25)" if is_dark else "rgba(0, 0, 0, 22)"
            border_radius = "14px" if self.view_mode == "grid" else "10px"
            self.selection_indicator.setStyleSheet(f"background: {selected_bg}; border-radius: {border_radius};")

        target_btn = None
        if 0 <= self.selected_index < len(self.buttons):
            target_btn = self.buttons[self.selected_index]

        if target_btn and self.keyboard_nav_active:
            was_visible = self.selection_indicator.isVisible() and self.selection_indicator.geometry().width() > 0
            self.selection_indicator.show()
            self.selection_indicator.lower()

            if self.anim.state() == QPropertyAnimation.State.Running:
                self.anim.stop()

            if animate and was_visible:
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
                    if item.startswith("."):
                        continue
                    full_path = os.path.join(base_path, item)
                    fi = QFileInfo(full_path)

                    if item.endswith(".app"):
                        self.apps.append({"name": item.replace(".app", ""), "path": full_path})
                    elif fi.isShortcut() or fi.isSymLink():
                        name = item
                        if name.endswith(".alias"):
                            name = name[:-6]
                        self.apps.append({"name": name, "path": full_path})
                    elif os.path.isdir(full_path):
                        try:
                            for sub_item in os.listdir(full_path):
                                if sub_item.startswith("."):
                                    continue
                                sub_path = os.path.join(full_path, sub_item)
                                sub_fi = QFileInfo(sub_path)
                                if sub_item.endswith(".app"):
                                    self.apps.append({"name": sub_item.replace(".app", ""), "path": sub_path})
                                elif sub_fi.isShortcut() or sub_fi.isSymLink():
                                    name = sub_item
                                    if name.endswith(".alias"):
                                        name = name[:-6]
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
        if app_list is None:
            app_list = self.apps
        self.selected_index = 0
        self.keyboard_nav_active = False

        if self.transition_group and self.transition_group.state() == QParallelAnimationGroup.State.Running:
            self.transition_group.stop()

        for b in self.buttons:
            b.hide()
            b.deleteLater()
        self.buttons.clear()

        visible_apps = app_list[:100]
        count = len(visible_apps)
        geos = self._calculate_geometries(count, self.view_mode)
        wrap_height = self._calculate_wrap_height(count, self.view_mode)
        self.grid_wrap.setFixedHeight(max(self.scroll.viewport().height(), wrap_height))

        self.pending_icon_queue.clear()
        for i, app in enumerate(visible_apps):
            btn = QToolButton(self.grid_wrap)
            btn.setObjectName("LaunchBtn")
            btn.setText(app['name'])
            path = app['path']
            if path in self.icon_cache:
                btn.setIcon(self.icon_cache[path])
            else:
                self.pending_icon_queue.append((btn, path))
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            btn.clicked.connect(lambda checked, p=path: self.launch(p))

            if self.view_mode == "grid":
                btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
                btn.setIconSize(QSize(42, 42))
            else:
                btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
                btn.setIconSize(QSize(28, 28))

            btn.setGeometry(geos[i])
            btn.show()
            self.buttons.append(btn)

        if self.pending_icon_queue and not self.icon_timer.isActive():
            self.icon_timer.start(10)

        self.update_display()

    def _process_icon_batch(self):
        batch = 0
        while self.pending_icon_queue and batch < 8:
            btn, path = self.pending_icon_queue.pop(0)
            batch += 1
            if path not in self.icon_cache:
                try:
                    self.icon_cache[path] = self.icon_provider.icon(QFileInfo(path))
                except Exception:
                    pass
            icon = self.icon_cache.get(path)
            if icon:
                try:
                    btn.setIcon(icon)
                except Exception:
                    pass
        if not self.pending_icon_queue:
            self.icon_timer.stop()

    def filter_apps(self, text):
        query = text.lower().strip()
        self.refresh_list([a for a in self.apps if query in a['name'].lower()])

    def eventFilter(self, obj, event):
        if obj == self.input and event.type() == QEvent.Type.KeyPress:
            count = len(self.buttons)
            if count > 0:
                cols = 5 if self.view_mode == "grid" else 1

                if event.key() == Qt.Key.Key_Up:
                    if not self.keyboard_nav_active:
                        self.keyboard_nav_active = True
                        self.selected_index = 0
                        self.update_selection(animate=False)
                    else:
                        if self.view_mode == "grid":
                            if self.selected_index - cols >= 0:
                                self.selected_index -= cols
                                self.update_selection(animate=True)
                            else:
                                self.keyboard_nav_active = False
                                self.update_selection(animate=False)
                        else:
                            if self.selected_index > 0:
                                self.selected_index -= 1
                                self.update_selection(animate=True)
                            else:
                                self.keyboard_nav_active = False
                                self.update_selection(animate=False)
                    return True

                elif event.key() == Qt.Key.Key_Down:
                    if not self.keyboard_nav_active:
                        self.keyboard_nav_active = True
                        self.selected_index = 0
                        self.update_selection(animate=False)
                    else:
                        if self.view_mode == "grid":
                            new_idx = self.selected_index + cols
                            if new_idx < count:
                                self.selected_index = new_idx
                            elif self.selected_index < count - 1:
                                self.selected_index = count - 1
                        else:
                            self.selected_index = min(count - 1, self.selected_index + 1)
                        self.update_selection(animate=True)
                    return True

                elif event.key() == Qt.Key.Key_Left and self.view_mode == "grid":
                    if self.keyboard_nav_active:
                        self.selected_index = max(0, self.selected_index - 1)
                        self.update_selection(animate=True)
                        return True

                elif event.key() == Qt.Key.Key_Right and self.view_mode == "grid":
                    if self.keyboard_nav_active:
                        self.selected_index = min(count - 1, self.selected_index + 1)
                        self.update_selection(animate=True)
                        return True

                elif event.key() == Qt.Key.Key_Return:
                    target_idx = self.selected_index if self.keyboard_nav_active else 0
                    if 0 <= target_idx < len(self.buttons):
                        self.buttons[target_idx].click()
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
            self.icon_timer.stop()
            self.pending_icon_queue.clear()
            self.watcher.removePaths(self.watcher.directories())
            self.update_timer.stop()
            if self.transition_group and self.transition_group.state() == QParallelAnimationGroup.State.Running:
                self.transition_group.stop()
        except:
            pass

class Plugin:
    def __init__(self, ktools):
        self.ktools = ktools
        self.name = "kshelladdon_launchpad"
        self.widget = None
        self._unloaded = False
        QTimer.singleShot(200, self.register)

    def get_actions(self):
        return []

    def update_theme(self):
        if self.widget and hasattr(self.widget, "update_display"):
            self.widget.update_display()

    def unload(self):
        self._unloaded = True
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
        if getattr(self, "_unloaded", False):
            return
        kshell_plugin = self.ktools.plugins.get("kshell")
        if kshell_plugin and hasattr(kshell_plugin, "shell") and kshell_plugin.shell:
            if not self.widget:
                self.widget = LaunchpadTab()
                kshell_plugin.shell.register_tab("launchpad", "launchpad", self.widget)
        else:
            QTimer.singleShot(200, self.register)