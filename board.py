from __future__ import annotations
from PIL import Image, ImageDraw, ImageFont, Image
from dataclasses import dataclass, field
from typing import List, Dict, Tuple, Optional
import os, json

Rect = Tuple[int,int,int,int]

def _load_font(size: int) -> ImageFont.FreeTypeFont:
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
              "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"):
        if os.path.exists(p):
            try: return ImageFont.truetype(p, size=size)
            except Exception: pass
    return ImageFont.load_default()

@dataclass
class BoardStyle:
    bg: Tuple[int,int,int] = (255,255,255)
    border: Tuple[int,int,int] = (0,0,0)
    center_fill: Tuple[int,int,int] = (240,240,240)
    corner_border_w: int = 4
    tile_border_w: int = 3
    outer_border_w: int = 6
    font_big: ImageFont.FreeTypeFont = field(default_factory=lambda: _load_font(56))
    font_med: ImageFont.FreeTypeFont = field(default_factory=lambda: _load_font(40))
    font_small: ImageFont.FreeTypeFont = field(default_factory=lambda: _load_font(28))

@dataclass
class BoardConfig:
    width_total: int = 12   # including both corners
    height_total: int = 8   # including both corners
    corner_size: int = 520
    edge_w: int = 240       # width of a horizontal edge tile
    edge_h: int = 240       # height of a vertical edge tile
    margin: int = 80

    @property
    def bottom_edges(self) -> int: return self.width_total - 2
    @property
    def top_edges(self) -> int: return self.width_total - 2
    @property
    def left_edges(self) -> int: return self.height_total - 2
    @property
    def right_edges(self) -> int: return self.height_total - 2

    @property
    def board_px(self) -> Tuple[int,int]:
        w = 2*self.corner_size + self.bottom_edges*self.edge_w
        h = 2*self.corner_size + self.left_edges*self.edge_h
        return w, h

    @property
    def canvas_px(self) -> Tuple[int,int]:
        w,h = self.board_px
        return w + 2*self.margin, h + 2*self.margin

