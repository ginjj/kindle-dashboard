import os
import sys
import tkinter as tk
from PIL import Image, ImageTk


def to_16_gray(img: Image.Image) -> Image.Image:
  gray = img.convert("L")
  # Quantize 0..255 into 16 e-ink gray levels
  levels = [min(255, round(i * 255 / 15)) for i in range(16)]
  lut = [levels[min(15, round(v * 15 / 255))] for v in range(256)]
  return gray.point(lut).convert("RGB")


class KindleScreenPreview:

  def __init__(self, image_path: str, poll_ms: int = 500):
    self.image_path = image_path
    self.poll_ms = poll_ms
    self.last_mtime = None
    self.photo = None

    self.root = tk.Tk()
    self.root.title(f"Kindle 4 Preview — {os.path.basename(image_path)}")
    self.root.resizable(False, False)

    self.canvas = tk.Canvas(self.root, highlightthickness=0, bg="#dcdcdc")
    self.canvas.pack()

    self.root.bind("<space>", lambda _e: self.flash_and_reload())
    self.root.bind("r", lambda _e: self.reload_image(force=True))
    self.root.bind("<Escape>", lambda _e: self.root.destroy())

    self.reload_image(force=True)
    self.schedule_poll()

  def reload_image(self, force: bool = False):
    if not os.path.exists(self.image_path):
      return
    mtime = os.path.getmtime(self.image_path)
    if not force and mtime == self.last_mtime:
      return
    self.last_mtime = mtime

    with Image.open(self.image_path) as im:
      sim = to_16_gray(im)
      self.canvas.config(width=sim.width, height=sim.height)
      self.photo = ImageTk.PhotoImage(sim)
      self.canvas.delete("all")
      self.canvas.create_image(0, 0, anchor="nw", image=self.photo)

  def flash_and_reload(self):
    # Brief dark/light flash to mimic eips -c before redrawing
    w = int(self.canvas["width"])
    h = int(self.canvas["height"])
    rect = self.canvas.create_rectangle(0, 0, w, h, fill="#111111", outline="")
    self.root.update()
    self.root.after(120, lambda: self._finish_flash(rect))

  def _finish_flash(self, rect_id):
    self.canvas.delete(rect_id)
    self.reload_image(force=True)

  def schedule_poll(self):
    self.reload_image(force=False)
    self.root.after(self.poll_ms, self.schedule_poll)

  def run(self):
    self.root.mainloop()


if __name__ == "__main__":
  path = sys.argv[1] if len(sys.argv) > 1 else "dashboard.png"
  KindleScreenPreview(path).run()