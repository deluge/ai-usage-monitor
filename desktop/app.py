"""
macOS desktop app: choose a display, then watch your usage on its emulation.

Start it with `make mac` (or the app from `make mac-app`), see README.md.
"""

import threading
import time

import objc
from AppKit import (
    NSApplication,
    NSApplicationActivationPolicyRegular,
    NSBackingStoreBuffered,
    NSButton,
    NSColor,
    NSFont,
    NSMakeRect,
    NSMakeSize,
    NSMenu,
    NSMenuItem,
    NSRectFill,
    NSTextField,
    NSView,
    NSWindow,
    NSWindowStyleMaskClosable,
    NSWindowStyleMaskMiniaturizable,
    NSWindowStyleMaskTitled,
)
from Foundation import NSBundle, NSObject, NSTimer
from PyObjCTools import AppHelper

from desktop.emulator import DISPLAYS, LIT, STATUS_DOT, OledM1547pEmulator, create_monitor
from desktop.sessions import any_session_thinking, sessions_directory


APP_NAME = "AI Usage Monitor"
PIXEL_SIZE = 4  # screen points per display pixel
PIXEL_GAP = 1  # dark line between the pixels, like on the real panel
BORDER = 16
CHOOSER_WIDTH = 360
ROW_HEIGHT = 28
BLINK_INTERVAL = 0.5  # seconds; also how often the session state is read


def create_menu(application: NSApplication) -> None:
    menu_bar = NSMenu.alloc().init()
    app_item = NSMenuItem.alloc().init()
    menu_bar.addItem_(app_item)
    app_menu = NSMenu.alloc().init()
    app_menu.addItemWithTitle_action_keyEquivalent_(f"Quit {APP_NAME}", "terminate:", "q")
    app_item.setSubmenu_(app_menu)
    application.setMainMenu_(menu_bar)


def main() -> None:
    # The menu bar shows the bundle name, which is "Python" when started from the terminal.
    NSBundle.mainBundle().infoDictionary()["CFBundleName"] = APP_NAME
    application = NSApplication.sharedApplication()
    application.setActivationPolicy_(NSApplicationActivationPolicyRegular)
    delegate = AppDelegate.alloc().init()
    application.setDelegate_(delegate)
    create_menu(application)
    AppHelper.runEventLoop()


class PixelView(NSView):
    """Draws an emulated display; the session dot blinks red while Claude thinks."""

    def initWithDisplay_(self, display_class: "type[OledM1547pEmulator]") -> "PixelView":
        width = display_class.WIDTH * PIXEL_SIZE + 2 * BORDER
        height = display_class.HEIGHT * PIXEL_SIZE + 2 * BORDER
        self = objc.super(PixelView, self).initWithFrame_(NSMakeRect(0, 0, width, height))
        self.columns = display_class.WIDTH
        self.pixels = bytes(display_class.WIDTH * display_class.HEIGHT)
        self.thinking = False
        self.blink_on = True
        NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
            BLINK_INTERVAL, self, "blink:", None, True
        )
        return self

    def blink_(self, timer: NSTimer) -> None:
        self.thinking = any_session_thinking(sessions_directory(), time.time())
        self.blink_on = not self.blink_on
        if STATUS_DOT in self.pixels:
            self.setNeedsDisplay_(True)

    def isFlipped(self) -> bool:
        return True

    @objc.python_method
    def show_pixels(self, pixels: bytes) -> None:
        self.pixels = pixels
        self.setNeedsDisplay_(True)

    def drawRect_(self, rect: object) -> None:
        NSColor.blackColor().set()
        NSRectFill(self.bounds())
        colors = {LIT: NSColor.colorWithCalibratedWhite_alpha_(0.95, 1.0)}
        if not self.thinking:
            colors[STATUS_DOT] = NSColor.systemGreenColor()
        elif self.blink_on:
            colors[STATUS_DOT] = NSColor.systemRedColor()
        size = PIXEL_SIZE - PIXEL_GAP
        for index, value in enumerate(self.pixels):
            if value in colors:
                colors[value].set()
                row, column = divmod(index, self.columns)
                left, top = BORDER + column * PIXEL_SIZE, BORDER + row * PIXEL_SIZE
                NSRectFill(NSMakeRect(left, top, size, size))


class AppDelegate(NSObject):
    """Shows the display chooser, then the chosen display with the running monitor."""

    def applicationDidFinishLaunching_(self, notification: object) -> None:
        self.display_class: type[OledM1547pEmulator] | None = None
        height = (len(DISPLAYS) + 3) * ROW_HEIGHT
        self.window = NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
            NSMakeRect(0, 0, CHOOSER_WIDTH, height),
            NSWindowStyleMaskTitled
            | NSWindowStyleMaskClosable
            | NSWindowStyleMaskMiniaturizable,
            NSBackingStoreBuffered,
            False,
        )
        self.window.setTitle_(APP_NAME)
        self.window.setReleasedWhenClosed_(False)
        content = self.window.contentView()

        label = NSTextField.labelWithString_("Choose a display:")
        label.setFont_(NSFont.boldSystemFontOfSize_(13))
        label.setFrame_(NSMakeRect(BORDER, height - ROW_HEIGHT - 8, 300, 20))
        content.addSubview_(label)
        for i, display_class in enumerate(DISPLAYS):
            button = NSButton.radioButtonWithTitle_target_action_(
                display_class.NAME, self, "chooseDisplay:"
            )
            button.setTag_(i)
            button.setFrame_(
                NSMakeRect(BORDER, height - (i + 2) * ROW_HEIGHT - 8, CHOOSER_WIDTH, 20)
            )
            content.addSubview_(button)

        self.start_button = NSButton.buttonWithTitle_target_action_("Start", self, "start:")
        self.start_button.setFrame_(NSMakeRect(CHOOSER_WIDTH - BORDER - 90, 12, 90, 32))
        self.start_button.setKeyEquivalent_("\r")
        self.start_button.setEnabled_(False)
        content.addSubview_(self.start_button)

        self.window.center()
        self.window.makeKeyAndOrderFront_(None)
        NSApplication.sharedApplication().activateIgnoringOtherApps_(True)

    def applicationShouldTerminateAfterLastWindowClosed_(self, application: object) -> bool:
        return True

    def chooseDisplay_(self, sender: NSButton) -> None:
        self.display_class = DISPLAYS[sender.tag()]
        self.start_button.setEnabled_(True)

    def start_(self, sender: NSButton) -> None:
        display_class = self.display_class
        if display_class is None:
            return
        view = PixelView.alloc().initWithDisplay_(display_class)
        self.window.setTitle_(f"{APP_NAME}: {display_class.NAME}")
        self.window.setContentSize_(NSMakeSize(*view.frame().size))
        self.window.setContentView_(view)
        self.window.center()

        def on_show(pixels: bytes) -> None:
            AppHelper.callAfter(view.show_pixels, pixels)  # AppKit draws on the main thread

        monitor = create_monitor(display_class, on_show)
        threading.Thread(target=monitor.run, daemon=True).start()


if __name__ == "__main__":
    main()