class Interface:
    """Rectangular board with 12 width (incl. corners) and 8 height (incl. corners) by default."""
    def __init__(self, cfg: Optional[BoardConfig]=None, style: Optional[BoardStyle]=None):
        self.cfg = cfg or BoardConfig()
        self.style = style or BoardStyle()
        self.labels = {
            "bottom": [f"B{i+1}" for i in range(self.cfg.bottom_edges)],
            "right":  [f"R{i+1}" for i in range(self.cfg.right_edges)],
            "top":    [f"T{i+1}" for i in range(self.cfg.top_edges)],
            "left":   [f"L{i+1}" for i in range(self.cfg.left_edges)],
        }
        self.corners = {"BL":"", "BR":"", "TR":"", "TL":""}
        self.center_title = "Board"
        self.colors = {
            "ШАНС": (162,214,168),
            "ДОХОД": (135,172,231),
            "НАЛОГ": (230,115,115),
            "ОТДЫХ": (248,222,126),
            "СТАРТ": (245,188,135),
            "Биржа": (180,180,255),
            "_default": (255,255,255),
        }
        self._img = None
        self._layout = {}

    def set_layout(self, *, bottom:List[str], right:List[str], top:List[str], left:List[str],
                   corners:Optional[Dict[str,str]]=None, center_title:Optional[str]=None) -> None:
        assert len(bottom)==self.cfg.bottom_edges and len(top)==self.cfg.top_edges
        assert len(right)==self.cfg.right_edges and len(left)==self.cfg.left_edges
        self.labels["bottom"], self.labels["right"], self.labels["top"], self.labels["left"] = bottom, right, top, left
        if corners: self.corners.update(corners)
        if center_title: self.center_title = center_title

    def set_color(self, key: str, rgb: Tuple[int,int,int]):
        self.colors[key] = rgb

    def render(self):
        cfg, st = self.cfg, self.style
        CW, CH = cfg.canvas_px
        BW, BH = cfg.board_px
        img = Image.new("RGB", (CW, CH), st.bg)
        draw = ImageDraw.Draw(img)

        bx0, by0 = cfg.margin, cfg.margin
        bx1, by1 = cfg.margin + BW, cfg.margin + BH
        draw.rectangle([bx0,by0,bx1,by1], outline=st.border, width=st.outer_border_w)

        # center rectangle
        cx0, cy0 = bx0 + cfg.corner_size, by0 + cfg.corner_size
        cx1, cy1 = bx1 - cfg.corner_size, by1 - cfg.corner_size
        draw.rectangle([cx0,cy0,cx1,cy1], fill=st.center_fill, outline=st.border, width=2)
        self._draw_text(img, draw, self.center_title, (cx0,cy0,cx1,cy1), st.font_big, 0)

        layout = {"board_w": BW, "board_h": BH, "margin": cfg.margin,
                  "corner": cfg.corner_size, "edge_w": cfg.edge_w, "edge_h": cfg.edge_h, "tiles":[]}

        # Corners
        rects = {
            "BL_CORNER": (bx0, by1-cfg.corner_size, bx0+cfg.corner_size, by1),
            "BR_CORNER": (bx1-cfg.corner_size, by1-cfg.corner_size, bx1, by1),
            "TR_CORNER": (bx1-cfg.corner_size, by0, bx1, by0+cfg.corner_size),
            "TL_CORNER": (bx0, by0, bx0+cfg.corner_size, by0+cfg.corner_size),
        }
        for key, rect in rects.items():
            label_key = key.split("_")[0]
            label = self.corners.get(label_key, "")
            fill = self._color_for(label)
            draw.rectangle(rect, fill=fill, outline=st.border, width=st.corner_border_w)
            self._draw_text(img, draw, label, rect, st.font_med, 0)
            layout["tiles"].append({"id": key, "name": label, "rect": rect})

        # Bottom (left->right): count = bottom_edges
        y0 = by1 - cfg.corner_size
        for i, label in enumerate(self.labels["bottom"]):
            x0 = bx0 + cfg.corner_size + i*cfg.edge_w
            rect = (x0, y0, x0 + cfg.edge_w, y0 + cfg.corner_size)
            slot = self._edge(img, draw, rect, label, "bottom")
            layout["tiles"].append({"id": f"B{i+1}", "name": label, "rect": rect, "slot": slot})

        # Right (bottom->top): count = right_edges
        x0 = bx1 - cfg.corner_size
        for i, label in enumerate(self.labels["right"]):
            y1 = by1 - cfg.corner_size - (i+1)*cfg.edge_h
            rect = (x0, y1, x0 + cfg.corner_size, y1 + cfg.edge_h)
            slot = self._edge(img, draw, rect, label, "right")
            layout["tiles"].append({"id": f"R{i+1}", "name": label, "rect": rect, "slot": slot})

        # Top (right->left): count = top_edges
        y0 = by0
        for i, label in enumerate(self.labels["top"]):
            x1 = bx1 - cfg.corner_size - i*cfg.edge_w
            rect = (x1 - cfg.edge_w, y0, x1, y0 + cfg.corner_size)
            slot = self._edge(img, draw, rect, label, "top")
            layout["tiles"].append({"id": f"T{i+1}", "name": label, "rect": rect, "slot": slot})

        # Left (top->bottom): count = left_edges
        x0 = bx0
        for i, label in enumerate(self.labels["left"]):
            y0 = by0 + cfg.corner_size + i*cfg.edge_h
            rect = (x0, y0, x0 + cfg.corner_size, y0 + cfg.edge_h)
            slot = self._edge(img, draw, rect, label, "left")
            layout["tiles"].append({"id": f"L{i+1}", "name": label, "rect": rect, "slot": slot})

        self._img, self._layout = img, layout
        return img, layout

    def save(self, png_path: str, json_path: Optional[str]=None):
        if self._img is None: self.render()
        self._img.save(png_path, "PNG")
        if json_path:
            with open(json_path,"w",encoding="utf-8") as f:
                json.dump(self._layout, f, ensure_ascii=False, indent=2)

    def _color_for(self, label: str):
        for k,v in self.colors.items():
            if k != "_default" and k and k in label:
                return v
        return self.colors["_default"]

    def _draw_text(self, base: Image.Image, draw: ImageDraw.ImageDraw, text: str, rect: Rect, font, angle=0):
        x0,y0,x1,y1 = rect; w,h = x1-x0, y1-y0
        tmp = Image.new("RGBA",(w,h),(0,0,0,0)); td = ImageDraw.Draw(tmp)
        lines=[]
        for raw in (text or "").splitlines():
            if not raw: lines.append("")
            else:
                line=""
                for word in raw.split(" "):
                    cand=(line+" "+word).strip()
                    if td.textlength(cand, font=font) <= w*0.92:
                        line=cand
                    else:
                        if line: lines.append(line)
                        line=word
                if line: lines.append(line)
        total_h = sum(font.getbbox(l)[3]-font.getbbox(l)[1]+4 for l in lines) if lines else font.size
        yy = (h-total_h)//2
        for l in lines:
            bb = font.getbbox(l); tw = bb[2]-bb[0]; th = bb[3]-bb[1]
            xx = (w - tw)//2; td.text((xx,yy), l, font=font, fill=(0,0,0)); yy += th+4
        if angle:
            tmp = tmp.rotate(angle, expand=True, resample=Image.Resampling.BICUBIC)
            rw,rh = tmp.size; px=x0+(w-rw)//2; py=y0+(h-rh)//2; base.paste(tmp,(px,py),tmp)
        else:
            base.paste(tmp,(x0,y0),tmp)

    def _edge(self, base: Image.Image, draw: ImageDraw.ImageDraw, rect: Rect, label: str, orientation: str):
        st = self.style; x0,y0,x1,y1 = rect
        draw.rectangle(rect, fill=self._color_for(label), outline=st.border, width=st.tile_border_w)
        pad=10; inner=(x0+pad,y0+pad,x1-pad,y1-pad)
        if orientation in ("bottom","top"):
            slot_h = int((y1-y0)*0.55)
            slot = (inner[0]+6, inner[1]+6, inner[2]-6, inner[1]+slot_h)
            draw.rectangle(slot, outline=(80,80,80), width=2)
            text_rect = (inner[0], inner[1]+slot_h+2, inner[2], inner[3])
            self._draw_text(base, draw, label, text_rect, self.style.font_small, 0)
        else:
            slot_w = int((x1-x0)*0.55)
            slot = (inner[0]+6, inner[1]+6, inner[0]+slot_w, inner[3]-6)
            draw.rectangle(slot, outline=(80,80,80), width=2)
            text_rect = (inner[0]+slot_w+2, inner[1], inner[2], inner[3])
            angle = 90 if orientation=="left" else 270
            self._draw_text(base, draw, label, text_rect, self.style.font_small, angle)
        return slot
