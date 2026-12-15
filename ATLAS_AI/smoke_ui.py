"""Headless-ish Windows smoke test for the actual Tkinter desktop interface."""

import keyring
import tkinter as tk

# CI must test layout without touching any real user's Windows Credential Manager.
keyring.get_password = lambda *_args, **_kwargs: None
keyring.set_password = lambda *_args, **_kwargs: None

from main import AtlasRemote


def main():
    root = tk.Tk()
    app = None
    try:
        app = AtlasRemote(root)
        root.update_idletasks()
        root.update()
        if app.core_canvas.winfo_width() < 100 or app.core_canvas.winfo_height() < 100:
            raise RuntimeError("The animated core canvas did not receive a usable layout size.")
        if len(app.core_canvas.find_all()) < 20:
            raise RuntimeError("The animated reactor core did not render its HUD layers.")
        if app.cloud_value.cget("text") != "NOT CONFIGURED":
            raise RuntimeError("The first-run cloud status is not explicit.")
        if app.phone_button.cget("text") != "CONNECT PHONE":
            raise RuntimeError("The phone control did not render its initial state.")
        print("ATLAS desktop UI initialized; reactor layers rendered; first-run state verified.")
    finally:
        if app is not None:
            app.close()
        else:
            root.destroy()


if __name__ == "__main__":
    main()
