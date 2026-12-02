"""Responsive sidebar without overriding manual user choices."""

from PySide6.QtCore import QObject, QEvent, QTimer


class SidebarResponsiveController(QObject):
    BREAKPOINT = 1040

    def __init__(self, window, sidebar):
        super().__init__(window)

        self.window = window
        self.sidebar = sidebar
        self._auto_collapsed = False
        self._manual_override = False

        window.installEventFilter(self)
        sidebar.toggle.clicked.connect(self._mark_manual)

        QTimer.singleShot(0, self.update)

    def _mark_manual(self):
        self._manual_override = True
        self._auto_collapsed = False

    def eventFilter(self, watched, event):
        # Qt may send events while Python attributes are being
        # cleared during widget destruction.
        window = getattr(self, "window", None)
        sidebar = getattr(self, "sidebar", None)

        if (
            window is not None
            and sidebar is not None
            and hasattr(self, "_manual_override")
            and hasattr(self, "_auto_collapsed")
            and watched is window
            and event.type() == QEvent.Resize
        ):
            self.update()

        # This filter only observes resize events.
        # Allow Qt to continue normal event processing.
        return False

    def update(self):
        if self.window.width() < self.BREAKPOINT:
            if (
                not self._manual_override
                and not self.sidebar.is_collapsed()
            ):
                self.sidebar.set_collapsed(True)
                self._auto_collapsed = True
        else:
            if self._auto_collapsed and not self._manual_override:
                self.sidebar.set_collapsed(False)

            self._auto_collapsed = False
            self._manual_override = False
