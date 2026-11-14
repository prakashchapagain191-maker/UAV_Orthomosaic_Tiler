"""Tkinter interface for orthomosaic tiling."""
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from pathlib import Path
import numpy as np
import rasterio
from rasterio.enums import Resampling
from PIL import Image, ImageTk, ImageDraw
from tiler import tile_raster


class TilerApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('UAV Orthomosaic Tiler')
        self.geometry('840x720')
        self.minsize(700, 620)
        self.source = tk.StringVar()
        self.output = tk.StringVar()
        self.width_var = tk.StringVar(value='640')
        self.height_var = tk.StringVar(value='640')
        self.use_overlap = tk.BooleanVar(value=False)
        self.overlap = tk.StringVar(value='20')
        self.skip_empty = tk.BooleanVar(value=True)
        self.output_format = tk.StringVar(value='GeoTIFF')
        self.messages = queue.Queue()
        self.preview_img = None
        self.preview_base = None
        self.preview_dimensions = None
        self._build()
        self.after(100, self._poll)

    def _build(self):
        root = ttk.Frame(self, padding=16)
        root.pack(fill='both', expand=True)
        ttk.Label(root, text='UAV Orthomosaic Tiler', font=('Arial', 18, 'bold')).pack(anchor='w', pady=(0, 12))
        for title, var, callback in [('Input GeoTIFF', self.source, self.browse_input),
                                     ('Output folder', self.output, self.browse_output)]:
            ttk.Label(root, text=title).pack(anchor='w')
            line = ttk.Frame(root)
            line.pack(fill='x', pady=(3, 9))
            ttk.Entry(line, textvariable=var).pack(side='left', fill='x', expand=True)
            ttk.Button(line, text='Browse...', command=callback).pack(side='left', padx=(8, 0))
        opts = ttk.Frame(root)
        opts.pack(fill='x', pady=5)
        for label, var in [('Tile width (px)', self.width_var), ('Tile height (px)', self.height_var)]:
            section = ttk.Frame(opts)
            section.pack(side='left', padx=(0, 20))
            ttk.Label(section, text=label).pack(anchor='w')
            ttk.Entry(section, textvariable=var, width=12).pack()
        ttk.Checkbutton(root, text='Enable overlapping tiles', variable=self.use_overlap,
                        command=self._toggle_overlap).pack(anchor='w', pady=(8, 3))
        overlap_line = ttk.Frame(root)
        overlap_line.pack(fill='x')
        ttk.Label(overlap_line, text='Overlap percentage (0–99):').pack(side='left')
        self.overlap_entry = ttk.Entry(overlap_line, textvariable=self.overlap, width=8)
        self.overlap_entry.pack(side='left', padx=8)
        self._toggle_overlap()
        format_line = ttk.Frame(root)
        format_line.pack(fill='x', pady=(8, 3))
        ttk.Label(format_line, text='Save tiles as:').pack(side='left', padx=(0, 10))
        ttk.Combobox(format_line, textvariable=self.output_format,
                     values=['GeoTIFF', 'PNG', 'JPEG'], state='readonly', width=14).pack(side='left')
        ttk.Checkbutton(root, text='Skip tiles containing only NoData pixels', variable=self.skip_empty).pack(anchor='w', pady=8)
        buttons = ttk.Frame(root)
        buttons.pack(fill='x', pady=7)
        ttk.Button(buttons, text='Preview tile grid', command=self.show_preview).pack(side='left')
        self.start_btn = ttk.Button(buttons, text='Start tiling', command=self.start)
        self.start_btn.pack(side='left', padx=12)
        self.preview = ttk.Label(root, text='Select an orthomosaic, then click Preview tile grid.', anchor='center')
        self.preview.pack(fill='both', expand=True, pady=8)
        self.progress = ttk.Progressbar(root, maximum=100)
        self.progress.pack(fill='x', pady=(6, 4))
        self.status = ttk.Label(root, text='Ready')
        self.status.pack(anchor='w')

    def _toggle_overlap(self):
        self.overlap_entry.configure(state='normal' if self.use_overlap.get() else 'disabled')

    def browse_input(self):
        name = filedialog.askopenfilename(filetypes=[('GeoTIFF', '*.tif *.tiff'), ('All files', '*.*')])
        if name:
            self.source.set(name)
            if not self.output.get():
                self.output.set(str(Path(name).parent / 'tiles'))

    def browse_output(self):
        folder = filedialog.askdirectory()
        if folder: self.output.set(folder)

    def settings(self):
        w, h = int(self.width_var.get()), int(self.height_var.get())
        overlap = float(self.overlap.get()) if self.use_overlap.get() else 0
        if w < 1 or h < 1 or not 0 <= overlap < 100:
            raise ValueError('Tile dimensions must be positive and overlap must be between 0 and 99%.')
        if not Path(self.source.get()).is_file():
            raise ValueError('Select an existing orthomosaic file.')
        if not self.output.get().strip():
            raise ValueError('Select an output folder.')
        return w, h, overlap

    def show_preview(self):
        try:
            w, h, overlap = self.settings()
            with rasterio.open(self.source.get()) as src:
                scale = min(650 / src.width, 350 / src.height, 1)
                out_w, out_h = max(1, int(src.width*scale)), max(1, int(src.height*scale))
                bands = [1, 2, 3] if src.count >= 3 else [1]
                array = src.read(bands, out_shape=(len(bands), out_h, out_w), resampling=Resampling.nearest)
                rgb = []
                for band in array:
                    finite = band[np.isfinite(band)]
                    if finite.size:
                        lo, hi = np.percentile(finite, [2, 98])
                        normalized = np.clip((band.astype('float32') - lo) / max(hi-lo, 1e-6) * 255, 0, 255)
                    else:
                        normalized = np.zeros_like(band)
                    rgb.append(normalized.astype('uint8'))
                if len(rgb) == 1: rgb *= 3
                image = Image.fromarray(np.stack(rgb, axis=-1), 'RGB')
                draw = ImageDraw.Draw(image)
                step_x = max(1, round(w*(1-overlap/100)))
                step_y = max(1, round(h*(1-overlap/100)))
                # Draw representative boundaries; avoid excessive grid lines.
                for x in range(0, src.width, step_x):
                    px = round(x*scale)
                    draw.line([(px,0),(px,out_h)], fill=(255,210,0), width=1)
                for y in range(0, src.height, step_y):
                    py = round(y*scale)
                    draw.line([(0,py),(out_w,py)], fill=(255,210,0), width=1)
                self.preview_img = ImageTk.PhotoImage(image)
                self.preview.configure(image=self.preview_img, text='')
        except Exception as exc:
            messagebox.showerror('Preview error', str(exc))

    def start(self):
        try:
            w, h, overlap = self.settings()
        except Exception as exc:
            messagebox.showerror('Invalid settings', str(exc))
            return
        self.start_btn.configure(state='disabled')
        self.progress['value'] = 0
        self.status.configure(text='Processing...')
        def worker():
            try:
                result = tile_raster(self.source.get(), self.output.get(), w, h, overlap,
                                    self.skip_empty.get(), lambda done, total: self.messages.put(('progress', done, total)),
                                    output_format=self.output_format.get())
                self.messages.put(('done', *result))
            except Exception as exc:
                self.messages.put(('error', str(exc)))
        threading.Thread(target=worker, daemon=True).start()

    def _poll(self):
        try:
            while True:
                message = self.messages.get_nowait()
                if message[0] == 'progress':
                    _, done, total = message
                    self.progress['value'] = done/total*100
                    self.status.configure(text=f'Processed {done:,} / {total:,} positions')
                elif message[0] == 'done':
                    self.start_btn.configure(state='normal')
                    self.status.configure(text=f'Completed: {message[1]:,} tiles saved.')
                    messagebox.showinfo('Finished', f'Saved {message[1]:,} tiles to:\n{self.output.get()}')
                elif message[0] == 'error':
                    self.start_btn.configure(state='normal')
                    self.status.configure(text='Error')
                    messagebox.showerror('Tiling error', message[1])
        except queue.Empty:
            pass
        self.after(100, self._poll)
