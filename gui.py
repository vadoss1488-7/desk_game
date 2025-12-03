from dataclasses import dataclass, field
from enum import Enum, auto
from typing import List, Optional, Dict, Tuple, Callable
from random import randint, choice
import sys, os

sys.path.append('/mnt/data')
from board import Interface as BoardRenderer, BoardConfig

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QGraphicsView, QGraphicsScene, QGraphicsEllipseItem, QGraphicsRectItem,
    QWidget, QVBoxLayout, QPushButton, QLabel, QHBoxLayout, QToolTip, QMessageBox,
    QListWidget, QListWidgetItem, QMenu, QInputDialog, QGraphicsPixmapItem, QFrame, QDialog, QDialogButtonBox, QSizePolicy
)
from PySide6.QtGui import QPixmap, QImage, QPainter, QColor, QPen, QCursor, QAction, QTransform
from PySide6.QtCore import Qt, QRectF, QPointF, QPoint, QVariantAnimation, QEasingCurve, QTimer

# ===== Developer-defined assets =====
CENTER_TEXTURE_PATH = 'texture/center.jpg'   # фиксированная текстура центра (не меняется в игре)

# ===== (опционально) текстуры граней кубиков =====
# Подставь пути к своим картинкам (1..6). Если путь не задан или файл не найден — рисую кубик кодом.
DICE_TEXTURES: Dict[int, Optional[str]] = {1: None, 2: None, 3: None, 4: None, 5: None, 6: None}

# ---------- Types & helpers ----------
class TileType(Enum):
    START = auto(); INCOME = auto(); BRANCH = auto(); CHANCE = auto(); TAX = auto(); CASINO = auto(); EXCHANGE = auto(); REST = auto()

@dataclass
class Tile:
    kind: TileType
    name: str
    data: dict = field(default_factory=dict)
    owner: Optional[str] = None
    group: Optional[int] = None

@dataclass
class Player:
    id: str; name: str; color: str; cash: int = 15000; pos: int = 0
    skip_turns: int = 0; laps: int = 0; tax_free_until_lap: Optional[int] = None

def round50(x:int) -> int: return int((x+25)//50*50)
def rents_from_cost(cost:int) -> List[int]:
    lvls = [int(cost*0.10), int(cost*0.16), int(cost*0.22)]
    return [max(100, round50(v)) for v in lvls]

# ---------- Build field (12x8 incl. corners) ----------
def build_field():
    cfg = BoardConfig(width_total=12, height_total=8, margin=18)
    bottom_edges, left_edges, top_edges, right_edges = cfg.bottom_edges, cfg.left_edges, cfg.top_edges, cfg.right_edges

    tiles: List[Tile] = []
    corners = {"BR":"СТАРТ\n+500", "BL":"Биржа", "TR":"ОТДЫХ", "TL":"НАЛОГ 200/500"}
    special_idx: Dict[str,int] = {}

    branch_count = 0
    def add_branch(name: str, cost: int, texture: str=None, rent: Optional[List[int]]=None) -> Tile:
        nonlocal branch_count
        t = Tile(
            TileType.BRANCH, name,
            {"cost":cost, "rent": (rent if rent else rents_from_cost(cost)),
             "mortgaged": False, "deadline_lap": None, "texture": texture},
            owner=None, group=branch_count//3
        )
        branch_count += 1
        return t

    tiles.append(Tile(TileType.START, "СТАРТ", {"pass_amount":500, "texture": 'texture/start.jpg'})); special_idx["BR"] = 0

    bottom_labels = []
    tiles.append(Tile(TileType.INCOME,"Доход +1500",{"amount":1500, "texture": 'texture/burse_1500.jpg'})); bottom_labels.append("Доход +1500")
    for name, cost, texture, rent in [
        ("Adidas",500, 'texture/fil/adidas.jpg', [150,300,600]),
        ("Nike",700, 'texture/fil/nike.jpg', [200,350,700]),
        ("Versace",1600, 'texture/fil/versace.jpg', [250,400,800]),
    ]:
        t=add_branch(name,cost,texture, rent=rent); tiles.append(t); bottom_labels.append(t.name)
    tiles.append(Tile(TileType.CHANCE,"ШАНС",{"texture": 'texture/chance.jpg'})); bottom_labels.append("ШАНС")
    tiles.append(Tile(TileType.TAX,"НАЛОГ −500/филиал",{"land_per_branch":500, "texture": 'texture/tax.jpg'})); bottom_labels.append("НАЛОГ −500/филиал")
    for name, cost, texture, rent in [
        ("Porsсhe",1800, 'texture/fil/porsсhe.jpg', [250,500,1000]),
        ("Volkswagen",2000, 'texture/fil/volkswagen.jpg', [250,500,1100]),
        ("Audi",2200, 'texture/fil/audi.jpg', [300,600,1200])
    ]:
        t=add_branch(name,cost,texture, rent=rent); tiles.append(t); bottom_labels.append(t.name)
    tiles.append(Tile(TileType.INCOME,"Доход +2000",{"amount":2000, "texture": 'texture/burse_2000.jpg'})); bottom_labels.append("Доход +2000")

    special_idx["BL"] = len(tiles); tiles.append(Tile(TileType.EXCHANGE,"Биржа",{"texture": 'texture/exchange.jpg'}))

    left_labels = []
    for name, cost, texture, rent in [
        ("Nokia",2400, 'texture/fil/nokia.jpg', [350,700,1400]),
        ("Samsung",2600, 'texture/fil/samsung.jpg', [400,800,1600]),
        ("Apple",2800, 'texture/fil/apple.jpg', [350,700,1400]),
        ("Avon",3000, 'texture/fil/avon.jpg',[400,800,1600]),
        ("Nivea",3200, 'texture/fil/nivea.jpg', [450,900,1800]),
        ("Wella",3400, 'texture/fil/wella.jpg', [450,900,1800])
    ]:
        t=add_branch(name,cost,texture, rent=rent); tiles.append(t); left_labels.append(t.name)

    special_idx["TL"] = len(tiles)
    tiles.append(Tile(TileType.TAX,"НАЛОГ 200/500",{"pass_per_branch":200,"land_per_branch":500, "texture": 'texture/tax_1.jpg'}))

    top_labels = []
    tiles.append(Tile(TileType.CHANCE,"ШАНС",{"texture": 'texture/chance.jpg'})); top_labels.append("ШАНС")
    for name, cost, texture, rent in [
        ("Subway",3600, 'texture/fil/subway.jpg', [500,1000,2000]),
        ("KFC",3800, 'texture/fil/kfc.jpg', [500,1000,2000]),
        ("McDonalds",4000, 'texture/fil/mcdonalds.jpg', [550,1100,2200])
    ]:
        t=add_branch(name,cost,texture, rent=rent); tiles.append(t); top_labels.append(t.name)
    tiles.append(Tile(TileType.TAX,"НАЛОГ −500/филиал",{"land_per_branch":500, "texture": 'texture/tax.jpg'})); top_labels.append("НАЛОГ −500/филиал")
    tiles.append(Tile(TileType.CASINO,"Казино (5–15k)",{"texture": 'texture/casino.jpg'})); top_labels.append("Казино")
    for name, cost, texture, rent in [
        ("Real",4200, 'texture/fil/real.jpg', [500,1100,2200]),
        ("Milan",4400, 'texture/fil/milan.jpg', [600,1200,2400]),
        ("Chelsi",4600, 'texture/fil/chelsi.jpg', [650,1300,2600])
    ]:
        t=add_branch(name,cost,texture, rent=rent); tiles.append(t); top_labels.append(t.name)
    tiles.append(Tile(TileType.CHANCE,"ШАНС",{"texture": 'texture/chance.jpg'})); top_labels.append("ШАНС")

    special_idx["TR"] = len(tiles); tiles.append(Tile(TileType.REST,"ОТДЫХ",{"texture": 'texture/rest.jpg'}))

    right_labels = []
    for name, cost, texture, rent in [
        ("THY",4800, 'texture/fil/thy.jpg', [700,1400,2800]),
        ("British Airways",5000, 'texture/fil/british_airways.jpg', [750,1500,3000]),
        ("Continental Airlines",5200, 'texture/fil/continental_airlines.jpg', [750,1500,3000]),
        ("Shell",5400, 'texture/fil/shell.jpg', [800,1600,3200]),
        ("bp",5600, 'texture/fil/bp.jpg', [850,1600,3200]),
        ("ExonMobil",5800, 'texture/fil/exonmobil.jpg', [850,1700,3400])
    ]:
        t=add_branch(name,cost,texture, rent=rent); tiles.append(t); right_labels.append(t.name)

    labels = {"bottom": bottom_labels, "left": left_labels, "top": top_labels, "right": right_labels}
    return tiles, labels, corners, cfg, special_idx

# ---------------- Game logic ----------------
class Game:
    def __init__(self, players: List[Player], board: List[Tile], special_idx: Dict[str,int]):
        self.players = players
        self.board = board
        self.turn_idx = 0
        self.special_idx = special_idx
        self._build_name_index()

    def _build_name_index(self):
        self.name_to_index = {}
        for i,t in enumerate(self.board):
            self.name_to_index.setdefault(t.name.lower(), i)

    def find_index_by_name(self, name: str) -> Optional[int]:
        return self.name_to_index.get(name.lower())

    def current(self) -> Player: return self.players[self.turn_idx % len(self.players)]
    def get_player(self, pid: str) -> Player: return next(p for p in self.players if p.id==pid)
    def branches_owned_by(self, pid: str) -> List[int]:
        return [i for i,t in enumerate(self.board) if t.kind==TileType.BRANCH and t.owner==pid]

    def _apply_pass_tl_tax_if_crossed(self, p: Player, is_final_step: bool):
        tl = self.special_idx.get("TL")
        if tl is None: return
        if p.pos == tl and not is_final_step:
            if p.tax_free_until_lap is not None and p.laps < p.tax_free_until_lap: return
            cnt = len(self.branches_owned_by(p.id))
            per = self.board[tl].data.get("pass_per_branch", 0)
            if per:
                p.cash -= cnt * per

    def step_pass_start(self, p: Player, is_final_step: bool):
        if self.board[p.pos].kind == TileType.START:
            p.cash += 500; p.laps += 1
            if p.tax_free_until_lap is not None and p.laps >= p.tax_free_until_lap:
                p.tax_free_until_lap = None
            for t in self.board:
                if t.kind==TileType.BRANCH and t.owner==p.id and t.data.get("mortgaged"):
                    deadline = t.data.get("deadline_lap")
                    if deadline is not None and p.laps >= deadline:
                        t.owner = None; t.data["mortgaged"] = False; t.data["deadline_lap"] = None

    def resolve_on_landing(self, p: Player) -> Optional[Tuple[str, Dict]]:
        t = self.board[p.pos]
        if t.kind == TileType.INCOME:
            p.cash += t.data.get('amount',0)
            return ("income", {"amount": t.data.get('amount',0)})

        elif t.kind == TileType.BRANCH:
            if t.owner is None:
                return ("branch_empty", {"tile": t})
            elif t.owner != p.id and not t.data.get("mortgaged", False):
                owner = self.get_player(t.owner)
                owned_in_group = sum(1 for idx in self.branches_owned_by(owner.id) if self.board[idx].group == t.group)
                rent_levels = t.data.get('rent', rents_from_cost(t.data.get('cost',1200)))
                level_idx = max(1, min(owned_in_group, 3)) - 1
                rent = rent_levels[level_idx]
                p.cash -= rent; owner.cash += rent
                return ("branch_rent", {"tile": t, "owner": owner, "rent": rent, "owned_in_group": owned_in_group, "level": level_idx+1})
            else:
                return ("branch_own", {"tile": t})

        elif t.kind == TileType.TAX:
            if p.tax_free_until_lap is not None and p.laps < p.tax_free_until_lap:
                return ("tax_free", {})
            per = t.data.get('land_per_branch',0)
            if per:
                cnt = len(self.branches_owned_by(p.id))
                tax = cnt*per; p.cash -= tax
                return ("tax", {"per":per, "count":cnt, "tax":tax})

        elif t.kind == TileType.CASINO:
            amt = round50(randint(5000,15000))  # только плюс
            p.cash += amt
            return ("casino", {"delta": amt})

        elif t.kind == TileType.EXCHANGE:
            return ("exchange", {})

        elif t.kind == TileType.REST:
            p.skip_turns = 1
            return ("rest", {})

        elif t.kind == TileType.CHANCE:
            text = self.draw_chance(p)
            return ("chance", {"text": text})

        return None

    def move_and_resolve(self, steps: int) -> Optional[Tuple[str, Dict]]:
        p = self.current()
        for s in range(steps):
            p.pos = (p.pos + 1) % len(self.board)
            self._apply_pass_tl_tax_if_crossed(p, is_final_step=(s==steps-1))
            self.step_pass_start(p, is_final_step=(s==steps-1))
        return self.resolve_on_landing(p)

    # -------- Chance deck --------
    def draw_chance(self, p: Player, chain_depth: int = 0) -> str:
        if chain_depth > 3: return "Перетянули — остановка"
        cards: List[Tuple[str, Callable[[], None]]] = []

        def adjust(val): p.cash += val
        def move_to_index(idx): p.pos = idx; self.resolve_on_landing(p)
        def move_rel(delta): p.pos = (p.pos + delta) % len(self.board); self.resolve_on_landing(p)

        cards.append(("Штраф −1500", lambda: adjust(-1500)))
        cards.append(("Освобождение от налогов на один круг", lambda: setattr(p, 'tax_free_until_lap', p.laps+1)))
        cards.append(("Отправляйтесь на БИРЖУ", lambda: move_to_index(self.special_idx["BL"])))
        cards.append(("Отойдите на 4 клетки назад", lambda: move_rel(-4)))
        cards.append(("Пропустите один ход", lambda: setattr(p, 'skip_turns', p.skip_turns+1)))
        cards.append(("Почтовый перевод +1000", lambda: adjust(+1000)))
        cards.append(("С Днём рождения! (каждый игрок дарит по 300)", lambda: self._birthday(p)))
        cards.append(("Отправляйтесь на СТАРТ", lambda: setattr(p, 'pos', self.special_idx["BR"])))
        cards.append(("Подарок +2000", lambda: adjust(+2000)))
        def to_named(name):
            idx = self.find_index_by_name(name)
            if idx is not None: move_to_index(idx)
        cards.append(("Отправляйтесь на завод \"Audi\"", lambda: to_named("Audi")))
        cards.append(("Тяните следующую карточку", lambda: self.draw_chance(p, chain_depth+1)))
        cards.append(("Подарок +5000", lambda: adjust(+5000)))
        cards.append(("Пропустите один ход", lambda: setattr(p, 'skip_turns', p.skip_turns+1)))
        cards.append(("Наследство +2000", lambda: adjust(+2000)))
        cards.append(("Банковская ошибка −2000", lambda: adjust(-2000)))
        cards.append(("Оплатите услуги связи −300", lambda: adjust(-300)))
        cards.append(("Банковская ошибка +3000", lambda: adjust(+3000)))
        cards.append(("Налоговая −3000", lambda: adjust(-3000)))
        cards.append(("Отойдите на 4 клетки вперёд", lambda: move_rel(+4)))
        cards.append(("Отправляйтесь на сектор СТАРТ", lambda: setattr(p, 'pos', self.special_idx["BR"])))
        cards.append(("Подарок +2500", lambda: adjust(+2500)))
        cards.append(("Отправляйтесь на футбольный матч Милана", lambda: to_named("Milan")))
        cards.append(("Ремонт филиалов (каждый по 200)", lambda: adjust(-200*len(self.branches_owned_by(p.id)))))
        cards.append(("Отправляйтесь в Налоговую", lambda: move_to_index(self.special_idx["TL"])))

        text, action = choice(cards); action(); return text

    def _birthday(self, p: Player):
        for other in self.players:
            if other.id == p.id: continue
            other.cash -= 300; p.cash += 300

    def can_buy_current(self) -> Optional[Tuple[Tile,int]]:
        t = self.board[self.current().pos]
        if t.kind == TileType.BRANCH and t.owner is None:
            return t, t.data.get('cost', 1200)
        return None

    def buy_current(self) -> bool:
        opt = self.can_buy_current()
        if not opt: return False
        t, cost = opt; p = self.current()
        if p.cash >= cost:
            p.cash -= cost; t.owner = p.id
            return True
        else:
            return False

# ---------- Styled dialogs ----------
class StyledDialog(QDialog):
    def __init__(self, title:str, text:str, parent=None, buttons=QDialogButtonBox.Ok):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.setWindowModality(Qt.ApplicationModal)
        self.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        self.setStyleSheet("""
        QDialog { background: #f2f3f5; border: 1px solid #cfd4dc; border-radius: 10px; }
        QLabel { color: #1f2937; font-size: 14px; }
        QPushButton { background: #e5e7eb; border: 1px solid #c7cdd5; padding: 6px 12px; border-radius: 8px; }
        QPushButton:hover { background: #dfe3e8; }
        """)
        lay = QVBoxLayout(self)
        lbl = QLabel(text); lbl.setWordWrap(True); lay.addWidget(lbl)
        self.bb = QDialogButtonBox(buttons); lay.addWidget(self.bb)
        self.bb.accepted.connect(self.accept); self.bb.rejected.connect(self.reject)
        self.setWindowOpacity(1.0)
        self.anim = QVariantAnimation(self); self.anim.setDuration(180)
        self.anim.setStartValue(0.6); self.anim.setEndValue(1.0)
        self.anim.setEasingCurve(QEasingCurve.InOutSine)
        self.anim.valueChanged.connect(lambda v: self.setWindowOpacity(v))

    def showEvent(self, e):
        super().showEvent(e)
        self.raise_(); self.activateWindow()
        self.anim.start()

class ExchangeDialog(StyledDialog):
    def __init__(self, parent=None):
        super().__init__("Биржа", "Нажмите «Бросить 3 кубика», затем подтвердите результат.", parent, buttons=QDialogButtonBox.Ok)
        self.result = None
        self.btn_throw = QPushButton("Бросить 3 кубика")
        self.layout().insertWidget(1, self.btn_throw)
        self.lbl = QLabel("Результат: —, —, —"); self.layout().insertWidget(2, self.lbl)
        self.btn_throw.clicked.connect(self.roll)
        # запретить ОК, пока не кинуты кубики
        ok_btn = self.bb.button(QDialogButtonBox.Ok)
        if ok_btn: ok_btn.setEnabled(False)
        self.ok_btn = ok_btn

    def roll(self):
        d = [randint(1,6) for _ in range(3)]
        if d[0]==d[1]==d[2]:
            delta = +3000; meaning = "тройка: +3000"
        elif d[0]==d[1] or d[0]==d[2] or d[1]==d[2]:
            delta = +1000; meaning = "пара: +1000"
        else:
            delta = -1000; meaning = "все разные: -1000"
        self.result = (d, delta, meaning)
        self.lbl.setText(f"Результат: {d[0]}, {d[1]}, {d[2]}  →  {meaning}")
        if self.ok_btn: self.ok_btn.setEnabled(True)

# ---------------- Graphics & UI ----------------
class FitView(QGraphicsView):
    def __init__(self, scene: QGraphicsScene):
        super().__init__(scene)
        self.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        self.setFrameShape(QFrame.NoFrame)
        self.setBackgroundBrush(QColor("#eceff3"))
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        self._bounds = scene.itemsBoundingRect()
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.fitInView(self._bounds, Qt.KeepAspectRatio)
    def resizeEvent(self, e):
        self.fitInView(self._bounds, Qt.KeepAspectRatio)
        super().resizeEvent(e)

class Token(QGraphicsEllipseItem):
    def __init__(self, color: QColor, radius: float=18):
        super().__init__(-radius,-radius,2*radius,2*radius)
        self.setBrush(color); self.setPen(QPen(Qt.black,2)); self.setZValue(80)

class TileOverlay(QGraphicsRectItem):
    def __init__(self, rect: Tuple[int,int,int,int], name: str, idx: int, on_texture_menu):
        super().__init__(QRectF(rect[0],rect[1],rect[2]-rect[0],rect[3]-rect[1]))
        self.name=name; self.idx=idx
        self.on_texture_menu = on_texture_menu
        self.setPen(QPen(QColor(0,0,0,30),1,Qt.DashLine)); self.setAcceptHoverEvents(True); self.setZValue(70)
    def hoverEnterEvent(self, e):
        self.setPen(QPen(QColor(255,0,0,120),2)); QToolTip.showText(QCursor.pos(), f"[{self.idx}] {self.name}")
    def hoverLeaveEvent(self, e):
        self.setPen(QPen(QColor(0,0,0,30),1,Qt.DashLine)); QToolTip.hideText()
    def mousePressEvent(self, e):
        if e.button()==Qt.RightButton: self.on_texture_menu(self.idx)

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Большой бизнес — офферы фикc, биржа-ОК блок, анимация кубиков")
        # pending_offers: {tile, price, seller, buyer, from, to}
        self.pending_offers: List[Dict] = []
        self.animating = False
        self.dice_anim_timer: Optional[QTimer] = None
        self._dice_final: Optional[Tuple[int,int]] = None

        # players
        n, ok = QInputDialog.getInt(self, "Игроки", "Сколько игроков (2–4)?", 2, 2, 4, 1)
        if not ok: n = 2
        palette = ["#e74c3c","#3498db","#27ae60","#8e44ad"]
        self.players = [Player(f"p{i+1}", f"Игрок {i+1}", palette[i]) for i in range(n)]

        # build field
        tiles, labels, corners, cfg, special_idx = build_field()
        br = BoardRenderer(cfg)
        br.set_layout(bottom=labels["bottom"], right=labels["right"], top=labels["top"], left=labels["left"],
                      corners={"BR":corners["BR"], "BL":corners["BL"], "TR":corners["TR"], "TL":corners["TL"]},
                      center_title="Большой бизнес")
        img, layout = br.render(); self.layout = layout; self.cfg = cfg; self.tiles = tiles
        self.g = Game(self.players, tiles, special_idx)

        # scene + tinted bg
        self.scene = QGraphicsScene(self)
        data = img.tobytes("raw","RGB"); qimg = QImage(data, img.size[0], img.size[1], QImage.Format_RGB888)
        pix_bg = QPixmap.fromImage(qimg)
        painter = QPainter(pix_bg); painter.setCompositionMode(QPainter.CompositionMode_Multiply)
        painter.fillRect(pix_bg.rect(), QColor(210,210,215,170)); painter.end()
        self.bg_item = self.scene.addPixmap(pix_bg)
        self.index_to_rect, self.index_to_side = self._order_rects(layout, cfg)

        # center fixed texture
        cx0, cy0, cx1, cy1 = self._center_rect()
        self.center_pix = QGraphicsPixmapItem(); self.center_pix.setZValue(5)
        self.scene.addItem(self.center_pix)
        if os.path.exists(CENTER_TEXTURE_PATH):
            pix = QPixmap(CENTER_TEXTURE_PATH)
            if not pix.isNull():
                pix = pix.transformed(QTransform().rotate(-90), Qt.SmoothTransformation)
                w, h = cx1-cx0, cy1-cy0
                scaled = pix.scaled(w, h, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
                self.center_pix.setPixmap(scaled); self.center_pix.setPos(cx0, cy0)

        # overlays
        for i,t in enumerate(tiles):
            self.scene.addItem(TileOverlay(self.index_to_rect[i], t.name, i, self.texture_menu))

        # Tokens
        self.tokens={p.id:Token(QColor(p.color)) for p in self.players}
        for tok in self.tokens.values(): self.scene.addItem(tok)

        # per-tile textures
        self.texture_items: Dict[int, QGraphicsPixmapItem] = {}
        for idx in range(len(self.tiles)):
            item = QGraphicsPixmapItem(); item.setZValue(6); item.setVisible(False)
            self.scene.addItem(item); self.texture_items[idx] = item
        for i, t in enumerate(self.tiles): self._apply_texture(i, t.data.get("texture"))

        # View (шире поле)
        self.view = FitView(self.scene)

        # ---------- Right panel ----------
        self.info = QLabel("")
        self.roll_btn = QPushButton("Бросить")
        self.roll_btn.clicked.connect(self.roll_action)

        # мини-панель кубиков (справа от кнопки)
        dice_row = QHBoxLayout()
        dice_row.addWidget(self.roll_btn, 0)
        self.die1 = QLabel(); self.die2 = QLabel()
        self._update_dice_labels(1,1)
        for d in (self.die1, self.die2):
            d.setFixedSize(44,44)
            d.setStyleSheet("background:transparent;")
        dice_row.addWidget(self.die1, 0)
        dice_row.addWidget(self.die2, 0)
        dice_row.addStretch(1)

        self.header_cash_labels: Dict[str, QLabel] = {}
        self.list_by_pid: Dict[str, QListWidget] = {}

        right_box = QVBoxLayout()
        right_box.setContentsMargins(6,6,6,6)
        right_box.setSpacing(8)

        right_box.addLayout(dice_row)
        right_box.addWidget(self.info)

        for p in self.players:
            hbox = QHBoxLayout(); hbox.setSpacing(6)
            dot = QLabel("⬤"); dot.setStyleSheet(f"color:{p.color}; font-size:16px;")
            name_lbl = QLabel(p.name)
            cash_lbl = QLabel(f"{p.cash}"); cash_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            hbox.addWidget(dot); hbox.addWidget(name_lbl, 1); hbox.addWidget(QLabel("₽")); hbox.addWidget(cash_lbl)
            self.header_cash_labels[p.id] = cash_lbl
            right_box.addLayout(hbox)

            lw = QListWidget()
            lw.setMinimumWidth(200); lw.setMaximumWidth(280)
            lw.setContextMenuPolicy(Qt.CustomContextMenu)
            lw.customContextMenuRequested.connect(lambda pos, pid=p.id, lw_ref=lw: self.owned_list_menu(pid, lw_ref, pos))
            self.list_by_pid[p.id] = lw
            right_box.addWidget(lw, 1)

        root = QWidget(); main = QHBoxLayout(root)
        root.setStyleSheet("background:#eceff3;")
        main.addWidget(self.view, 1)
        right_container = QWidget(); right_container.setLayout(right_box)
        right_container.setMinimumWidth(240); right_container.setMaximumWidth(320)
        main.addWidget(right_container, 0)
        self.setCentralWidget(root)

        self.rolled = False
        self._reposition_tokens(); self._refresh_labels(); self._refresh_owned_lists(); self._refresh_header_balances()

    def showEvent(self, e):
        self.showMaximized(); super().showEvent(e)

    def keyPressEvent(self,e):
        if e.key()==Qt.Key_R: self.roll_action()

    # ----- helpers / layout mapping -----
    def _order_rects(self, layout, cfg: BoardConfig)->Tuple[Dict[int,Tuple[int,int,int,int]], Dict[int,str]]:
        rect_by_id = {t["id"]: t["rect"] for t in layout["tiles"]}
        order = []; side = {}
        order.append("BR_CORNER"); side[0] = "corner_BR"
        idx=1
        for i in range(cfg.bottom_edges,0,-1):
            order.append(f"B{i}"); side[idx]="bottom"; idx+=1
        order.append("BL_CORNER"); side[idx]="corner_BL"; idx+=1
        for i in range(cfg.left_edges,0,-1):
            order.append(f"L{i}"); side[idx]="left"; idx+=1
        order.append("TL_CORNER"); side[idx]="corner_TL"; idx+=1
        for i in range(cfg.top_edges,0,-1):
            order.append(f"T{i}"); side[idx]="top"; idx+=1
        order.append("TR_CORNER"); side[idx]="corner_TR"; idx+=1
        for i in range(cfg.right_edges,0,-1):
            order.append(f"R{i}"); side[idx]="right"; idx+=1
        rects = {i: rect_by_id[tid] for i,tid in enumerate(order)}
        return rects, side

    def _center_rect(self)->Tuple[int,int,int,int]:
        margin = self.layout["margin"]; corner = self.cfg.corner_size
        BW = self.layout["board_w"]; BH = self.layout["board_h"]
        x0 = margin + corner; y0 = margin + corner
        x1 = margin + BW - corner; y1 = margin + BH - corner
        return (x0,y0,x1,y1)

    def _center(self, r): x0,y0,x1,y1=r; return ((x0+x1)/2,(y0+y1)/2)
    def _reposition_tokens(self):
        for pid,tok in self.tokens.items():
            pl = self.g.get_player(pid)
            x,y = self._center(self.index_to_rect[pl.pos]); tok.setPos(QPointF(x,y))

    def _refresh_labels(self):
        cur = self.g.current()
        self.info.setText(f"Ход: {cur.name}. Позиция {cur.pos}: {self.g.board[cur.pos].name}")

    def _refresh_header_balances(self):
        for p in self.players:
            self.header_cash_labels[p.id].setText(str(p.cash))

    def _refresh_owned_lists(self):
        for pid, lw in self.list_by_pid.items():
            lw.clear()
            owned = self.g.branches_owned_by(pid)
            owned.sort(key=lambda i: (self.g.board[i].group or 0, i))
            for i in owned:
                t = self.g.board[i]; gnum = (t.group+1) if t.group is not None else "?"
                mort = " [Залог]" if t.data.get("mortgaged") else ""
                item = QListWidgetItem(f"{t.name}{mort}  (гр.{gnum})")
                item.setData(Qt.UserRole, i)
                lw.addItem(item)

    # --------- сделки между игроками (починено направление оффера) ---------
    def owned_list_menu(self, owner_pid: str, lw: QListWidget, pos: QPoint):
        item = lw.itemAt(pos)
        if not item: return
        idx = item.data(Qt.UserRole)
        t = self.tiles[idx]
        cur = self.g.current()

        menu = QMenu(self)

        if owner_pid == cur.id:
            # свои активы: залог/банк + продажа игроку
            if t.data.get("mortgaged"):
                act_redeem = QAction("Выкупить залог (полцены)", self)
                def do_redeem():
                    half = t.data.get("cost",0)//2
                    if cur.cash >= half:
                        cur.cash -= half; t.data["mortgaged"]=False; t.data["deadline_lap"]=None
                        self._refresh_header_balances(); self._refresh_owned_lists()
                act_redeem.triggered.connect(do_redeem); menu.addAction(act_redeem)
            else:
                act_mort = QAction("Заложить (полцены)", self)
                def do_mort():
                    half = t.data.get("cost",0)//2
                    cur.cash += half; t.data["mortgaged"]=True; t.data["deadline_lap"]=cur.laps+1
                    self._refresh_header_balances(); self._refresh_owned_lists()
                act_mort.triggered.connect(do_mort); menu.addAction(act_mort)

            act_bank = QAction("Продать банку (75%)", self)
            def do_bank():
                payout = round50(int(t.data.get("cost",0)*0.75))
                cur.cash += payout
                t.owner = None; t.data["mortgaged"]=False; t.data["deadline_lap"]=None
                self._refresh_header_balances(); self._refresh_owned_lists()
            act_bank.triggered.connect(do_bank); menu.addAction(act_bank)

            sub = QMenu("Продать игроку…", self)
            for p in self.players:
                if p.id == cur.id: continue
                act = QAction(p.name, self)
                def make_offer(target_id):
                    def inner():
                        if t.data.get("mortgaged"):
                            QMessageBox.information(self, "Нельзя", "Филиал в залоге. Сначала выкупите.")
                            return
                        price, ok = QInputDialog.getInt(self, "Цена продажи", "Введите цену (округлим до 50):", 1000, 0, 1_000_000, 50)
                        if not ok: return
                        price = round50(price)
                        self.pending_offers.append({
                            "tile": idx, "price": price,
                            "seller": cur.id, "buyer": target_id,
                            "from": cur.id, "to": target_id
                        })
                        QMessageBox.information(self, "Предложение отправлено", f"{self.g.get_player(target_id).name} увидит предложение в свой ход.")
                    return inner
                act.triggered.connect(make_offer(p.id))
                sub.addAction(act)
            menu.addMenu(sub)

        else:
            # чужой актив: предложить купить (оффер отправляется владельцу)
            act_offer = QAction("Предложить купить…", self)
            def do_offer():
                if t.data.get("mortgaged"):
                    QMessageBox.information(self, "Нельзя", "Филиал в залоге у владельца.")
                    return
                price, ok = QInputDialog.getInt(self, "Предложить цену", "Введите цену (округлим до 50):", 1000, 0, 1_000_000, 50)
                if not ok: return
                price = round50(price)
                self.pending_offers.append({
                    "tile": idx, "price": price,
                    "seller": owner_pid, "buyer": cur.id,
                    "from": cur.id, "to": owner_pid
                })
                QMessageBox.information(self, "Предложение отправлено", f"{self.g.get_player(owner_pid).name} увидит предложение в свой ход.")
            act_offer.triggered.connect(do_offer)
            menu.addAction(act_offer)

        menu.exec(lw.mapToGlobal(pos))

    def _handle_offers_for_current(self):
        cur = self.g.current()
        offers = [o for o in self.pending_offers if o["to"]==cur.id]
        for o in offers:
            t = self.g.board[o["tile"]]
            # актуальность владения
            if t.owner != o["seller"]:
                self.pending_offers.remove(o); continue
            seller = self.g.get_player(o["seller"])
            buyer = self.g.get_player(o["buyer"])
            price = o["price"]
            # текст для получателя
            if cur.id == buyer.id:
                text = f"{seller.name} продаёт вам «{t.name}» за {price}. Принять?"
            else:
                text = f"{buyer.name} предлагает купить у вас «{t.name}» за {price}. Принять?"
            res = QMessageBox.question(self, "Предложение сделки", text, QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if res == QMessageBox.Yes:
                if buyer.cash < price:
                    QMessageBox.warning(self, "Недостаточно средств", f"У {buyer.name} не хватает денег ({price}).")
                else:
                    buyer.cash -= price; seller.cash += price; t.owner = buyer.id
            self.pending_offers.remove(o)
        self._refresh_header_balances(); self._refresh_owned_lists()

    # --------- Texture menu ----------
    def texture_menu(self, idx: int):
        if idx < 0:
            StyledDialog("Центр", "Текстура центра задаётся разработчиком и не изменяется в игре.", self).exec()
            return
        t = self.tiles[idx]
        menu = QMenu(self)
        act_set = QAction("Установить текстуру (путь к PNG/JPG)", self)
        def do_set():
            path, ok = QInputDialog.getText(self, "Текстура", "Введите путь к изображению:")
            if not ok or not path: return
            path = path.strip()
            if not os.path.exists(path):
                QMessageBox.warning(self, "Файл не найден", "Путь не существует."); return
            t.data["texture"] = path; self._apply_texture(idx, path)
        act_set.triggered.connect(do_set); menu.addAction(act_set)

        if t.data.get("texture"):
            act_clear = QAction("Убрать текстуру", self)
            def do_clear():
                t.data["texture"] = None; self._apply_texture(idx, None)
            act_clear.triggered.connect(do_clear); menu.addAction(act_clear)

        menu.exec(QCursor.pos())

    def _apply_texture(self, idx: int, path: Optional[str]):
        item = self.texture_items.get(idx)
        if not item: return
        if not path:
            item.setVisible(False); return
        pix = QPixmap(path)
        if pix.isNull():
            QMessageBox.warning(self, "Ошибка изображения", "Не удалось загрузить текстуру."); return
        x0,y0,x1,y1 = self.index_to_rect[idx]; w, h = x1-x0, y1-y0
        side = self.index_to_side.get(idx, "")
        if side == "left":
            pix = pix.transformed(QTransform().rotate(-90), Qt.SmoothTransformation)
        elif side == "right":
            pix = pix.transformed(QTransform().rotate(90), Qt.SmoothTransformation)
        scaled = pix.scaled(w, h, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        item.setPixmap(scaled); item.setPos(x0, y0); item.setVisible(True)

    # --------- Dice drawing & animation ---------
    def _die_pixmap(self, face:int, size:int=44) -> QPixmap:
        path = DICE_TEXTURES.get(face)
        if path and os.path.exists(path):
            pix = QPixmap(path)
            if not pix.isNull():
                return pix.scaled(size, size, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        # рисуем сами
        pix = QPixmap(size, size); pix.fill(Qt.transparent)
        p = QPainter(pix)
        p.setRenderHint(QPainter.Antialiasing, True)
        # кость
        p.setBrush(QColor("#ffffff")); p.setPen(QPen(QColor("#111"), 2))
        r = QRectF(1,1,size-2,size-2)
        p.drawRoundedRect(r, 6, 6)
        # точки
        p.setBrush(QColor("#111")); p.setPen(Qt.NoPen)
        rad = size*0.08
        # координаты 3x3
        pts = {
            1: [(0,0,True,True,True)],  # центр
            2: [(0,0,False,False,False), (0,0,True,True,True)],  # diag
        }
        # удобные позиции
        cx, cy = size/2, size/2
        off = size*0.25
        pos = {
            "TL": (cx-off, cy-off),
            "TR": (cx+off, cy-off),
            "BL": (cx-off, cy+off),
            "BR": (cx+off, cy+off),
            "ML": (cx-off, cy),
            "MR": (cx+off, cy),
            "TC": (cx, cy-off),
            "BC": (cx, cy+off),
            "C":  (cx, cy),
        }
        mapping = {
            1: ["C"],
            2: ["TL","BR"],
            3: ["TL","C","BR"],
            4: ["TL","TR","BL","BR"],
            5: ["TL","TR","C","BL","BR"],
            6: ["TL","TR","ML","MR","BL","BR"],
        }
        for key in mapping.get(face, []):
            x,y = pos[key]
            p.drawEllipse(QPointF(x,y), rad, rad)
        p.end()
        return pix

    def _update_dice_labels(self, f1:int, f2:int):
        self.die1.setPixmap(self._die_pixmap(f1))
        self.die2.setPixmap(self._die_pixmap(f2))

    def _start_dice_animation(self, final1:int, final2:int, on_finished: Callable):
        if self.dice_anim_timer:
            self.dice_anim_timer.stop(); self.dice_anim_timer = None
        ticks_total = 12
        self._dice_anim_count = 0
        self._dice_final = (final1, final2)
        timer = QTimer(self); timer.setInterval(60)
        def step():
            self._dice_anim_count += 1
            if self._dice_anim_count >= ticks_total:
                timer.stop()
                self._update_dice_labels(final1, final2)
                self.dice_anim_timer = None
                on_finished()
                return
            # промежуточные случайные
            self._update_dice_labels(randint(1,6), randint(1,6))
        timer.timeout.connect(step)
        self.dice_anim_timer = timer
        timer.start()

    # --------- Movement animation ---------
    def _animate_token_move(self, pid: str, start_idx: int, end_idx: int, steps: int, on_finished: Callable):
        if steps <= 0:
            on_finished(); return
        path = []
        cur = start_idx
        for _ in range(steps):
            cur = (cur + 1) % len(self.tiles)
            path.append(cur)
        tok = self.tokens[pid]
        def move_step(i):
            if i >= len(path):
                on_finished(); return
            src = self.index_to_rect[path[i-1]] if i>0 else self.index_to_rect[start_idx]
            dst = self.index_to_rect[path[i]]
            sx,sy = self._center(src); dx,dy = self._center(dst)
            anim = QVariantAnimation(self); anim.setDuration(220); anim.setStartValue(0.0); anim.setEndValue(1.0)
            anim.setEasingCurve(QEasingCurve.InOutSine)
            def upd(v):
                x = sx + (dx-sx)*v; y = sy + (dy-sy)*v; tok.setPos(QPointF(x,y))
            anim.valueChanged.connect(upd)
            def finished():
                anim.deleteLater(); move_step(i+1)
            anim.finished.connect(finished)
            anim.start()
        move_step(0)

    # --------- Turn flow ---------
    def roll_action(self):
        if self.animating: return

        # обработать входящие офферы для текущего игрока
        self._handle_offers_for_current()

        cur = self.g.current()

        if cur.skip_turns > 0:
            StyledDialog("Пропуск хода", f"{cur.name} пропускает ход (ОТДЫХ).", self).exec()
            cur.skip_turns -= 1
            self._end_turn(); return

        if self.rolled:
            StyledDialog("Ход уже сделан", "Кубик можно бросить только один раз за ход.", self).exec()
            return

        # генерируем итоговые значения кубиков
        d1, d2 = randint(1,6), randint(1,6)
        total = d1 + d2

        # запускаем анимацию кубиков; движение начнётся по завершении
        self.rolled = True
        self._start_dice_animation(d1, d2, on_finished=lambda: self._do_move_after_dice(total))

    def _do_move_after_dice(self, steps:int):
        cur = self.g.current()
        prev_laps = cur.laps
        start_idx = cur.pos
        result = self.g.move_and_resolve(steps)
        end_idx = cur.pos

        self.animating = True
        self._animate_token_move(cur.id, start_idx, end_idx, steps,
                                 on_finished=lambda: self._after_move_dialogs(prev_laps, result))

        self._refresh_labels(); self._refresh_header_balances()

    def _after_move_dialogs(self, prev_laps: int, result: Optional[Tuple[str,Dict]]):
        self.animating = False
        cur = self.g.current()

        if cur.laps > prev_laps:
            StyledDialog("Старт", f"Вы прошли круг. Награда +500.\nВаш баланс: {cur.cash}\nКруг: {cur.laps}", self).exec()

        if result:
            kind, data = result
            if kind == "exchange":
                dlg = ExchangeDialog(self)
                if dlg.exec() == QDialog.Accepted and dlg.result:
                    d, delta, meaning = dlg.result
                    cur.cash += delta
                    StyledDialog("Биржа", f"Выпало: {d[0]}, {d[1]}, {d[2]} → {meaning}.\nБаланс: {cur.cash}", self).exec()
            elif kind == "branch_rent":
                t = data["tile"]; owner = data["owner"]; rent = data["rent"]; lvl = data["level"]
                StyledDialog("Аренда", f"Вы заплатили {rent} за «{t.name}» (уровень {lvl}).\nПолучатель: {owner.name}. Баланс: {cur.cash}", self).exec()
            elif kind == "branch_empty":
                t = data["tile"]
                res = StyledDialog("Покупка", f"Купить «{t.name}» за {t.data.get('cost',0)}?",
                                   self, buttons=QDialogButtonBox.Yes|QDialogButtonBox.No).exec()
                if res == QDialog.Accepted:
                    ok = self.g.buy_current()
                    if not ok:
                        StyledDialog("Ошибка", "Недостаточно средств.", self).exec()
            elif kind == "income":
                StyledDialog("Доход", f"+{data['amount']}\nБаланс: {cur.cash}", self).exec()
            elif kind == "tax":
                StyledDialog("Налог", f"{data['per']} × {data['count']} = {data['tax']}\nБаланс: {cur.cash}", self).exec()
            elif kind == "tax_free":
                StyledDialog("Налог", "Вы освобождены от налогов до конца круга.", self).exec()
            elif kind == "casino":
                delta = data["delta"]
                StyledDialog("Казино", f"+{delta}\nБаланс: {cur.cash}", self).exec()
            elif kind == "rest":
                StyledDialog("Отдых", "Вы пропускаете следующий ход.", self).exec()
            elif kind == "chance":
                StyledDialog("ШАНС", data["text"], self).exec()

        self._refresh_labels(); self._refresh_owned_lists(); self._refresh_header_balances()
        self._end_turn()

    def _end_turn(self):
        self.g.turn_idx = (self.g.turn_idx + 1) % len(self.players)
        self.rolled = False
        self._reposition_tokens(); self._refresh_labels(); self._refresh_header_balances()

def run():
    app = QApplication([])
    app.setStyleSheet("QToolTip { background-color: #f2f3f5; color: #111827; border: 1px solid #cfd4dc; }")
    w = MainWindow(); w.showMaximized(); app.exec()

if __name__ == '__main__':
    run()
